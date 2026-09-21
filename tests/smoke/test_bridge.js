const fs = require("fs")
const path = require("path")
const vm = require("vm")

const projectRoot = path.resolve(__dirname, "../..")
const source = fs.readFileSync(path.join(projectRoot, "app", "Bridge.js"), "utf8")
    .replace(/^\.pragma library\s*/, "")
const bridge = {}
vm.createContext(bridge)
vm.runInContext(source, bridge)

function assert(condition, message) {
    if (!condition)
        throw new Error(message)
}

const reply = JSON.stringify({
    version: 1,
    ok: true,
    command: "detail",
    data: { id: "broken-branch/omarchy-github-kanban#issue:5" }
})
assert(bridge.parseReply(reply + "\n", "detail").valid,
       "one JSON object followed by one newline is accepted")
assert(!bridge.parseReply(reply, "detail").valid,
       "a reply without its trailing newline is rejected")
assert(!bridge.parseReply(" " + reply + "\n", "detail").valid,
       "leading framing whitespace is rejected")
assert(!bridge.parseReply(reply + "\n\n", "detail").valid,
       "more than one trailing newline is rejected")
assert(!bridge.parseReply(reply + "\n" + reply + "\n", "detail").valid,
       "multiple JSON objects are rejected")

const config = { version: 1, activeRepo: null, repositories: [] }
for (const command of ["config", "repo-add", "repo-select", "repo-remove", "auth-set"]) {
    assert(bridge.isConfigCommand(command), command + " is recognized as a config response")
    assert(bridge.unwrapData({ config }, command).value === config,
           command + " replies unwrap their config payload")
}
assert(!bridge.isConfigCommand("snapshot"), "snapshot is not a config response")
assert(!bridge.unwrapData(config, "config").valid,
       "a raw config reply violates the protocol")

assert(bridge.contentMode("loading", 0, false) === "loading",
       "an empty in-memory config stays behind loading while the saved reply is pending")
assert(bridge.contentMode("error", 0, false) === "error",
       "a config failure renders an error instead of the Add-only setup")
assert(bridge.contentMode("ready", 0, false) === "setup",
       "only a confirmed empty config renders setup")
assert(bridge.contentMode("ready", 2, false) === "board",
       "a saved non-empty config renders its board")
assert(bridge.contentMode("ready", 2, true) === "setup",
       "Add still opens setup from a configured board")

const savedConfig = {
    version: 1,
    activeRepo: "owner/two",
    repositories: [
        { repo: "owner/one", path: null },
        { repo: "owner/two", path: "/projects/two" }
    ]
}
const snapshots = {
    "owner/one": { repo: "owner/one", items: [{ id: "one" }], counts: {} },
    "owner/two": { repo: "owner/two", items: [{ id: "two" }], counts: {} },
    "other/three": { repo: "other/three", items: [{ id: "three" }], counts: {} }
}
assert(bridge.snapshotForConfig(savedConfig, snapshots) === snapshots["owner/two"],
       "a config reply restores the saved active repository's board")
const selectedConfig = {
    version: 1,
    activeRepo: "owner/one",
    repositories: savedConfig.repositories
}
assert(bridge.snapshotForConfig(selectedConfig, snapshots) === snapshots["owner/one"],
       "a repo-select config reply restores the selected repository's board")
const pendingConfig = {
    version: 1,
    activeRepo: "owner/two",
    repositories: savedConfig.repositories,
    access: { owner: "pending" }
}
assert(bridge.accessPending(pendingConfig, "OWNER/two"),
       "pending access is resolved case-insensitively from saved config")
assert(bridge.snapshotForConfig(pendingConfig, snapshots).items.length === 0,
       "pending access never exposes a retained board")

const selectedAccessConfig = {
    version: 1,
    activeRepo: "owner/two",
    repositories: savedConfig.repositories,
    access: { owner: "selected" }
}
const priorErrors = { "owner/two": "old broad-account error" }
const retained = bridge.retainAccessCompatibleCache(
    savedConfig, selectedAccessConfig, snapshots, priorErrors)
assert(!Object.prototype.hasOwnProperty.call(retained.snapshots, "owner/two"),
       "gh to selected clears the broad-account snapshot before refresh")
assert(!Object.prototype.hasOwnProperty.call(retained.snapshots, "owner/one"),
       "an access change clears every cached repository sharing the owner")
assert(!Object.prototype.hasOwnProperty.call(retained.errors, "owner/two"),
       "gh to selected clears the prior access mode's error")
assert(retained.snapshots["other/three"] === snapshots["other/three"],
       "an access change preserves another owner's snapshot")
const selectedSnapshots = {
    "owner/two": { repo: "owner/two", items: [{ id: "selected" }], counts: {} }
}
const returnedToGh = bridge.retainAccessCompatibleCache(
    selectedAccessConfig, savedConfig, selectedSnapshots, {})
assert(!Object.prototype.hasOwnProperty.call(returnedToGh.snapshots, "owner/two"),
       "selected to gh also clears identity-sensitive cached data")

const retryInvalidation = bridge.invalidateOwnerCache("OWNER", snapshots, priorErrors)
assert(!Object.prototype.hasOwnProperty.call(retryInvalidation.snapshots, "owner/one")
       && !Object.prototype.hasOwnProperty.call(retryInvalidation.snapshots, "owner/two"),
       "retry and token replacement clear every repository for the credential owner")
assert(retryInvalidation.snapshots["other/three"] === snapshots["other/three"],
       "credential retry preserves other owners")
assert(bridge.hasOwner(savedConfig.repositories, "OWNER"),
       "new-owner onboarding compares owner names case-insensitively")
assert(!bridge.hasOwner(savedConfig.repositories, "new-owner"),
       "a genuinely new owner receives onboarding")

assert(bridge.authStatusText({ mode: "gh", credential: "environment", account: "env-user" })
       .indexOf("@env-user") !== -1,
       "effective environment-token identity is labeled")
assert(bridge.authStatusText({ mode: "gh", credential: "environment", account: "env-user" })
       .indexOf("environment token") !== -1,
       "an ambient token is never mislabeled as the stored CLI account")
assert(bridge.authStatusText({ mode: "selected", credential: "available", account: "token-user" })
       .indexOf("selected-repository token") !== -1,
       "selected-token identity is labeled")
assert(bridge.authErrorText("credential_missing", "").indexOf("No selected-repository token") === 0,
       "missing selected credentials get a specific explanation")
assert(bridge.repositoryAuthError("GitHub denied access. (forbidden)").indexOf("organization approval") !== -1,
       "repository denial explains selected-repository and approval checks")

const manyRepositories = []
for (let i = 0; i < 75; ++i)
    manyRepositories.push({ repo: "owner/repo-" + i, path: null })
const options = bridge.repositoryOptions(manyRepositories)
assert(options.length === manyRepositories.length,
       "the picker includes every explicitly configured repository")
assert(options[74].value === "owner/repo-74" && options[74].label === "owner/repo-74",
       "picker options expose repository identity as value and label")
const item = {
    id: "fixture/board#issue:5", repo: "fixture/board", kind: "issue", number: 5,
    title: "Synthetic task", url: "https://github.com/fixture/board/issues/5", lane: "ready",
    isDraft: false, checkState: "none", checksAvailable: true, reviewState: "none", mergeState: "unknown",
    author: null, labels: [], assignees: [], updatedAt: "2026-01-01T00:00:00Z",
    linkedIssues: [], blockedBy: [], blockedReason: "", body: "", createdAt: "2026-01-01T00:00:00Z", checks: []
}
const snapshot = { repo: "fixture/board", fetchedAt: "2026-01-01T00:00:00Z", items: [item],
    counts: {ready: 1, working: 0, review: 0, blocked: 0, merged: 0},
    truncated: {issues: false, openPrs: false, mergedPrs: false} }
assert(bridge.unwrapData({ snapshot }, "snapshot").value === snapshot,
       "snapshot replies unwrap their named payload")
assert(bridge.unwrapData({ item }, "detail").value === item,
       "detail replies unwrap their named payload")
assert(!bridge.unwrapData(snapshot, "snapshot").valid,
       "an unwrapped snapshot violates the protocol")
assert(!bridge.unwrapData(item, "detail").valid,
       "an unwrapped detail item violates the protocol")
const auth = { host: "github.com", owner: "fixture", mode: "gh", credential: "github_cli", account: "octocat" }
assert(bridge.unwrapData({ auth }, "auth-status").value === auth,
       "auth status replies unwrap their effective identity")

const cardAId = "broken-branch/omarchy-github-kanban#issue:5"
assert(!bridge.shouldRequestDetail(true, cardAId, cardAId, false),
       "ordinary duplicate activation does not enqueue another detail request")
assert(bridge.shouldRequestDetail(true, cardAId, cardAId, true),
       "Retry after a detail failure enqueues a new detail request")

const cardBId = "broken-branch/omarchy-github-kanban#pr:24"
assert(bridge.shouldRequestDetail(true, cardAId, cardBId, false),
       "selecting B while A is open requests B immediately")
assert(!bridge.isCurrentDetail(true, cardBId, cardAId),
       "a delayed reply for A is stale after B is selected")
assert(bridge.isCurrentDetail(true, cardBId, cardBId),
       "the reply for selected card B remains current")
assert(!bridge.isCurrentDetail(false, cardBId, cardBId),
       "a reply is stale after the detail drawer closes")
for (const [command, key, payload] of [["config", "config", savedConfig], ["snapshot", "snapshot", snapshot],
                                     ["detail", "item", item], ["auth-status", "auth", auth]]) {
    assert(bridge.unwrapData({[key]: {...payload, futureField: true}}, command).valid, "unknown fields remain tolerated")
    for (const field of Object.keys(payload)) {
        const incomplete = {...payload}
        delete incomplete[field]
        assert(!bridge.unwrapData({[key]: incomplete}, command).valid, command + " requires " + field)
    }
}
for (const context of [{repo: "other/board", kind: "issue", number: 5},
                       {repo: item.repo, kind: "pr", number: 5}, {repo: item.repo, kind: "issue", number: 6}])
    assert(!bridge.unwrapData({item}, "detail", context).valid, "detail must match requested identity")
for (const [key, bad] of [["counts", {}], ["truncated", {}], ["items", [{}]]])
    assert(!bridge.unwrapData({snapshot: {...snapshot, [key]: bad}}, "snapshot").valid, "invalid snapshot " + key)
for (const command of ["store-token", "gh-login", "open-token-page", "open-item", "open-project"]) {
    const flag = ["store-token", "gh-login"].includes(command) ? "launched" : "opened"
    assert(bridge.unwrapData({[flag]: true}, command).valid, command + " confirms action")
    assert(!bridge.unwrapData({}, command).valid, command + " requires confirmation")
}
const failure = {version: 1, ok: false, command: "config", code: "offline", message: "Unavailable", retryable: true}
assert(bridge.parseReply(JSON.stringify(failure) + "\n", "config").valid, "complete errors accepted")
assert(bridge.parseReply(JSON.stringify({...failure, futureField: true}) + "\n", "config").valid,
       "unknown error fields remain tolerated")
assert(!bridge.parseReply(JSON.stringify({...failure, code: "future_error"}) + "\n", "config").valid,
       "unknown error codes become backend errors")
for (const field of ["code", "message", "retryable"]) {
    const incomplete = {...failure}
    delete incomplete[field]
    assert(!bridge.parseReply(JSON.stringify(incomplete) + "\n", "config").valid, "error requires " + field)
}
assert(JSON.stringify(bridge.limitedSources({truncated: {issues: true, openPrs: true, mergedPrs: true}}))
       === JSON.stringify(["issues", "open PRs"]), "status limits exclude the merged header notice")
assert(bridge.limitedSources({truncated: {mergedPrs: true}}).length === 0,
       "merged-only truncation leaves the status line clear")
console.log("app bridge smoke tests passed")

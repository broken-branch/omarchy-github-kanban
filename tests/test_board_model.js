const fs = require("fs")
const path = require("path")
const vm = require("vm")

const projectRoot = path.resolve(__dirname, "..")
const source = fs.readFileSync(path.join(projectRoot, "app/views/BoardModel.js"), "utf8")
    .replace(/^\.pragma library\s*/, "")
const model = {}
vm.createContext(model)
vm.runInContext(source, model)

const snapshot = JSON.parse(fs.readFileSync(
    path.join(__dirname, "fixtures/board_snapshot.json"), "utf8")).snapshot

function assert(condition, message) {
    if (!condition)
        throw new Error(message)
}

const columns = model.project(snapshot.items, "")
assert(columns.length === 5, "project creates exactly five lanes")
assert(columns[2].count === 2, "project counts cards in each lane")
assert(columns[3].cards[0].blockedReason === "blocked by #12",
       "project preserves a card's blocked reason")
assert(columns[3].cards[0].blockedBy[0].title === "Ship dependency support",
       "project preserves native issue dependencies")
assert(model.project(snapshot.items, "BUG")[3].count === 1,
       "search matches labels without case sensitivity")
assert(model.project(snapshot.items, "#9")[2].count === 1,
       "search matches prefixed issue numbers")

assert(model.move(columns, snapshot.items[1].id, -1, 0) === snapshot.items[3].id,
       "horizontal movement skips empty lanes")
assert(model.move(columns, snapshot.items[1].id, 0, 1) === snapshot.items[2].id,
       "vertical movement follows projected order")

assert(model.linkedIssuesText(snapshot.items[1]) === "Closes #42, #87",
       "PR cards expose documented linked issue numbers")
assert(model.linkedIssuesText(snapshot.items[0]) === "",
       "issue cards do not show PR linkage text")

const emptySnapshot = {
    "repo": snapshot.repo,
    "fetchedAt": snapshot.fetchedAt,
    "items": []
}
const loading = model.emptyState(emptySnapshot, true, false, "", "")
assert(loading.visible && loading.title === "Loading board…" && !loading.hasError,
       "initial loading has a distinct full-board state")

const empty = model.emptyState(emptySnapshot, false, false, "", "")
assert(empty.visible && empty.title === "This repository has no cards",
       "a successful empty snapshot has an explicit empty state")

const failed = model.emptyState({}, false, false, "offline", "")
assert(failed.visible && failed.title === "Board unavailable" && failed.canRetry,
       "an initial error is visible and retryable")

const localFetchedAt = "2026-09-18 23:00 CDT"
const staleEmpty = model.emptyState(emptySnapshot, false, true, "offline", localFetchedAt)
assert(staleEmpty.detail.indexOf("offline") !== -1,
       "a stale empty snapshot retains its failure message")
assert(staleEmpty.detail.indexOf(localFetchedAt) !== -1,
       "a stale empty snapshot displays its formatted fetchedAt time")

const selectedId = snapshot.items[1].id
assert(model.selectionState(columns, selectedId).id === selectedId,
       "selection survives while its identity remains projected")
const filtered = model.project(snapshot.items, "no such card")
const cleared = model.selectionState(filtered, selectedId)
assert(cleared.id === "" && cleared.notice.length > 0,
       "selection clears with an explanation when it disappears")

console.log("board fixture tests passed")

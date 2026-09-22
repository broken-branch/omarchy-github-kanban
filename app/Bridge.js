.pragma library

function repositoryEntry(repositories, repo) {
    for (var i = 0; i < repositories.length; ++i) {
        if (repositories[i].repo === repo)
            return repositories[i]
    }
    return null
}

function repositoryOptions(repositories) {
    var options = []
    for (var i = 0; i < repositories.length; ++i) {
        var repo = String(repositories[i].repo || "")
        options.push({ "value": repo, "label": repo })
    }
    return options
}

function contentMode(configStatus, repositoryCount, addingRepository) {
    if (configStatus === "loading")
        return "loading"
    if (configStatus === "error")
        return "error"
    if (addingRepository || repositoryCount === 0)
        return "setup"
    return "board"
}

function isConfigCommand(command) {
    return command === "config" || command.indexOf("repo-") === 0 || command === "auth-set" || command === "windows-set"
}

function accessMode(config, repo) {
    var owner = String(repo || "").split("/", 1)[0].toLowerCase()
    var access = config && config.access ? config.access : {}
    for (var configuredOwner in access) {
        if (configuredOwner.toLowerCase() === owner)
            return String(access[configuredOwner])
    }
    return "gh"
}

function accessPending(config, repo) {
    return accessMode(config, repo) === "pending"
}

function ownerForRepo(repo) {
    return String(repo || "").split("/", 1)[0]
}

function hasOwner(repositories, owner) {
    var wanted = String(owner || "").toLowerCase()
    for (var i = 0; i < repositories.length; ++i) {
        if (ownerForRepo(repositories[i].repo).toLowerCase() === wanted)
            return true
    }
    return false
}

function invalidateOwnerCache(owner, snapshots, errors) {
    var retainedSnapshots = copyMap(snapshots)
    var retainedErrors = copyMap(errors)
    var wanted = String(owner || "").toLowerCase()
    for (var repo in retainedSnapshots) {
        if (ownerForRepo(repo).toLowerCase() === wanted)
            delete retainedSnapshots[repo]
    }
    for (var errorRepo in retainedErrors) {
        if (ownerForRepo(errorRepo).toLowerCase() === wanted)
            delete retainedErrors[errorRepo]
    }
    return { "snapshots": retainedSnapshots, "errors": retainedErrors }
}

// Invalidating read generations must not interrupt the exit/stdout handshake.
function invalidateCredentialReads(owner, latest, queue, active) {
    function affected(request) {
        if (!request || ["snapshot", "detail", "auth-status"].indexOf(request.command) < 0)
            return false
        return !owner || String(request.context.owner || ownerForRepo(request.context.repo)).toLowerCase() === owner.toLowerCase()
    }
    if (affected(active))
        delete latest[active.key]
    return queue.filter(function(request) {
        if (!affected(request))
            return true
        delete latest[request.key]
        return false
    })
}

function authStatusText(auth) {
    if (!auth || !auth.account)
        return "Not connected"
    if (auth.mode === "selected")
        return "Connected as @" + auth.account + " with the selected-repository token"
    if (auth.credential === "environment")
        return "Connected as @" + auth.account + " using the effective environment token"
    return "Connected as @" + auth.account + " using GitHub CLI credentials"
}

function authErrorText(code, message) {
    var descriptions = {
        "auth_required": "GitHub CLI is not signed in, or its credential has expired.",
        "access_pending": "Choose selected-repository or GitHub CLI access before loading this owner's repositories.",
        "credential_missing": "No selected-repository token is stored for this owner.",
        "credential_invalid": "The selected-repository token was denied or has expired.",
        "keyring_unavailable": "The system keyring or secret-tool is unavailable.",
        "gh_unavailable": "GitHub CLI is not installed or unavailable.",
        "forbidden": "GitHub denied this credential access; repository selection or organization approval may be missing.",
        "not_found": "GitHub could not find this repository for the effective credential."
    }
    return descriptions[code] || message || "Could not check GitHub access."
}

function repositoryAuthError(display) {
    var value = String(display || "")
    if (value.indexOf("(forbidden)") !== -1 || value.indexOf("(not_found)") !== -1)
        return "This credential cannot read the repository. Confirm that it is selected on the token and that any organization approval is complete."
    return value
}

function retainAccessCompatibleCache(previousConfig, nextConfig, snapshots, errors) {
    var retainedSnapshots = copyMap(snapshots)
    var retainedErrors = copyMap(errors)
    var repos = {}
    for (var snapshotRepo in snapshots)
        repos[snapshotRepo] = true
    for (var errorRepo in errors)
        repos[errorRepo] = true
    for (var repo in repos) {
        if (accessMode(previousConfig, repo) !== accessMode(nextConfig, repo)) {
            delete retainedSnapshots[repo]
            delete retainedErrors[repo]
        }
    }
    return { "snapshots": retainedSnapshots, "errors": retainedErrors }
}

function snapshotForConfig(config, snapshots) {
    var repo = config && config.activeRepo ? String(config.activeRepo) : ""
    if (repo && !accessPending(config, repo)
            && Object.prototype.hasOwnProperty.call(snapshots, repo))
        return snapshots[repo]
    return {
        "items": [],
        "counts": {}
    }
}

function copyMap(source) {
    var result = {}
    for (var key in source)
        result[key] = source[key]
    return result
}

function retryPending(retryAt) {
    var when = Date.parse(String(retryAt || ""))
    return !isNaN(when) && when > Date.now()
}

function parseReply(output, command) {
    var framed = String(output)
    if (framed.length < 2 || framed[framed.length - 1] !== "\n")
        return { "valid": false, "message": "The backend returned invalid framing." }

    var body = framed.slice(0, -1)
    if (body.trim() !== body || body.indexOf("\n") !== -1)
        return { "valid": false, "message": "The backend returned invalid framing." }

    var reply
    try {
        reply = JSON.parse(body)
    } catch (error) {
        return { "valid": false, "message": "The backend returned invalid JSON." }
    }
    if (!reply || Array.isArray(reply) || reply.version !== 1
            || reply.command !== command || typeof reply.ok !== "boolean") {
        return { "valid": false, "message": "The backend returned an invalid reply." }
    }
    if (!reply.ok) {
        var errorCodes = [
            "no_repo", "invalid_repo", "invalid_path", "not_found",
            "access_pending", "auth_required", "keyring_unavailable",
            "credential_missing", "credential_invalid", "gh_unavailable",
            "forbidden", "rate_limited", "offline", "gh_error",
            "config_invalid", "backend_error"
        ]
        if (!fields(reply, {code: oneOf(errorCodes), message: "string", retryable: "boolean"}))
            return { "valid": false, "message": "The backend returned an invalid error." }
        if (reply.retryAt !== undefined && !timestamp(reply.retryAt))
            return { "valid": false, "message": "The backend returned an invalid retry time." }
    }
    return { "valid": true, "reply": reply }
}

function unwrapData(data, command, context) {
    if (!data || typeof data !== "object" || Array.isArray(data))
        return { "valid": false }

    var envelopes = {
        "config": "config",
        "repo-add": "config",
        "repo-select": "config",
        "repo-remove": "config",
        "windows-set": "config",
        "auth-set": "config",
        "auth-status": "auth",
        "snapshot": "snapshot",
        "detail": "item"
    }
    var key = envelopes[command]
    if (!key) {
        var flag = command === "store-token" || command === "gh-login" ? "launched" : "opened"
        return { "valid": data[flag] === true, "value": data }
    }

    var value = data[key]
    if (!value || typeof value !== "object" || Array.isArray(value))
        return { "valid": false }
    return { "valid": validPayload(key, value, context || {}), "value": value }
}

function object(value) {
    return value !== null && typeof value === "object" && !Array.isArray(value)
}

function fields(value, schema) {
    if (!object(value))
        return false
    for (var key in schema) {
        var rule = schema[key], field = value[key]
        if (typeof rule === "function" ? !rule(field) : typeof field !== rule)
            return false
    }
    return true
}

function oneOf(values) {
    return function(value) { return values.indexOf(value) >= 0 }
}

function listOf(rule) {
    return function(value) { return Array.isArray(value) && value.every(rule) }
}

function string(value) { return typeof value === "string" }
function positiveInteger(value) { return Number.isInteger(value) && value > 0 }
function repository(value) {
    return string(value) && /^[A-Za-z0-9_.-]+\/[A-Za-z0-9_.-]+$/.test(value) && value.split("/").indexOf("..") < 0
}
function timestamp(value) { return string(value) && isFinite(Date.parse(value)) }

function validCard(value) {
    return fields(value, {
        id: "string", repo: repository, kind: oneOf(["issue", "pr"]), number: positiveInteger,
        title: "string", url: "string", lane: oneOf(["ready", "working", "review", "blocked", "merged"]),
        isDraft: "boolean", checkState: oneOf(["pass", "pending", "fail", "none", "unknown"]),
        checksAvailable: "boolean", reviewState: oneOf(["approved", "required", "changes_requested", "none", "unknown"]),
        mergeState: oneOf(["clean", "dirty", "blocked", "unknown"]),
        author: function(v) { return v === null || string(v) },
        labels: listOf(string), assignees: listOf(string), updatedAt: timestamp,
        linkedIssues: listOf(positiveInteger), blockedReason: "string",
        blockedBy: listOf(function(v) { return fields(v, {number: positiveInteger, state: oneOf(["open", "closed"]), title: "string"}) })
    }) && value.id === value.repo + "#" + value.kind + ":" + value.number
}

function validPayload(key, value, context) {
    if (key === "config") {
        if (!fields(value, {version: oneOf([1]), activeRepo: function(v) { return v === null || repository(v) },
            repositories: listOf(function(v) { return fields(v, {repo: repository, path: function(p) { return p === null || string(p) && p[0] === "/" }}) })}))
            return false
        if (value.activeRepo !== null && !repositoryEntry(value.repositories, value.activeRepo))
            return false
        if (value.access !== undefined) {
            if (!object(value.access))
                return false
            for (var owner in value.access) {
                if (!["pending", "selected", "gh"].includes(value.access[owner]))
                    return false
            }
        }
        if (value.windows !== undefined) {
            if (!Array.isArray(value.windows) || !value.windows.every(repository))
                return false
            var seenWindows = {}
            for (var i = 0; i < value.windows.length; ++i) {
                var folded = value.windows[i].toLowerCase()
                if (seenWindows[folded])
                    return false
                seenWindows[folded] = true
            }
        }
        return true
    }
    if (key === "auth")
        return fields(value, {host: oneOf(["github.com"]), owner: "string", mode: oneOf(["selected", "gh"]),
            credential: oneOf(["available", "environment", "github_cli"]), account: "string"})
            && (!context.owner || value.owner.toLowerCase() === context.owner.toLowerCase())
    if (key === "snapshot") {
        var count = function(v) { return Number.isInteger(v) && v >= 0 }
        return fields(value, {repo: repository, fetchedAt: timestamp, items: listOf(validCard),
            counts: function(v) { return fields(v, {ready: count, working: count, review: count, blocked: count, merged: count}) },
            truncated: function(v) { return fields(v, {issues: "boolean", openPrs: "boolean", mergedPrs: "boolean"}) }})
            && (!context.repo || value.repo === context.repo)
            && value.items.every(function(card) { return card.repo === value.repo })
    }
    return validCard(value) && fields(value, {body: "string", createdAt: timestamp,
        checks: listOf(function(v) { return fields(v, {name: "string", state: oneOf(["pass", "pending", "fail", "unknown"])}) })})
        && (!context.repo || value.repo === context.repo && value.kind === context.kind && value.number === context.number)
}

function shouldRequestDetail(detailOpen, visibleCardId, requestedCardId, forceRetry) {
    return Boolean(forceRetry) || !detailOpen || visibleCardId !== requestedCardId
}

function isCurrentDetail(detailOpen, visibleCardId, requestCardId) {
    return Boolean(detailOpen) && visibleCardId === requestCardId
}

function limitedSources(snapshot) {
    var truncated = snapshot && snapshot.truncated ? snapshot.truncated : {}
    var limited = []
    if (truncated.issues)
        limited.push("issues")
    if (truncated.openPrs)
        limited.push("open PRs")
    return limited
}

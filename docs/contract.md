# V1 protocol: QML ↔ Python

Change this file and both implementations together for breaking changes.

## Invocation and framing

Both hosts invoke `python3 -B <app-dir>/../backend.py <command> [options]` via `Quickshell.Io.Process.command` as an argv array. Resolve the backend from the decoded local `Qt.resolvedUrl(".")` directory plus `/../backend.py`; `<app-dir>` is the development `app/` or installed `PREFIX/share/omarchy-kanban/app/`, independent of the working directory. The standalone application and bar plugin share this backend. One process handles one request; stdout contains exactly one UTF-8 JSON object followed by `\n`, with no progress text. Diagnostics go to stderr. Every reply has `{ "version":1, "ok":true, "command":"...", "data":{...} }` or `{ "version":1, "ok":false, "command":"...", "code":"...", "message":"...", "retryable":false, "retryAt":"ISO-8601 UTC" }`, where `retryAt` is optional and is present for a rate-limited GraphQL response when its failed response supplies GitHub's reset header. A domain failure still exits 0 once it has written a valid error reply; malformed arguments or backend crashes exit nonzero. QML treats missing/invalid JSON, nonzero exit, and timeout (45 s for snapshot, 15 s for other commands) as `backend_error`. Unknown fields may be ignored; required fields below must always be present.

`app/ProjectWindow.qml` owns one `app/Controller.qml` per project window. Each
Controller owns a single backend `Process` and serializes its commands through it.
Pending refresh/detail requests with the same identity are replaced; a reply is
applied only when its request generation is still current. Process exit and
stdout completion are both observed before the next request starts because
Quickshell does not guarantee their signal order. A repository switch never
allows an older snapshot or detail response to replace the new repository's
visible state.

Commands (each mutating command rewrites config atomically, then returns the config data):

| CLI | Success `data` |
| --- | --- |
| `config` | `{config}` |
| `repo-add --repo OWNER/REPO [--path ABS_PATH]` | `{config}` |
| `repo-select --repo OWNER/REPO` | `{config}` |
| `repo-remove --repo OWNER/REPO` | `{config}` |
| `windows-set [--repo OWNER/REPO ...]` | `{config}` |
| `auth-set --owner OWNER --mode selected\|gh` | `{config}` |
| `auth-status --owner OWNER` | `{auth}` |
| `open-token-page --owner OWNER` | `{opened:true}` |
| `store-token --owner OWNER` | `{launched:true}` |
| `gh-login` | `{launched:true}` |
| `snapshot [--repo OWNER/REPO]` | `{snapshot}`; defaults to active repo |
| `detail --repo OWNER/REPO --kind issue\|pr --number N` | `{item}` |
| `open-list --repo OWNER/REPO --kind merged` | `{opened:true}` |
| `open-item --repo OWNER/REPO --kind issue\|pr --number N` | `{opened:true}` |
| `open-project --repo OWNER/REPO` | `{opened:true}` |

`OWNER/REPO` must match GitHub's conventional owner/repo name characters (`[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+`), with no `..` segment. Paths must be absolute and canonical in stored config. `repo-add` requires a supplied path to be an existing directory before canonicalizing it; config load validates the stored syntax and canonical form without requiring that optional directory to still exist. `open-project` requires the configured path to exist when invoked. `open-list` constructs `https://github.com/OWNER/REPO/pulls?q=is%3Apr+is%3Amerged` from the validated configured repository. `open-item` constructs the HTTPS URL from validated identity; all three open commands launch `xdg-open` with an argv array. No shell execution or arbitrary URL from GitHub data. Project addition, selection and removal are explicit; snapshot never auto-discovers repositories. A `--repo` that is not configured replies `not_found`.

Errors use `code` from `no_repo`, `invalid_repo`, `invalid_path`, `not_found`, `access_pending`, `auth_required`, `keyring_unavailable`, `credential_missing`, `credential_invalid`, `gh_unavailable`, `forbidden`, `rate_limited`, `offline`, `gh_error`, `config_invalid`, `backend_error`; `message` is safe to display. GitHub fetches may fail entirely with `ok:false`; QML retains the last successful snapshot for that repo and marks it stale with its original `fetchedAt`.

Each window refreshes its own repository every 300 seconds only while that
window is visible. A timed refresh skips a repository until a retained rate-limit `retryAt` has passed; manual refresh (`r`, Refresh, Retry, or middle click) still reads it. Manual and timed refresh keep a successful board displayed
until a replacement succeeds. Failures are stored per repository so switching
projects cannot mislabel one repository with another repository's stale/error
state. When a config response changes a repository owner's effective access
mode, the app discards that repository's retained snapshot and error before
it displays the returned config; a failed selected-mode refresh can never
expose a stale `gh`-account snapshot.

## Config and snapshot shapes

`config` is `{ "version":1, "activeRepo":"OWNER/REPO"|null, "repositories":[{"repo":"OWNER/REPO","path":"/absolute/path"|null}], "access":{"OWNER":"pending"|"selected"|"gh"}, "windows":["OWNER/REPO"] }`. `access` is optional: an absent owner entry means `gh`, preserving the existing GitHub CLI behavior. `windows` is also optional; absent or empty means no windows are remembered. A config read never adds either optional key. Legacy config is accepted and is not migrated or rewritten by a read. Adding the first repository for an owner with no access entry writes `pending`; reads and status probes for that owner fail with `access_pending` without invoking the keyring or `gh`, and the app presents the choice again after reopening. `auth-set` replaces pending with an explicit `selected` or `gh` entry. `windows-set` atomically replaces the ordered, duplicate-free list with its configured `--repo` arguments. The config lives in `~/.config/omarchy-kanban/config.json`. `repo-add` sets a newly added repo active; re-adding a configured repo leaves the active repo unchanged and updates its path only if `--path` is supplied. Removing a repository prunes it from `windows` when that key exists; removing the active repository also selects the first remaining repository or null. Invalid config fails visibly; never overwrite it with defaults. Protect atomic writes with a same-directory temporary file, fsync, and rename.

`config.activeRepo` is the last used project: a fresh launch opens it and a
successful picker choice persists it through `repo-select`. Each Controller keeps
its own repository identity; receiving shared config never changes another
window's project merely because `activeRepo` changed. Config and access changes
are shared across open windows, including credential cache invalidation.

## GitHub access

Access is limited to `github.com` and selected per resource owner. `gh` means the existing GitHub CLI login with its present permissions. `selected` means one fine-grained personal access token stored in the system keyring for that owner; adding repositories to that token later does not require another credential. The recommended permissions are Issues: read, Pull requests: read, Commit statuses: read, and the implicit Metadata: read. Checks and Contents permissions are not requested.

Run `bin/omarchy-kanban-store-token OWNER` in a terminal to enter or replace a selected-repository token. The helper prompts through Python `getpass` and sends the secret only on stdin to `secret-tool store --label=... service github.com owner OWNER`. The backend retrieves it with `secret-tool lookup service github.com owner OWNER`, captures stdout privately, and supplies it only as `GH_TOKEN` in each read-only `gh` child's environment. Tokens never appear in backend argv, protocol JSON, diagnostics, config, or source. Backend reads never invoke `gh auth token`, `gh auth login`, or `gh auth switch`, and selected mode never falls back to the GitHub CLI login. In `gh` mode, child processes use the standard GitHub CLI credential precedence, including any ambient `GH_TOKEN` or `GITHUB_TOKEN`; this mode does not switch accounts or broaden the effective credential.

`auth-status` resolves the credential exactly as a board read does, validates it
with `gh api user`, and returns `{ "host":"github.com", "owner":"OWNER",
"mode":"selected"|"gh", "credential":"available"|"environment"|"github_cli",
"account":"LOGIN" }`. In `gh` mode, `environment` means an effective ambient
token is present; otherwise `github_cli` means the GitHub CLI resolves its stored
login. The account always describes that effective credential, so an ambient
token is never labeled with a stored CLI account. In selected mode the probe
uses only the nonempty keyring token; failures remain the specific safe errors
above. It returns no token or token-derived value other than GitHub's account
login. There is no multi-account manager or Enterprise-host mode. Snapshot and
detail data is not cached by the backend; each invocation resolves the
configured owner mode anew, so identity-sensitive results cannot cross modes
inside the adapter.

`open-token-page` opens only GitHub's official fine-grained token creation page.
Its fixed query pre-fills `target_name=OWNER`, `issues=read`,
`pull_requests=read`, and `statuses=read`; Metadata read is implicit. Repository
selection remains on GitHub, and opening the template does not assert that the
eventual token has those permissions or repositories. `store-token` launches
`bin/omarchy-kanban-store-token OWNER` through stock `omarchy-launch-terminal`; the secret is
entered only through that helper's terminal `getpass` prompt. `gh-login` launches
the fixed argv `gh auth login --web --hostname github.com` in the terminal only
after a user action. It can change the global active `gh` account and is never
automatic. Before launching it, the app clears every retained board, error,
and detail because the effective identity can change for every `gh`-mode owner.
None of these commands accepts a token or arbitrary command/URL.

Native token replacement and Retry must explicitly invalidate
retained snapshots and errors for every repository owned by that credential
before refreshing. A replacement token does not change the configured access
mode, so config-difference invalidation alone cannot identify that identity
change.

Credential lookup and all GitHub reads share the command's single request deadline: 40 seconds for a snapshot and 10 seconds for detail and auth-status, both below the app timeout. Time spent waiting on the keyring reduces the time available to `gh`; the backend does not restart the budget between subprocesses.

Snapshot reads use one hand-written `gh api graphql --include` query per page; detail keeps `gh issue|pr view --json`. Snapshot pages request issues with `first:50`, open and merged pull requests with `first:30` ordered by `updatedAt` descending, labels `first:10`, assignees `first:5`, check-rollup contexts `first:20`, closing issue references `first:10`, and issue blockers `first:10`, plus `rateLimit { cost resetAt }`. They paginate with `pageInfo` through the stated caps and normalize connections to the card builders' existing list shapes. A failed included GraphQL response's `x-ratelimit-reset` header is the source of a `rate_limited` reply's `retryAt`; the REST rate-limit endpoint is a different pool and an exhausted GraphQL request cannot truthfully obtain `rateLimit.resetAt`. PR reads normally request `statusCheckRollup`. If GitHub rejects that optional field for the selected token's granted access, including a partial GraphQL `errors` response, a selected-mode snapshot or PR detail retries once without it only when the permission rejection identifies that field. The retry uses the same selected token. A result from that fallback has `checkState:"unknown"` and detail `checks:[]`; it is never treated as passing. Authentication, repository permission, network, and unrelated GraphQL failures are returned unchanged and are not retried.

`snapshot` is `{ "repo":"OWNER/REPO", "fetchedAt":"ISO-8601 UTC", "items":[Card], "counts":{"ready":0,"working":0,"review":0,"blocked":0,"merged":0}, "truncated":{"issues":false,"openPrs":false,"mergedPrs":false} }`. Sort cards within each lane by `updatedAt` descending, then kind and number. Fetch GraphQL pages up to 1,000 open issues, 1,000 open PRs, and 30 recently merged PRs. Reaching a bound sets the corresponding `truncated` flag because further pages might exist. Never present a first-page-only board as complete.

`Card` is `{ "id":"OWNER/REPO#pr:123", "repo":"OWNER/REPO", "kind":"issue"|"pr", "number":123, "title":"...", "url":"https://github.com/...", "lane":"ready"|"working"|"review"|"blocked"|"merged", "isDraft":false, "checkState":"pass"|"pending"|"fail"|"none"|"unknown", "checksAvailable":true, "reviewState":"approved"|"required"|"changes_requested"|"none"|"unknown", "mergeState":"clean"|"dirty"|"blocked"|"unknown", "author":"login"|null, "labels":["name"], "assignees":["login"], "updatedAt":"ISO-8601 UTC", "linkedIssues":[123], "blockedBy":[{"number":12,"state":"open"|"closed","title":"..."}], "blockedReason":"..." }`. For issues, PR-only fields are `false`, `none`, `true`, `none`, `unknown`, and `[]`. Pull requests and issues without native dependencies have `blockedBy:[]`. The GitHub CLI bulk issue read fetches up to 50 dependency nodes per issue; Card exposes the first 10. An issue with open dependencies has a `blockedReason` such as `blocked by #12, #15`; a blocked pull request has `checks failed`, `<check name> failed` when exactly one named check failed, `changes requested`, or `merge conflict`, in lane-derivation priority order. Other cards have an empty `blockedReason`. A `detail` item includes all Card fields plus `body` (plain Markdown string), `createdAt`, and `checks:[{"name":"...","state":"pass"|"pending"|"fail"|"unknown"}]`. Backend strips control characters and caps displayed title/body length (title 500, body 20,000 characters). When the selected-token fallback omits `statusCheckRollup`, `checksAvailable` is false, `checkState` is `unknown`, and `checks` is empty; the UI labels checks unavailable and never passing.

Lane derivation, in priority order: merged PR → `merged`; open issue with at least one open native GitHub dependency in `blockedBy`, or bearing a case-insensitive `blocked` or `status:blocked` label → `blocked`; other open issue, including one whose dependencies are all closed, → `ready`; open draft PR → `working`; other open PR with a failed check, changes requested, or dirty merge → `blocked`; open PR with all reported checks passing, review state approved or none, and clean merge → `ready`; remaining open PR → `review`. Issue dependencies are read as part of the bounded, paginated issue request, never with a request per issue. `checkState` is `fail` if any check failed, else `pending` if any is queued/in progress, else `unknown` if any cannot be classified, else `pass` if one or more all succeeded, else `none` if no checks were reported. A PR with no checks, unknown checks, pending checks, unknown merge status, or required review cannot be called ready. `linkedIssues` comes only from GitHub `closingIssuesReferences` where available. Suppress an open issue's separate card when its number appears in any open PR's `linkedIssues`; display its number/title in that PR's card/detail instead. Never infer linkage from title text, branch names, or project-specific conventions. An unlinked issue remains visible.

### Plugin host IPC

The shell plugin target `io.github.broken-branch.kanban` exposes `open(): void`,
`openProject(repo: string): void` and `closeAll(): void`. For example, a binding
can call `omarchy-shell io.github.broken-branch.kanban open`. `open` (also left click) toggles
the project popup. `openProject` opens or shows the given saved repository
without duplicating its window, and remembers it within this plugin instance.
Unknown repositories follow the existing config fallback; IPC does not add
repositories. `closeAll` closes all this service's board windows, stops their
controllers and leaves the shell alive. Ctrl+Q has the same plugin behavior.
Compositor focus policy remains authoritative.

The bar-widget host supplies its capability-scoped shell proxy through
`bar.shell`; the widget resolves its own service with
`bar.shell.serviceFor("io.github.broken-branch.kanban")`. It does not rely on a
top-level `shell` property, which third-party bar-widget injection does not provide.

Plugin startup opens no boards and loads saved project config for summary polling.
The plugin never restores `config.windows` and never sends `windows-set`; ordinary
config reads may carry that field without giving it a plugin lifecycle effect.
The shared `repo-remove` command still prunes a deleted repository from `windows`
when that key exists. Both hosts share the existing config path, keyring
attributes and explicit access choices.

## Plugin service polling

The plugin service shares one serialized backend process between its summary reads
and all plugin board controllers. Each controller retains its generation guards,
same-key pending-read replacement, exact protocol validation, and exit-plus-stdout
completion. Deadlines start when a queued request gets the process: 45 seconds for
`snapshot`, 15 seconds otherwise. Closing a board cancels its queued/active work
without stopping the service or another board.

Startup loads saved configuration without opening a board. When `badgeLane` is
Review or Blocked, every `refreshIntervalSec` (60–3600 seconds, default 300) loads
configuration and requests one existing bounded `snapshot --repo OWNER/REPO` per
saved project. This includes projects with no open window. None disables periodic summary polling. Opening
the popup or middle-clicking refreshes configuration and project counts on demand,
including when None is selected. Open windows keep their existing refresh timers.

Only validated snapshot lane counts contribute to the badge. A periodic service poll skips a project until its retained rate-limit `retryAt` passes, while popup-open and middle-click refreshes remain manual reads. Initial/unavailable
reads, access pending, invalid replies and failed reads make that project's count
unavailable; config failure makes the entire summary unavailable. Access changes
and credential invalidation discard affected counts and obsolete queued replies.
The badge is `?` whenever a saved project's count is unavailable, never a partial
sum; otherwise it is the selected lane's sum, hidden at zero or for None. The popup
shows all five counts per project or “unavailable”. Existing counts remain visible
during a refresh until success replaces them or failure marks them unavailable.

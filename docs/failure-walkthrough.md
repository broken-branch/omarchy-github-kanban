# GitHub access failure walkthrough

This is an offline case for the supplied revision, `63ceeae`. Backend tests run real `backend.py` processes against fake `gh`, `secret-tool`, and launchers in temporary homes (`tests/backend_test_support.py:227–278`). Board descriptions below come from source and JavaScript assertions, not a rendered native view.

`B` means `BackendTest` in `tests/test_backend.py`; `S` means `SelectedAccessTest` in `tests/test_selected_access.py`; `P` means `PendingAccessTest` in `tests/test_pending_access.py`. Test names below are exact method names.

## Shared failure display

`backend.py:547–556` emits one error JSON object with `ok:false`, a safe message, code, and `retryable`. Domain errors still exit 0. A failed snapshot supplies no replacement `data` or `fetchedAt`; `B.test_gh_failures_are_explicit_and_stale_safe` also checks that saved config bytes stay unchanged.

For snapshot failures, `app/Controller.qml:172–183` stores the error per repository. With no cards, the board says **Board unavailable**, shows the error, and offers Retry (`app/views/BoardModel.js:83–108`). With retained cards, it keeps them and shows the error and original update time (`app/views/BoardView.qml:89–122`). Below, **board error** means this behavior, with the backend message and code. `tests/test_board_model.js:55–64` pins the initial error and retained-empty-snapshot messages; populated-board retention is source evidence here.

Detail failures appear in the detail panel with Retry (`app/Controller.qml:185–190`, `app/views/DetailView.qml:122–151`). Access-panel failures use `app/Bridge.js:103–120`. Changing access mode or retrying/replacing a credential clears affected retained boards (`app/Controller.qml:133–137,296–332`); JavaScript assertions in `tests/smoke/test_bridge.js:94–118` pin cache invalidation.

## GitHub and credential cases

| Trigger | Backend behavior and location | User-facing result | Existing test |
| --- | --- | --- | --- |
| Selected token cannot read `statusCheckRollup` during PR detail; fake `gh` exits 1. | `backend.py:280–294` retries once without that field using the same token. Returns `checkState:"unknown"`, `checksAvailable:false`, and `checks:[]`. | Detail says checks are unavailable for this credential and are not treated as passing (`app/views/DetailView.qml:337`). | `S.test_selected_pr_checks_permission_retry_is_narrow_and_unknown` |
| Selected snapshot has partial GraphQL check-permission errors, with fake `gh` exiting 0. | `backend.py:207–214,260–265,296–304` detects the named permission failure and repeats the snapshot reads without checks. | Cards remain available; PRs show **Checks unavailable** (`app/views/CardView.qml:27–28`). | `S.test_selected_snapshot_recovers_from_partial_graphql_check_permission_errors` |
| Authentication required in `gh` mode. | `backend.py:59–64` returns `auth_required`, not retryable. The same branch recognizes bad credentials and HTTP 401; these literal variants are not separate test inputs. | Board error: “GitHub authentication is required.” The access panel explains a missing or expired CLI credential. | `B.test_gh_failures_are_explicit_and_stale_safe` |
| Selected token reports “authentication required: token expired”. | `backend.py:61–63` returns `credential_invalid`, not retryable. `auth-status` probes the effective account via `backend.py:476–486,164–165`. | Board error: “The selected-repository credential was denied or has expired.” The access panel reports the token denial too. | `S.test_selected_access_classifies_credential_repo_network_and_missing_gh`; `S.test_auth_status_probes_the_effective_credential_and_reports_denial` |
| Selected credential is missing, or the fake keyring is locked. | `backend.py:83–104,119–123` returns `credential_missing` or `keyring_unavailable`. No `gh` call occurs; no fallback to CLI credentials. | Board error identifies the missing credential or unavailable keyring; the access panel has matching explanations. | `S.test_selected_access_never_falls_back_when_credential_is_unavailable` |
| GitHub returns `HTTP 403 forbidden`. | `backend.py:71–72` returns `forbidden`, not retryable. | Board error: “GitHub denied access to this repository.” Access help suggests checking token repository selection and organization approval; it does not establish the cause. | `B.test_gh_failures_are_explicit_and_stale_safe`; `S.test_selected_access_classifies_credential_repo_network_and_missing_gh` |
| DNS failure: “could not resolve host”. | `backend.py:69–70` returns retryable `offline`. | Board error: “GitHub request could not be completed.” | `B.test_gh_failures_are_explicit_and_stale_safe`; `S.test_selected_access_classifies_credential_repo_network_and_missing_gh` |
| A GitHub subprocess times out, including after keyring lookup uses part of the budget. | `backend.py:77–81,136–154,504–513` uses one deadline: 40 seconds for snapshot, 10 for detail. A `gh` timeout returns retryable `offline`. | Board error or detail error, according to the request. | `B.test_command_deadlines_precede_qml_timeouts`; `B.test_selected_access_shares_elapsed_request_budget` |
| “API rate limit exceeded”, with or without a reset header. | `backend.py:47–68` returns retryable `rate_limited`; a valid `x-ratelimit-reset` becomes `retryAt` in `backend.py:552–553`. The header test expects `2026-01-01T00:01:00Z`. | Without a reset: board error “GitHub rate limit reached.” With one: “GitHub rate limit reached; retrying at …”. Timed refresh waits; manual refresh remains possible (`app/Controller.qml:173–182,220–228`). | `B.test_gh_failures_are_explicit_and_stale_safe`; `B.test_graphql_rate_limit_uses_the_failed_graphql_response_reset_header` |
| Unexpected `gh` failure, or an unrelated GraphQL resolver failure during detail. | `backend.py:75,155–158,286–294` returns retryable `gh_error`. The unrelated detail failure makes only one call; it does not trigger the check fallback. | Board or detail error: “GitHub request failed.” | `B.test_gh_failures_are_explicit_and_stale_safe`; `S.test_selected_pr_checks_permission_retry_is_narrow_and_unknown` |
| `gh` executable is absent. | `backend.py:151–152` returns `gh_unavailable`, not retryable. | Board error: “GitHub CLI is unavailable.” The access panel explains that the CLI is missing or unavailable. | `S.test_selected_access_classifies_credential_repo_network_and_missing_gh` |
| A new owner still has `pending` access. | `backend.py:115–123,476–479` returns `access_pending` for snapshot, detail, and auth status before invoking `gh` or the keyring. | The app opens the access choice and suppresses refresh (`app/Controller.qml:160–169,220–222`). | `P.test_new_owner_pending_survives_reopen_without_gh_or_keyring_calls` |

## Other tested failure boundaries

| Trigger | Backend behavior and location | User-facing result | Existing test |
| --- | --- | --- | --- |
| Malformed saved config, or a stored relative/noncanonical project path. | `backend.py:424` calls `backend_config.py:89–156`; returns `config_invalid` without replacing the bad file. | “Could not load saved projects”, the error, and Retry (`app/ProjectWindow.qml:169–204`). | `B.test_invalid_config_is_visible_and_never_overwritten`; `B.test_stored_paths_must_be_absolute_and_canonical`; `tests/smoke/test_bridge.js:46–49` |
| Invalid repo name or supplied project path; unconfigured repository; no selected repository. | `backend.py:428–429,447,505–507` delegates validation (`backend_config.py:34–63,186–191`). Returns `invalid_repo`, `invalid_path`, `not_found`, or `no_repo`. | Add errors stay in setup; selection errors use the status line; a snapshot failure uses the board error. A confirmed empty config normally opens setup (`app/Controller.qml:197–203`, `app/Bridge.js:20–27`). | `B.test_invalid_repo_path_and_missing_entries_are_domain_errors` |
| Open folder has no path, or its saved directory was deleted. | `backend.py:522–527` returns `invalid_path`; a deleted directory does not invalidate config reads. | Action error in the board's status line (`app/ProjectWindow.qml:19–21`). | `B.test_deleted_stored_path_keeps_config_valid_until_open`; `B.test_missing_project_path_and_launcher_failure_are_explicit` |
| `xdg-open` exits 1, or an open command has an invalid/unconfigured repository. | `backend.py:347–353,514–527` returns `backend_error` for launch failure; validation rejects bad targets before launch. | Action error in the status line; no replacement snapshot. | `B.test_missing_project_path_and_launcher_failure_are_explicit`; `B.test_open_commands_use_only_validated_canonical_targets`; `B.test_open_merged_list_validates_repository_and_uses_canonical_target` |
| Required CLI arguments are missing. | `backend.py:530–531` lets argparse exit 2, without JSON. | If a UI request encounters a nonzero exit, `app/RequestQueue.qml:66–69` reports `backend_error` in that request's error surface. | `B.test_malformed_arguments_exit_nonzero_without_json_reply` |
| Bad reply framing, missing fields, unknown error code, invalid snapshot, or mismatched detail identity. | These are client protocol checks, not an additional backend fallback. `backend.py:546–555` defines the normal envelope; `app/RequestQueue.qml:76–90` rejects invalid replies as `backend_error`. | Error in the affected board, detail, config, or action surface. | `tests/smoke/test_bridge.js:23–32,183–211` (top-level assertions, not named test methods) |

Reported failing checks, changes requested, merge conflicts, and issue blockers are valid card data. They can place cards in Blocked (`backend.py:305–310`, `backend_cards.py:106–121,194–205`); `B.test_snapshot_derives_lanes_checks_sorting_and_deduplicates_linked_issue` pins those cases. They do not mean GitHub access failed.

## Fake backend and a fixed gap

`tests/fixtures/fake_backend.py` emits protocol replies directly; it does not call `backend.py`. Its native probe coverage is source evidence only:

- First `config` call fails with `config_invalid`, then succeeds (fixture lines 79–86). The expected config error view is pinned by `scripts/app-probe:175–182`, probe label `config-error`.
- A `KANBAN_PROBE_RATE` marker makes snapshot return `rate_limited` and a reset one minute ahead (fixture lines 102–109). `scripts/app-probe:202–211`, `rate-limit-backoff`, checks the displayed time and skipped timed refresh. This fake sets `retryable:false` (`fake_backend.py:55`); the real backend sets it true. The controller uses `retryAt` for backoff.
- Detail number 99 sleeps for 60 seconds (fixture lines 112–118). `scripts/app-probe:223–227`, `request-timeout`, expects `backend_error` in detail and the child to exit. This exercises the UI deadline, unlike the mocked `gh` timeout tests above.
- A `KANBAN_PROBE_WINDOWS_FAIL` marker returns `backend_error` (fixture lines 93–101). `scripts/app-probe:343–350`, `failed-last-window-write`, expects the last window to close and remembered windows to remain unchanged. Real writes route through `backend.py:460–465` and `backend_config.py:159–183`; this fake does not simulate a real filesystem error. Fixture guards for invalid `repo-select` arguments and unsupported commands (lines 87–90,126–127) have no dedicated assertion here.

**Fixed gap:** `docs/contract.md:102` promises selected-mode snapshot fallback for a named check-permission rejection. When this walkthrough was written, `FAKE_GH_CHECKS_DENIED=1` made the snapshot return `forbidden` after two calls (issues, then open PRs): `graphql_list` in `backend.py` called `run_gh` outside its `try`, so the nonzero-exit `DomainError` never became `ChecksPermissionDenied` and the fallback was skipped. `run_gh` now sits inside the `try`, so the snapshot falls back to a snapshot without checks. `tests/test_selected_access.py` pins it in `test_selected_snapshot_recovers_from_nonzero_gh_check_permission_errors`.

## Commands and observed output

Run from the repository root. No installs or network are needed; the portable script uses Python 3 and installed Node with built-in modules only.

Command: `sh scripts/check-portable`. Exit status: **0**. Trimmed combined output:

```text
Ran 32 tests in 6.521s

OK
.....
----------------------------------------------------------------------
Ran 5 tests in 0.009s

OK
board fixture tests passed
app bridge smoke tests passed
check-portable: plugin manifest passed
check-portable: passed
```

The snapshot gap above was reproduced with the test harness's fake `gh` and `FAKE_GH_CHECKS_DENIED=1` (`tests/backend_test_support.py:53`) on a selected-mode snapshot request: one `forbidden` reply after two `gh` calls. The partial-response and detail fallbacks behaved as their tests expect.

## Why unavailable instead of empty

`docs/contract.md:40–49` says failed reads keep the last successful snapshot and its original time; the backend supplies no new snapshot on failure. `app/views/BoardModel.js:83–108` distinguishes **Board unavailable** from **This repository has no cards**, so a failed fetch does not claim a successful empty result.

## What this does not cover

No live GitHub run, real credentials, keyring session, organization approval, or actual rate-limit recovery was tested. Native Qt/Quickshell views and `scripts/app-probe`/`scripts/plugin-probe` were not exercised. GitHub 404 classification and malformed GitHub JSON have code paths (`backend.py:73–74,159–162`) but no dedicated injection in these backend tests; local unconfigured-repository and malformed client-protocol tests do not prove those cases.

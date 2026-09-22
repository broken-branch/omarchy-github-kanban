# Native desktop design

The plugin and standalone application share one code base:
`app/ProjectWindow.qml` holds the board and window, `app/Windows.qml` manages
shared live windows, and `app/Controller.qml` owns backend work for each window. The bar
plugin opens the same board windows as the standalone application.

## Hosts

The standalone `app/shell.qml` and root `BarWidget.qml` plugin share `Windows`,
`ProjectWindow`, controllers, backend and theme adapter. Standalone windows have
class `io.github.broken-branch.kanban`; plugin windows inherit the shell process's window
class. Both use `Kanban — OWNER/REPO` titles. Only the standalone host restores
the remembered list or sends `windows-set`, and it quits when its last window
closes. Plugin startup opens nothing; closing a window, Ctrl+Q, or `closeAll()`
leaves the shell running and leaves the remembered list untouched. The shared
Remove action sends `repo-remove`, which may prune the deleted repository from
that list. The bar icon uses the shell's live
foreground, font and orientation. Left click and `open()` IPC toggle an anchored
keyboard popup; `openProject(repo)` still opens or raises the selected board.
Each saved project has a row with Ready, Working, Review, Blocked and Merged
counts, or “unavailable”. Arrow keys select a row; Enter or click opens its board;
Escape dismisses the popup. The final “Add a project…” row opens setup in a window.
Middle click refreshes all projects.

A GitHub rate-limit error with a reset time is rendered on the board status line
and its popup row as `GitHub rate limit reached; retrying at HH:MM`, using the
system local zone. Timed window refresh and service polling leave that repository
alone until then; `r`, Refresh, Retry, and middle click remain explicit reads.

Polling, settings and badge rules: `contract.md`, Plugin service polling.

## Root, identity and lifecycle

Shared application QML lives below `app/`. `app/shell.qml` manages one `ProjectWindow` per open project, each
with a normal resizable `FloatingWindow` titled `Kanban — OWNER/REPO` (or `Kanban`
before a project is loaded), initially 1120×720 logical pixels and minimum 620×440. A tiling compositor
may choose different actual dimensions. There is no injected `shell` or
`manifest` and no dependency on the Omarchy shell process.

`//@ pragma AppId io.github.broken-branch.kanban` sets the Wayland application identity.
The architecture probe on Quickshell 0.3.1 / Qt 6.11 / Hyprland reports class
`io.github.broken-branch.kanban`; project titles let compositor rules place each window. The desktop entry
`io.github.broken-branch.kanban.desktop` and icon use matching names, with
`Exec=omarchy-kanban` and `Terminal=false`. This uses the documented Quickshell
[AppId pragma](https://quickshell.org/docs/v0.3.0/guide/advanced/#appid).
No compositor rule or app_id workaround is required.

`bin/omarchy-kanban` resolves symlinks to its own real path with `readlink -f`.
In development it finds `../app`; installed it finds
`../share/omarchy-kanban/app`. Both layouts put `backend.py` and its Python
modules beside the `app/` directory. The launcher needs POSIX sh plus the stock
Linux `readlink`, `cksum`, `cut`, `flock`, and Quickshell commands. Its config path
is absolute, independent of the caller's working directory. The Makefile takes
`PREFIX` and `DESTDIR`: executable in `PREFIX/bin`, assets in
`PREFIX/share/omarchy-kanban`, desktop file in `PREFIX/share/applications`, icon
in the matching hicolor directory. Staging must not run or install the app into
the live system. Install/update/uninstall own only those artifacts.

The `window` IPC target exposes `openNextProject(): void` and `quit(): void`.
The launcher calls `qs ipc -p <app-dir> call -- window openNextProject`.
It opens the first saved project in config order without an open window; when
all saved projects have windows, it shows the last used project's window,
restoring visibility and clearing minimization. New windows are placed by the
compositor on the launching workspace; the app does not move them or synthesize
focus or input. Compositor focus policy remains authoritative.
The launcher first tries this IPC call, then takes a per-config runtime `flock`
and checks the same IPC again before starting `qs -p <app-dir> -n` as its child
with the lock descriptor closed. The launcher holds the lock while `qs` runs;
contenders retry IPC at 100 ms intervals for at most five seconds, then report a
startup error. Kernel cleanup releases the lock when the launcher exits, even if
a child of `qs` survives; its empty file may remain. No daemon or unbounded polling is used.
Separate development and installed config paths are separate instances.

Each window has its own Controller, project identity, board state and visible-only
300-second refresh timer. The picker changes that window only; **Open in new
window** opens the picker to choose a project for another window. Choosing an
already open project shows its existing window instead of duplicating it.
`config.activeRepo` follows the last successful picker choice and determines the
project opened by a fresh app-menu launch; it is not a window identity.
Window close stops that Controller's timer and backend work and leaves the other
windows running. The ordered set of open projects is stored in `config.windows`:
a normal close removes that project, while Ctrl+Q or explicit quit IPC exits
without changing the list so one window per still-saved project is restored in
order on the next launch. An absent or empty list opens the last-used project as
before. Closing the last window or explicit quit IPC exits the app.
Escape dismisses picker/editor, setup/access or detail first; at the outermost
board it closes that window. Text entry and focused detail scrolling block board
shortcuts. Closing pending access onboarding preserves pending configuration.

Resolve the backend from the decoded local directory URL of the QML file, then
append `/../backend.py`. Resolving that parent directly with `Qt.resolvedUrl` can
yield Quickshell's blackhole URL under the standalone root. The theme helper
resolves beside `ThemeSource.qml`; neither helper depends on the host root.
Each Controller retains one serialized Process, same-key pending-read replacement,
generation guards, exit-plus-stdout completion, exact protocol validation, and
45-second snapshot / 15-second other-command deadlines. Repository/owner access
changes and token replacement/Retry invalidate identity-sensitive success and
error caches before display. Config loading, confirmed empty, and config failure
remain separate visible states. Reads do not rewrite legacy configuration;
`~/.config/omarchy-kanban/config.json` and keyring service/owner attributes stay.

## Modules and live theme source

`app/Commons/` exports app-owned Color and Style singletons;
`app/Ui/` exports app-owned controls; `app/views/` holds board, header,
detail, setup and access views. All app imports use relative directories so the
shell's own `qs.Commons` and `qs.Ui` cannot replace them inside the plugin.
Commons and Ui export only this consumed surface:

| Module | Required surface |
| --- | --- |
| Color | `foreground`, `background`, `accent`, `muted`, `urgent`, `popups.background/text/border` |
| Style | `font.family/body/bodySmall/title`, `spacing.controlPaddingX/Y`, `spacing.controlHeight/popupRowHeight/searchablePopupMinHeight`, `cornerRadius`, `space(px)`, existing shared state fill/color/border helpers and widths |
| TextField | `text`, `placeholderText`, `activeFocus`, `hasCursor`, `foreground`, `accent` |
| Button | `text`, `clicked()`, `focusable`, `hasCursor`, `bordered`, `foreground`, `background`, `accent` |
| SearchableDropdown | `value`, `options`, `changed(value)`, `popupOpen`, live palette/font/row properties and filtering/keyboard behavior |
| SupportingText | Supporting copy with live popup text, font and wrapping bindings |
| KeyCatcher | `blocked`, `moveRequested(dx,dy)`, `activateRequested()`, `closeRequested()`, `quitRequested()`, `textKey(text)`; Ctrl+Q quits while preserving the open-window list, even when board shortcuts are blocked. Arrows or `h/j/k/l` move left/down/up/right; Enter/Return/Space activate the board card. `/` focuses search, `r` refreshes, `o` opens the selected item on GitHub, `p` opens its associated folder. Editors, access and focused detail block board shortcuts, including letters. |
| Header | Escape in search returns focus to the board, retaining the filter. Picker Escape closes its popup; repository choice is a request; successful selection changes only its target window. Collapsing preserves repository/filter and leaves the live theme-unavailable message visible. |
| Board/detail layout | Drawer width is 38% of window width clamped to 320–400 logical pixels. Replace the board when the width remaining after outer margins and drawer cannot fit all lanes: each populated lane reserves `Style.space(94)` for cards, two `space(4)` margins, the scrollbar’s live implicit width and `space(6)` clearance; each empty lane reserves `space(32)`; four gaps reserve `space(6)` each. At default density with five populated lanes, 1035 pixels replaces and 1036 permits the drawer. |
| Detail | Below 620 logical pixels, detail content uses one column; this is independent of drawer replacement. Focused detail uses Up/Down to scroll by `space(40)`, PageUp/PageDown by a viewport, Home/End to the bounds, and Escape to close. There is no detail-specific letter shortcut for Open on GitHub; use its button. |
| Setup/access/messages | Setup and config messages cap at 520 logical pixels, access at 760, empty-board messages at 420. These caps, the detail column breakpoint and drawer clamp intentionally remain logical pixels; margins, spacing, card minimum and controls follow density. |
| Card | Show at most three labels; remaining labels stay available in detail. Metadata stacks and text wraps. |

Keep one app-themed scrollbar for board, lane, detail and access regions; the
stock kit has no scrollbar. Its handles bind idle/hover/pressed to
muted/accent/foreground. Reserve track clearance in delegates and lane bottoms.
Every palette/font/spacing/state token is a live binding. Use labels as well as
status colors, visible focus, pointer hover and readable disabled text. No
captured palette, shell injection, copied full UI kit or production fake modules.

The theme source reads `$HOME/.local/state/omarchy/current/theme/colors.toml` and
`theme/shell.toml`, layered with `$HOME/.config/omarchy/shell.toml` overrides.
These are Omarchy's HOME-relative paths, not assumed XDG theme locations.
Parse TOML as data with Python's standard library; never execute theme content.
Watch the stable `current/` parent and `theme.name`, the replaceable `theme/`
directory and its files, plus the override directory/file (including creation
and removal). Omarchy deletes/replaces the entire theme directory before writing
`theme.name`, so watching only an open file inode is insufficient. Reattach lost
watches and debounce bursts; apply one validated palette/token snapshot.
A small app-owned watcher process may deliver snapshots; do not rely on shell
IPC or spawn a process on every render. Stop the watcher on app exit.

Precedence is documented fallback, active theme colors and shell tokens, then
user shell overrides. Each reload starts from defaults so absent optional keys
reset. Supported `[font]` keys are string `family` (fallback `"monospace"`) and
numeric `base-size`, `body`, `body-small`, and `title`; family and sizes update
live, with user overrides taking precedence. Accepted palette names in state
color/border tokens resolve in each Python snapshot before reaching Style.
At initial missing/malformed input use a readable complete neutral
fallback with explicit theme-unavailable state; during partial writes retain the
last coherent snapshot and retry. The fallback palette and role mapping belong
only in Commons, including popup/detail contrast, borders, hover/pressed/selected/
focus/disabled states. Test replacement, rename, rapid switches, override removal,
malformed data and recovery with temporary HOME trees and controls kept alive.
No live theme mutation, shell patch, installed hook or service is needed.

## Density and board behavior

Keep shared density tokens in Style. Stock defaults before scaling are body
font 12 px, horizontal/vertical button padding 10/6 px, and control/popup row
tokens 28 px. Those are reference inputs, not a claim that every button renders
28 px tall: font metrics and reserved borders contribute to implicit height.
Stock and app controls are measured with identical text/font/theme settings,
including height, text width and padding, and match within one logical pixel.
Apply font and spacing overrides with stock precedence and scaling; do not
shrink fonts or transform the window to conceal padding. Controls grow for larger
fonts; content-driven widths and reflow preserve long authentication actions.
Focus/hover reserve their border width and must not shift neighbors.

The views use these controls for Add/Remove/Refresh/Open folder/GitHub access,
setup, access, retry and detail actions, search and the project picker. The
picker row is at least the adjacent button's implicit height; header actions
share their row height with search. Authentication actions flow by their actual
content widths, and setup scrolls when the font or window requires it. Detail
contrast uses the app's live selected-fill token, with reserved scrollbar space.

Preserve the searchable selector for all explicitly chosen repositories and
five lanes Ready, Working, Review, Blocked, Merged. Their live color chains are
accent/blue/cyan; yellow/orange/bright_yellow;
magenta/bright_magenta/cyan/blue; red/bright_red/orange; and
green/bright_green/cyan respectively, skipping colors already taken by an
earlier lane. Exhausted chains use the lane's former role. Surfaces stay neutral.
Lanes stay columns and fit the board viewport without horizontal
scrolling. Populated lanes divide the remaining width equally; empty lanes use
32 logical pixels at the default font, with a rotated title and zero count.
When `truncated.mergedPrs` is true, a wrapping “Latest 30 · full list on GitHub” link sits beside the Merged count badge in the expanded lane header; minimized headers omit it, and only issue/open-PR limits remain in the window status line.
Their widths update live when cards arrive, disappear, or are filtered. Each
populated lane scrolls vertically with clearance beside its cards. At the
620×440 window minimum, five populated lanes measure about 90 logical pixels per
card with this Qt scrollbar style (including track padding and clearance); compact
padding leaves about 78 pixels for wrapped text. Opening a drawer requires at
least 94 pixels per card at default density, as specified in the table, without
reducing the font. Card metadata stacks and badges wrap. With two empty lanes,
cards have more room. Windows without the lane space specified in the table
replace the board with detail. A drawer has a stable window-derived width across
loading/error/content, a visible close action and native hovered scrolling.

The chevron remains wholly inside the top margin. Collapsing removes header
height and side gutter, preserves repository/search state, and search/add focus
expands it first. Selection uses `{repo,kind,number}`, not delegate position.
Filtering must not mutate source data. If selection disappears, clear detail
with an explanation. Refresh keeps the old board; failure marks it stale with
its timestamp and Retry. Initial failure is an error, never empty columns.

Preserve explicit folder association and visible invalid-path errors, canonical
GitHub links, first-owner access onboarding, selected-repository credentials with
no broad CLI fallback, terminal-only secret entry, honest unavailable Checks,
and separate effective credential/provenance states. CLI sign-in remains an
explicit action with the global-account warning. The data rules follow
`contract.md`.

Blocked cards show their `blockedReason` on its own line before labels. Issue
details list native dependencies with open or done state and state which open
issues must close; pull request details state the failed check, requested
changes, or merge conflict. Merged cards omit merge, checks, and review badges
except failed checks and requested changes that remain useful to see. Every
visible snapshot, card, created, and updated timestamp is rendered in the
system local zone as `YYYY-MM-DD HH:MM ZONE`; protocol timestamps remain UTC.

## Tests

`scripts/app-probe` runs a foreground supervisor and waits for every child. It
copies the root into a temporary fixture tree with isolated HOME/XDG directories,
adds a test-only IPC target, and runs real Quickshell offscreen. It asserts title,
initial/minimum size, backend location, repeated-launch window selection, concurrent
instance exclusion, actual QQuickWindow close, relaunch and explicit quit.
With fixture/one open, a second launch opens fixture/two and checks both boards'
distinct cards, titles and live refresh timers. A third launch restores the hidden
last-used window without adding a window. It also clicks the instantiated
new-window button and picker, verifies duplicate selection shows the existing
project, and proves closing one leaves the other live before last-window exit.
It prints JSON lines and exits nonzero on failure. `scripts/app-probe --desktop`
uses the same fixture app on Wayland and reads only its own `hyprctl clients -j`
records. Picker clicks are synthesized inside the fixture window; no desktop
input injection, real account or backend read occurs.
Desktop tiling geometry is recorded rather than asserted to equal initial size.
`scripts/app-probe --layout` runs real views offscreen in isolated fixture HOME
and theme trees at 1120×720 and 620×440 plus 820, 1035 and 1036 pixel drawer
boundaries, scales 1 and 3, and base-size 12 and 18.
Neither variant detaches work. The removal of the last-window `Qt.quit()`
makes the close check fail; replacing the launcher's first IPC command's
`call -- window openNextProject` with `show` (introspection only) fails the
second-launch two-board assertion. Removing visibility
restoration fails the third-launch check.

Plain `qmltestrunner` cannot import compiled-in Quickshell modules. Use real `qs`
offscreen for Quickshell behavior; pure Qt controls may use Qt Quick Test.
A temporary QML root may assemble fixtures or symlink app-owned modules, but
must keep all imports inside that root. Fake theme singletons only test binding
mechanics, not real file-watching or full-board theme integration.

Current tests exercise behavior rather than matching QML source strings.
Bridge fixtures cover exact framing, serialized request decisions, config and
credential cache transitions, Retry, and detail replacement. Qt Quick tests
instantiate controls, picker filtering, keyboard routing, plain-text card fields,
and live scrollbar bindings. The offscreen app probe covers config Retry,
cross-repository and detail generation guards, real request deadlines, launch
coordination, close cleanup, and reopen. Layout harnesses instantiate the complete
views for wide/narrow loading, error, content, setup, access, theme, density, and
board-resize behavior.

The gates cover app assets and plugin metadata. `scripts/plugin-probe` creates the
third-party service parentless with `Qt.createComponent(...).createObject(null)`
only after its ShellRoot has completed, then loads the bar entry point in real
offscreen Quickshell with symlinked installed shell modules, a stub bar carrying
the production-shaped scoped `bar.shell` proxy and fixture backend; it checks all-project counts, unavailable
badges, settings, popup keyboard selection, live boards, setup, close survival and remembered-list isolation.
Offscreen Quickshell cannot load a layer-shell PanelWindow: this probe substitutes
only a floating popup surface and exercises the production content. Compositor
anchoring and focus acquisition remain unverified by the offscreen probe.
Config and keyring data remain outside installation ownership; switching between
hosts uses only stock Omarchy commands after validating the replacement.

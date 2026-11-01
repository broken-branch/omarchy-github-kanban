# Kanban for GitHub

Kanban for GitHub is a native Omarchy board for issues and pull requests in repositories you choose. It groups work into Ready, Working, Review, Blocked, and Merged lanes, shows pull-request check status when access permits, and opens as either an Omarchy bar plugin or a standalone desktop window. Both hosts follow the Omarchy theme and font you already have set. GitHub access is read-only: Kanban reads repository, issue, pull-request, and check data through `gh` and never creates, edits, or closes anything on GitHub.

To check a checkout with Python 3 and Node.js, run [`sh scripts/check-portable`](scripts/check-portable). It uses fixtures without GitHub credentials or an Omarchy desktop.

`gh` → Python normalization → shared board model → plugin / standalone views.

![Kanban for GitHub showing a synthetic project board under four Omarchy themes](assets/kanban-example.png)

## Requirements

- An Omarchy desktop with Quickshell.
- Python 3.
- GitHub CLI (`gh`) for GitHub reads and sign-in.
- Optional `secret-tool` (libsecret) and an unlocked system keyring for the recommended **Selected repositories** access choice.

## Install as an Omarchy plugin

Add and enable the plugin from its public repository:

```sh
omarchy plugin add https://github.com/broken-branch/omarchy-github-kanban.git --enable
```

A Kanban glyph appears in the Omarchy bar. Select it to see saved projects and their lane counts, then select a project to open its board. Refresh interval and badge-lane options are in the bar's widget settings.

To open the plugin popup from a Hyprland key binding, add this line to `~/.config/hypr/bindings.conf`:

```text
bindd = SUPER, K, Kanban for GitHub, exec, omarchy-shell io.github.broken-branch.kanban open
```

Change `SUPER, K` if that shortcut is already in use. Update installed plugins with:

```sh
omarchy plugin update
```

Then run `omarchy restart shell`: the shell keeps the widget it already loaded until it restarts.

Remove Kanban with:

```sh
omarchy plugin remove io.github.broken-branch.kanban
```

## Install as a desktop app

From a checkout, install the standalone launcher, application files, desktop entry, and icon:

```sh
sudo make install
```

Open **Kanban for GitHub** from the app menu. Repeating the command from a newer checkout updates the installed files. `PREFIX` selects another prefix, and `DESTDIR` supports staged packaging.

Remove only the installed application files with:

```sh
sudo make uninstall
```

The plugin and desktop app use the same `~/.config/omarchy-kanban/config.json`, backend, views, and optional keyring credentials. Plugin windows inherit the Omarchy shell's window class and close when that shell restarts. Standalone windows use class `io.github.broken-branch.kanban`, survive a shell restart, and restore the boards that were open when you press Ctrl+Q. Installing or removing either host does not delete saved projects or credentials. See the [migration guide](docs/migration.md) when switching hosts.

## GitHub access

The first board launch lets you add a project and choose how Kanban may read its GitHub owner:

- **Selected repositories (recommended):** use the app's GitHub access guide to create a fine-grained token for that owner, choose the repositories on GitHub, then paste the token into the terminal helper. One token can cover several selected repositories under the same owner, and its selection can be edited later. The guide requests read access for Issues, Pull requests, and Commit statuses; Metadata read is implicit. `secret-tool` stores the token in the system keyring. Kanban never puts it in its project config.
- **Current GitHub CLI credentials:** explicitly use the effective `gh` login or `GH_TOKEN` / `GITHUB_TOKEN` environment credential, with its existing permissions. The optional **Connect** action opens `gh auth login` in a terminal and may change the machine's active `gh` account. Board reads do not switch accounts.

Selected-repository access never falls back to broader CLI credentials. PR check data may be unavailable with the permissions and repositories actually granted to a token; Kanban marks denied checks as unavailable, never passing. Organization approval may also be needed. The [access contract](docs/contract.md) explains the details.

Kanban writes only its local project choices and, when you explicitly choose selected-repository access, the token you enter into the system keyring. It does not scan for repositories or write to GitHub.

## Theme and font

Both hosts follow the active Omarchy theme and live `shell.toml` overrides. Text follows `omarchy font set` through Omarchy's monospace alias. A font-family change applies to boards opened afterwards, as it does for the shell. Color, size, and spacing changes apply live.

## Development

Run the portable and native gates separately from the checkout root:

| Verification | Command | Scope and requirements |
| --- | --- | --- |
| Portable checks | [`sh scripts/check-portable`](scripts/check-portable) | Python 3 and Node.js; backend, access, launcher, theme, board-model and bridge fixtures, Python/shell syntax, and manifest validation. No GitHub credentials or desktop. |
| Native Qt / Quickshell probes | [`sh scripts/check`](scripts/check) | Omarchy, Quickshell and Qt QML tools; QML lint/format, Qt Quick tests, offscreen theme, layout, board, app and plugin probes, plugin validation, and staged install smoke checks. Uses fixtures; does not install or enable the app on the live desktop. |
| Authenticated GitHub smoke tests | No command defined in this repository. | The test suites use fake `gh` and keyring commands or fixture backends. Live credentials, repository permissions and GitHub responses are outside these gates. |

The [configured workflow](.github/workflows/check.yml) runs the portable gate on pushes and pull requests, using `ubuntu-latest` for the public repository. It does not run the native gate or authenticated GitHub smoke tests.

The [data contract](docs/contract.md) and [native design](docs/design.md) cover implementation details. The [GitHub access failure walkthrough](docs/failure-walkthrough.md) maps each access failure to its code, board state and test. See [CONTRIBUTING.md](CONTRIBUTING.md) before sending a change and [SECURITY.md](SECURITY.md) for private vulnerability reporting.

## License

MIT. See [LICENSE](LICENSE).

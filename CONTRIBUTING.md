# Contributing

Open an issue for a proposed behavior change, then send a focused pull request. Keep project selection explicit and GitHub reads read-only.

Run `sh scripts/check-portable` before a pull request. If you work on QML and have a compatible Omarchy desktop, also run `sh scripts/check` and describe any native visual check you performed. If the native host is unavailable, say so. Tests should use fixtures and fake `gh`/keyring commands, never real credentials or network requests.

Pull-request CI in the public repository runs the portable gate on `ubuntu-latest`.
Do not put personal paths, credentials, private repository data, or desktop
screenshots of real boards in a contribution. For a security issue, follow
[SECURITY.md](SECURITY.md) instead of opening a public issue.

The plugin and standalone application share the views; see `docs/design.md`. A change to a shared view must be
proven by both `scripts/plugin-probe` and `scripts/app-probe` through the native
gate. Tests use fixture GitHub output and fake keyring commands, never network
requests or credentials. `docs/migration.md` covers switching hosts without
changing saved data.

Run `scripts/preview` to regenerate the synthetic example image under four installed Omarchy themes.

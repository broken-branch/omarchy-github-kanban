# Switch between the plugin and desktop app

## Switch to the plugin

If the desktop app is running, close it. Remove its installed files from the checkout used to install it:

```sh
sudo make uninstall
```

Then add and enable the plugin form of this repository:

```sh
omarchy plugin add https://github.com/broken-branch/omarchy-github-kanban.git --enable
```

The Kanban glyph appears in the bar. Open a saved project and confirm its intended GitHub access before deleting the checkout.

## Switch to the desktop app

Install from a checkout, then open **Kanban for GitHub** from the app menu and confirm that saved projects and intended GitHub access work:

```sh
sudo make install
```

After validating the desktop app, remove the plugin with:

```sh
omarchy plugin remove io.github.broken-branch.kanban
```

`make install`, `make uninstall`, plugin addition, and plugin removal leave the saved config and keyring credentials in place. Neither path changes unrelated plugins or unrelated entries in `shell.json`.

# Decisions

## Naming

The user-facing name is **Kanban for GitHub**. The desktop entry `Name`, the
manifest `name` and the README title use it; windows are titled
`Kanban — OWNER/REPO`. The desktop entry uses `GenericName=Issues and pull
requests board` and `Keywords=github;issues;pull requests;kanban;board` so the
apps menu finds it by what it does. The descriptive “for GitHub” form avoids
suggesting that this is an official GitHub product.

By the 2026-09-21 public-release ruling, the application ID, desktop filename
and plugin ID are `io.github.broken-branch.kanban`, the public repository is
`broken-branch/omarchy-github-kanban`, the metadata owner is `broken-branch`,
and the command `omarchy-kanban`, config directory `~/.config/omarchy-kanban/`
and token helper `omarchy-kanban-store-token` remain unchanged.

## Board layout

Lanes are always columns. The five columns share the board width equally and
grow or shrink with the window; the board does not scroll horizontally. A lane
with no cards collapses to a slim labelled strip whose title and zero count
remain readable, giving the populated lanes more room. It expands when a card
arrives. Cards stay one per row and wrap their text. Resizing preserves the
selected card, search, keyboard cursor movement and detail behavior.

Every lane has its own live theme color. Ready, Working, Review, Blocked and
Merged use, in that order, the first available color in these chains:
accent/blue/cyan; yellow/orange/bright_yellow;
magenta/bright_magenta/cyan/blue; red/bright_red/orange; and
green/bright_green/cyan. A color already used by an earlier lane is skipped, so
the five colors remain pairwise distinct in every installed theme.

## Font

Every text element binds its family to `monospace`, as the stock shell does, so
`omarchy font set` reaches the app through its fontconfig alias. Size and spacing
follow `shell.toml` live. A family change applies to boards opened afterwards,
as it does for the shell.

## Marketplace

The [Omarchy plugin marketplace](https://plugins.omarchy.org/publish.html) lists
shell plugins with a root `manifest.json`. Supported kinds are `bar`,
`bar-widget`, `menu`, `overlay`, `panel` and `service`; their QML entry points
load inside the shell process. A desktop app alone cannot be listed as a plugin.

Marketplace IDs are permanent and globally unique. A root README with install
and removal instructions and a root license are required. The automated security
baseline marks files named `install*` or `setup*` and any `sudo` mention as
installer or privilege capabilities for maintainer review.

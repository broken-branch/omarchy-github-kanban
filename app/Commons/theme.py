"""HOME-relative Omarchy TOML snapshots; one inotify reader owned by the app."""
import ctypes
import json
import math
import os
from pathlib import Path
import re
import select
import time
import tomllib

# Used by Color before the first watcher reply.
FALLBACK = dict(foreground="#cacccc", background="#101315", accent="#cacccc",
                muted="#707880", urgent="#a55555", blue="#798186",
                cyan="#707070", yellow="#d9dbdc", orange="#c9c2b4",
                magenta="#aeaeae", red="#a55555", green="#9fa5a9",
                bright_accent="#e0e2e3", bright_blue="#5d6367", bright_cyan="#8a9297",
                bright_yellow="#e8e1d3", bright_orange="#d6aa83",
                bright_magenta="#9a9a9a", bright_red="#de6145",
                bright_green="#7f8b91")
NAMED_COLORS = ("accent", "blue", "cyan", "yellow", "orange", "magenta",
                "red", "green", "bright_accent", "bright_blue", "bright_cyan",
                "bright_yellow", "bright_orange", "bright_magenta",
                "bright_red", "bright_green")
LANE_CHAINS = {
    "ready": ("accent", "blue", "cyan"),
    "working": ("yellow", "orange", "bright_yellow"),
    "review": ("magenta", "bright_magenta", "cyan", "blue"),
    "blocked": ("red", "bright_red", "orange"),
    "merged": ("green", "bright_green", "cyan"),
}
LANE_FALLBACKS = {
    "ready": "accent", "working": "foreground", "review": "muted",
    "blocked": "urgent", "merged": "popups.border",
}


def color(value):
    if not isinstance(value, str) or not re.fullmatch(r"#[\da-fA-F]{6}", value):
        raise ValueError("Invalid palette")
    return value


def palette_from(colors):
    palette = {key: FALLBACK[key] for key in
               ("foreground", "background", "accent", "muted", "urgent")}
    for role, aliases in dict(foreground=("foreground", "color7"),
                              background=("background", "color0"),
                              accent=("accent", "color4"), muted=("muted", "color8"),
                              urgent=("urgent", "red", "color1")).items():
        for key in aliases:
            if key in colors:
                palette[role] = color(colors[key])
                break
    for key in NAMED_COLORS:
        if key in colors:
            palette[key] = color(colors[key])
    return palette


def resolve_lanes(palette, available, popup_border):
    lanes = {}
    sources = {}
    taken = set()
    for lane, chain in LANE_CHAINS.items():
        for key in chain:
            value = palette.get(key)
            if key in available and value.lower() not in taken:
                lanes[lane] = value
                sources[lane] = key
                break
        else:
            role = LANE_FALLBACKS[lane]
            value = popup_border if role == "popups.border" else palette[role]
            lanes[lane] = value
            sources[lane] = "fallback:" + role
        taken.add(lanes[lane].lower())
    return lanes, sources


def fallback_snapshot():
    lanes, sources = resolve_lanes(FALLBACK, set(NAMED_COLORS), FALLBACK["accent"])
    return dict(palette=FALLBACK.copy(), lane=lanes, laneSources=sources,
                shell={}, available=False)


def snapshot(home):
    base = Path(home) / ".local/state/omarchy/current"
    files = [base / "theme/colors.toml", base / "theme/shell.toml",
             Path(home) / ".config/omarchy/shell.toml"]
    before = signature(home)
    values = []
    for index, path in enumerate(files):
        try:
            values.append(tomllib.loads(path.read_text()))
        except FileNotFoundError:
            if index == 0:
                raise ValueError("Theme unavailable") from None
            values.append({})
    colors, themed, overrides = values
    if not any(key in colors for key in ("foreground", "color7")) or not any(key in colors for key in ("background", "color0")):
        raise ValueError("Incomplete palette")
    palette = palette_from(colors)
    shell = {}
    for document in (themed, overrides):
        for section in ("popups", "font", "spacing", "style", "controls", "hyprland"):
            table = document.get(section, {})
            if not isinstance(table, dict):
                raise ValueError("Invalid token table")
            for key, value in table.items():
                if not isinstance(value, (str, int, float, bool)) or isinstance(value, float) and not math.isfinite(value):
                    raise ValueError("Invalid token")
                if section == "font" and key == "family":
                    if not isinstance(value, str) or not value.strip():
                        raise ValueError("Invalid font family")
                elif section in ("font", "spacing") and key != "scale-with-font":
                    if not isinstance(value, (int, float)) or isinstance(value, bool) or value < 0:
                        raise ValueError("Invalid size")
                if key == "scale-with-font" and not isinstance(value, bool):
                    raise ValueError("Invalid scale flag")
                if key.endswith("-alpha") and (type(value) not in (int, float) or not 0 <= value <= 1):
                    raise ValueError("Invalid opacity")
                shell[section + "." + key] = value
    # The app exposes flat colors, so use the first stop of stock gradients.
    def flat(value, depth=0):
        if depth > 4 or not isinstance(value, str):
            raise ValueError("Invalid color reference")
        if value in shell:
            return flat(shell[value], depth + 1)
        if value in palette:
            return palette[value]
        match = re.match(r"^(#[\da-fA-F]{6})(?:\s|$)", value)
        if match:
            return match[1]
        match = re.match(r"^rgba?\(([\da-fA-F]{6})([\da-fA-F]{2})?\)", value)
        if match:
            return "#" + (match[2] or "") + match[1]
        if value == "transparent":
            return value
        raise ValueError("Invalid surface color")
    for key, value in list(shell.items()):
        if key in ("popups.background", "popups.text", "popups.border"):
            shell[key] = flat(value)
        elif key.startswith(("controls.", "style.")) and key.endswith(("-color", "-border")):
            if value not in ("text", "hover", "hover-cursor", "inherit", "transparent"):
                shell[key] = flat(value)
    lanes, lane_sources = resolve_lanes(
        palette, colors.keys(), shell.get("popups.border", palette["accent"]))
    if signature(home) != before:
        raise ValueError("Theme changed during read")
    return dict(palette=palette, lane=lanes, laneSources=lane_sources,
                shell=shell, available=True)


def paths(home):
    home = Path(home)
    current = home / ".local/state/omarchy/current"
    override = home / ".config/omarchy"
    return [current, current / "theme", current / "theme.name",
            current / "theme/colors.toml", current / "theme/shell.toml",
            override, override / "shell.toml"]


def signature(home):
    result = []
    for path in paths(home):
        try:
            stat = path.stat()
            result.append((stat.st_ino, stat.st_mtime_ns, stat.st_size))
        except OSError:
            result.append(None)
    return result


def watch(home):
    libc = ctypes.CDLL(None, use_errno=True)
    fd = libc.inotify_init1(os.O_NONBLOCK | os.O_CLOEXEC)
    if fd < 0:
        raise OSError(ctypes.get_errno(), "inotify")
    watches = {}
    previous = None
    last = fallback_snapshot()
    last_signature = None
    deadline = time.monotonic()
    try:
        while True:
            # Watch ancestors too: both the override directory and current/ may
            # be absent on startup. Reconcile inode identities after every burst.
            wanted = set()
            for path in paths(home):
                wanted.add(path)
                wanted.update(p for p in path.parents if p != Path(home).parent and p.is_relative_to(home))
            for path, (wd, inode) in list(watches.items()):
                try:
                    same = path.stat().st_ino == inode
                except OSError:
                    same = False
                if not same:
                    libc.inotify_rm_watch(fd, wd)
                    del watches[path]
            for path in wanted - watches.keys():
                try:
                    inode = path.stat().st_ino
                except OSError:
                    continue
                wd = libc.inotify_add_watch(fd, os.fsencode(path), 0x00000FCE)
                if wd >= 0:
                    watches[path] = (wd, inode)
            current = signature(home)
            if current != last_signature:
                last_signature = current
                deadline = time.monotonic() + 0.12
            if time.monotonic() >= deadline:
                try:
                    last = snapshot(home)
                except (OSError, ValueError):
                    last = dict(last, available=False)
                encoded = json.dumps(last, sort_keys=True)
                if encoded != previous:
                    print(encoded, flush=True)
                    previous = encoded
                deadline = time.monotonic() + 0.5
            if select.select([fd], [], [], 0.05)[0]:
                os.read(fd, 65536)
    finally:
        os.close(fd)


if __name__ == "__main__":
    watch(Path.home())

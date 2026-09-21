"""Foreground supervisor: mutate only fixtures and query persistent real controls."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[2]


def run(root):
    env = dict(os.environ, QT_QPA_PLATFORM="offscreen", QS_DISABLE_CRASH_HANDLER="1", QS_DISABLE_FILE_WATCHER="1")
    for key in ("HOME", "XDG_CONFIG_HOME", "XDG_CACHE_HOME", "XDG_RUNTIME_DIR"):
        directory = root / key.lower()
        directory.mkdir(mode=0o700)
        env[key] = str(directory)
    home = Path(env["HOME"])
    current = home / ".local/state/omarchy/current"
    current.mkdir(parents=True)
    folder = current / "theme"
    override = home / ".config/omarchy/shell.toml"
    app = root / "app with spaces"
    app.mkdir()
    for module in ("Commons", "Ui", "views"):
        shutil.copytree(ROOT / "app" / module, app / module)
    shutil.copyfile(ROOT / "tests/harness/theme.qml", app / "shell.qml")
    log = root / "runtime.log"
    def ipc(*args):
        return subprocess.run(["qs", "ipc", "-p", str(app), "call", "--", "theme", *args], env=env, capture_output=True, text=True, timeout=3)
    def expect(event, **expected):
        deadline = time.monotonic() + 8
        state = None
        while time.monotonic() < deadline:
            if process.poll() is not None:
                raise AssertionError(log.read_text())
            reply = ipc("state")
            if reply.returncode == 0:
                state = json.loads(reply.stdout)
                if all(state[key] == value for key, value in expected.items()):
                    print(json.dumps(dict(event=event, **state)), flush=True)
                    return
            time.sleep(.05)
        raise AssertionError((event, expected, state, log.read_text()))
    def replace(fg, accent, lanes, shell=""):
        staged = current / "next-theme"
        staged.mkdir()
        named = "\n".join(f'{key}="{value}"' for key, value in lanes.items())
        (staged / "colors.toml").write_text(f'foreground="{fg}"\nbackground="#101315"\naccent="{accent}"\n{named}\n')
        (staged / "shell.toml").write_text(shell)
        if folder.exists():
            shutil.rmtree(folder)
        staged.rename(folder)
        (current / "theme.name").write_text(fg)
    with log.open("w") as output:
        process = subprocess.Popen(["qs", "-p", str(app), "-n"], env=env, stdout=output, stderr=output)
        try:
            expect("initial-missing", available=False, foreground="#cacccc", font=12, family="monospace")
            first_lanes = {"yellow": "#223344", "magenta": "#334455", "red": "#445566", "green": "#556677"}
            replace("#eeeeee", "#112233", first_lanes, '[popups]\nbackground="#222222"\n[font]\nbase-size=14\n')
            expect("theme-created", available=True, foreground="#eeeeee", background="#222222", font=14,
                   laneColors=["#112233", "#223344", "#334455", "#445566", "#556677"], laneDistinct=True)
            second_lanes = {"yellow": "#123123", "magenta": "#234234", "red": "#345345", "green": "#456456"}
            replace("#222222", "#abcdef", second_lanes)
            expect("directory-replaced-and-pointer-rewritten", available=True, foreground="#222222", background="#101315", font=12,
                   laneColors=["#abcdef", "#123123", "#234234", "#345345", "#456456"], laneDistinct=True)
            override.parent.mkdir(parents=True)
            override.write_text('[font]\nbase-size=18\nfamily="serif"\n[controls]\nfocus-color="red"\n[spacing]\ncontrol-padding-x=13\n[popups]\nbackground="#fafafa"\n')
            expect("override-created", available=True, font=18, family="serif", focusColor="#345345", padding=13, background="#fafafa")
            replace("#222222", "#abcdef", first_lanes)
            expect("named-focus-color-reloads", focusColor="#445566", family="serif")
            override.unlink()
            expect("override-removed", font=12, family="monospace", padding=10, background="#101315")
            (folder / "colors.toml").write_text('foreground = [')
            expect("malformed-retains-snapshot", available=False, foreground="#222222", font=12, family="monospace")
            replace("#ffffff", "#654321", first_lanes)
            expect("valid-write-recovers", available=True, foreground="#ffffff", accent="#654321")
            replace("#aaaaaa", "#333333", first_lanes)
            replace("#bbbbbb", "#444444", second_lanes)
            expect("rapid-replacement-final-snapshot", available=True, foreground="#bbbbbb", accent="#444444")
            shutil.rmtree(folder)
            expect("missing-retains-snapshot", available=False, foreground="#bbbbbb")
            replace("#dddddd", "#555555", first_lanes)
            expect("missing-recovers", available=True, foreground="#dddddd", accent="#555555")
            artifacts = ROOT / "artifacts/runtime"
            artifacts.mkdir(parents=True, exist_ok=True)
            capture = artifacts / "controls.png"
            capture.unlink(missing_ok=True)
            ipc("capture", str(capture)).check_returncode()
            deadline = time.monotonic() + 3
            while not capture.exists() and time.monotonic() < deadline:
                time.sleep(.05)
            assert capture.exists(), "grabToImage capture missing"
            # The only long-lived child must be the theme watcher, and app exit
            # must reap it rather than leave a polling process behind.
            children = Path(f"/proc/{process.pid}/task/{process.pid}/children").read_text().split()
            watchers = [pid for pid in children if b"theme.py" in Path(f"/proc/{pid}/cmdline").read_bytes()]
            assert len(watchers) == 1, children
            ipc("quit").check_returncode()
            assert process.wait(timeout=5) == 0
            deadline = time.monotonic() + 3
            while any(Path(f"/proc/{pid}").exists() for pid in watchers) and time.monotonic() < deadline:
                time.sleep(.05)
            assert all(not Path(f"/proc/{pid}").exists() for pid in watchers), "watcher survived app exit"
            print(json.dumps({"event": "app-exit-stops-watcher", "passed": True}))
        finally:
            if process.poll() is None:
                process.terminate()
                process.wait(timeout=5)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: theme_probe.py DIRECTORY")
    run(Path(sys.argv[1]))

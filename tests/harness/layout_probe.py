"""Real standalone views, isolated fixture themes, no desktop input or backend."""
from contextlib import contextmanager
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import time

ROOT = Path(__file__).resolve().parents[2]
ESCAPE = 0x01000000
PALETTES = (("dark", "#eeeeee", "#141820", "#8bbfff"),
            ("light", "#202830", "#f4f5f7", "#245ca0"))


@contextmanager
def fixture(scale):
    with tempfile.TemporaryDirectory(prefix="kanban-layout-") as temporary:
        tree = Path(temporary)
        env = {key: value for key, value in os.environ.items()
               if not key.startswith(("GH_", "GITHUB_", "QT_", "QS_", "XDG_"))
               and key not in ("HOME", "DBUS_SESSION_BUS_ADDRESS")}
        for key in ("HOME", "XDG_CONFIG_HOME", "XDG_CACHE_HOME", "XDG_RUNTIME_DIR"):
            path = tree / key.lower()
            path.mkdir(mode=0o700)
            env[key] = str(path)
        env.update(QT_QPA_PLATFORM="offscreen", QT_SCALE_FACTOR=str(scale),
                   QS_DISABLE_CRASH_HANDLER="1", QS_DISABLE_FILE_WATCHER="1")
        app = tree / "app"
        shutil.copytree(ROOT / "app", app)
        shutil.copy2(ROOT / "tests/harness/LayoutProbe.qml", app)
        setup = app / "views/SetupView.qml"
        setup.write_text(setup.read_text().replace(
            "id: root", "id: root\n    property alias probeScroll: setupScroll", 1))
        source = (app / "ProjectWindow.qml").read_text().replace(
            "FocusScope {", "FocusScope {\n            id: captureRoot\n"
            "            Rectangle { anchors.fill: parent; color: Color.background }").replace(
            "id: disclosure\n", "id: disclosure\n"
            "                    property alias probeTooltipText: disclosureTooltip.text\n", 1).replace(
            'Component.onCompleted: controller.open()', '''LayoutProbe {
        id: layoutProbe
        window: window
        captureRoot: captureRoot
        controller: controller
        header: header
        board: board
        detail: detail
        disclosure: disclosure
        setup: setup
        themeStatus: themeStatus
    }
    Component.onCompleted: layoutProbe.prepare()''')
        (app / "ProjectWindow.qml").write_text(source)
        theme = Path(env["HOME"]) / ".local/state/omarchy/current/theme"
        theme.mkdir(parents=True)
        override = Path(env["HOME"]) / ".config/omarchy/shell.toml"
        override.parent.mkdir(parents=True)

        def ipc(method, *args):
            return subprocess.run(
                ["qs", "ipc", "-p", str(app), "call", "--", "layout", method, *map(str, args)],
                env=env, text=True, capture_output=True, timeout=5)

        def state():
            reply = ipc("state")
            reply.check_returncode()
            return json.loads(reply.stdout)

        with tempfile.TemporaryFile(mode="w+") as log:
            process = subprocess.Popen(["qs", "-p", str(app), "-n"], env=env,
                                       stdout=log, stderr=log)
            try:
                yield dict(ipc=ipc, state=state, theme=theme, override=override)
                ipc("quit").check_returncode()
                assert process.wait(timeout=5) == 0
                log.seek(0)
                output = log.read()
                assert "TypeError" not in output and "ReferenceError" not in output, output
            except Exception:
                log.seek(0)
                print(log.read().replace(str(tree), "<fixture>"))
                raise
            finally:
                if process.poll() is None:
                    process.terminate()
                    process.wait(timeout=5)


def load_theme(probe, foreground, background, accent, font):
    probe["theme"].joinpath("colors.toml").write_text(
        f'foreground="{foreground}"\nbackground="{background}"\naccent="{accent}"\n')
    probe["override"].write_text(f'[font]\nbase-size={font}\n')
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        reply = probe["ipc"]("state")
        if reply.returncode == 0:
            value = json.loads(reply.stdout)
            if value["font"] == font and value["foreground"] == foreground and value["available"]:
                return
        time.sleep(.05)
    raise AssertionError("fixture theme did not load")


def capture(probe, artifacts, name):
    path = artifacts / f"{name}.png"
    path.unlink(missing_ok=True)
    probe["ipc"]("capture", path).check_returncode()
    deadline = time.monotonic() + 5
    while not path.exists() and time.monotonic() < deadline:
        time.sleep(.05)
    assert path.exists(), name


def record(records, palette, scale, font, width, height, scenario, value):
    entry = dict(event="layout", theme=palette, scale=scale, font=font, width=width,
                 height=height, scenario=scenario,
                 **{key: item for key, item in value.items() if key != "font"})
    records.append(entry)
    print(json.dumps(entry), flush=True)


def run_layout():
    artifacts = ROOT / "artifacts/runtime"
    artifacts.mkdir(parents=True, exist_ok=True)
    records = []
    capture_count = 0
    captures = {
        ("dark", 1, 12, 1120, "expanded"),
        ("light", 1, 12, 1120, "expanded"),
        ("dark", 1, 12, 620, "expanded"),
        ("dark", 1, 18, 1120, "access"),
        ("dark", 3, 12, 1120, "detail"),
    }
    for scale in (1, 3):
        with fixture(scale) as probe:
            ipc, state = probe["ipc"], probe["state"]
            for palette, foreground, background, accent in PALETTES:
                for font in (12, 18):
                    load_theme(probe, foreground, background, accent, font)
                    if scale == 1 and palette == "dark" and font == 12:
                        ipc("invalidConfigReply").check_returncode()
                        invalid = state()
                        assert invalid["configStatus"] == "error" and "backend_error" in invalid["configError"]
                        ipc("restoreConfig").check_returncode()
                        ipc("configure", 1120, 720, "collapsed").check_returncode()
                        probe["theme"].joinpath("colors.toml").write_text('foreground = [')
                        deadline = time.monotonic() + 5
                        while state()["available"] and time.monotonic() < deadline:
                            time.sleep(.05)
                        missing = state()
                        assert missing["themeStatusVisible"] and not missing["headerVisible"]
                        assert missing["themeStatus"] == "Your theme is unavailable. Colors will update when it returns."
                        probe["theme"].joinpath("colors.toml").write_text(
                            f'foreground="{foreground}"\nbackground="{background}"\naccent="{accent}"\n')
                        deadline = time.monotonic() + 5
                        while not state()["available"] and time.monotonic() < deadline:
                            time.sleep(.05)
                        assert not state()["themeStatusVisible"]
                        ipc("filter").check_returncode()
                        ipc("focusSearch").check_returncode()
                        time.sleep(.05)
                        assert state()["editorActive"]
                        ipc("press", ESCAPE).check_returncode()
                        dismissed = state()
                        assert not dismissed["editorActive"] and dismissed["boardFocus"]
                        assert dismissed["search"] == "Synthetic"
                        ipc("configure", 1120, 720, "detail").check_returncode()
                        ipc("focusDetail").check_returncode()
                        before = state()
                        assert before["detailFocus"]
                        for key in (ord("R"), ord("P"), ord("/"), ord("O")):
                            ipc("press", key).check_returncode()
                            after = state()
                            assert after["detailFocus"] and not after["editorActive"]
                            assert after["nextRequestId"] == before["nextRequestId"]
                        print("keyboard and collapsed theme status regressions passed", flush=True)
                    for width, height in ((1120, 720), (620, 440), (820, 720),
                                          (1035, 720), (1036, 720)):
                        ipc("configure", width, height, "expanded").check_returncode()
                        ipc("filter").check_returncode()
                        for scenario in ("expanded", "collapsed", "detail", "loading",
                                         "error", "setup", "access"):
                            ipc("configure", width, height, scenario).check_returncode()
                            time.sleep(.12)
                            value = state()
                            assert value["repo"] == "fixture/board" and value["search"] == "Synthetic"
                            disclosure = value["disclosure"]
                            assert disclosure["y"] >= 0 and disclosure["y"] + disclosure["height"] <= value["margin"]
                            expected = ("Show controls · fixture/board · Filter: Synthetic"
                                        if scenario == "collapsed" else "Hide controls")
                            assert disclosure["tooltipText"] == expected, disclosure
                            if scenario == "collapsed":
                                assert not value["headerVisible"]
                                assert value["board"]["y"] == value["margin"]
                                assert value["board"]["x"] == value["margin"]
                                assert value["board"]["width"] == width - 2 * value["margin"]
                                ipc("toggle").check_returncode()
                                time.sleep(.05)
                                expanded = state()
                                assert expanded["headerVisible"] and expanded["search"] == "Synthetic"
                                assert expanded["repo"] == "fixture/board"
                                ipc("toggle").check_returncode()
                            if scenario in ("detail", "loading", "error"):
                                assert value["detailVisible"]
                                drawer_fits = (width - 2 * value["margin"] - value["drawerWidth"]
                                               >= value["minimumDrawerBoardWidth"])
                                assert value["boardVisible"] == drawer_fits
                                assert value["detail"]["width"] == (
                                    value["drawerWidth"] if drawer_fits else width - 2 * value["margin"])
                                if drawer_fits:
                                    assert value["laneGeometry"]["cardWidths"], "no rendered cards"
                                    assert min(value["laneGeometry"]["cardWidths"]) >= value["minimumCardWidth"] - .01
                                if font == 12 and width in (820, 1035, 1036):
                                    assert value["boardVisible"] == (width == 1036), "drawer boundary"
                            if scenario == "expanded":
                                ipc("hot", "true").check_returncode()
                                time.sleep(.05)
                                assert state()["controls"] == value["controls"], "hover/focus shifted control geometry"
                                ipc("hot", "false").check_returncode()
                                assert len({control["rect"]["height"] for control in value["controls"][:3]}) == 1
                            if scenario == "access":
                                assert any(control["text"] == "Retry connection" for control in value["controls"])
                            for control in value["controls"]:
                                rect = control["rect"]
                                assert rect["x"] >= 0 and rect["x"] + rect["width"] <= width + 1, control
                                assert rect["height"] >= control["implicitHeight"] - 1, control
                                if control["text"] not in ("Synthetic", "OWNER/REPO", "/absolute/path"):
                                    assert rect["width"] >= control["implicitWidth"] - 1, control
                                if control["text"] == "Close":
                                    assert 0 <= rect["y"] and rect["y"] + rect["height"] <= height, control
                            if scenario == "setup":
                                ipc("scrollSetup", "true").check_returncode()
                                scrolled = state()
                                viewport = scrolled["setupViewport"]
                                actions = [control for control in scrolled["controls"]
                                           if control["text"] in ("Add project", "Cancel")]
                                assert {control["text"] for control in actions} == {"Add project", "Cancel"}
                                for action in actions:
                                    rect = action["rect"]
                                    assert (viewport["x"] <= rect["x"]
                                            and rect["x"] + rect["width"] <= viewport["x"] + viewport["width"]
                                            and viewport["y"] <= rect["y"]
                                            and rect["y"] + rect["height"] <= viewport["y"] + viewport["height"]), ("setup action unreachable", action, viewport)
                                value["setupReachability"] = dict(
                                    viewport=viewport, contentHeight=scrolled["setupContentHeight"],
                                    contentY=scrolled["setupContentY"], actions=actions)
                                ipc("scrollSetup", "false").check_returncode()
                            name = f'{palette}-s{scale}-f{font}-{width}-{scenario}'
                            if (palette, scale, font, width, scenario) in captures:
                                capture(probe, artifacts, name)
                                capture_count += 1
                            record(records, palette, scale, font, width, height, scenario, value)
    assert capture_count == 5, capture_count
    (artifacts / "layout-metrics.json").write_text(json.dumps(records, indent=2) + "\n")


def run_board():
    artifacts = ROOT / "artifacts/runtime"
    artifacts.mkdir(parents=True, exist_ok=True)
    records = []
    capture_count = 0
    with fixture(1) as probe:
        ipc, state = probe["ipc"], probe["state"]
        for palette, foreground, background, accent in PALETTES:
            load_theme(probe, foreground, background, accent, 12)
            for width, height in ((1120, 720), (2000, 900)):
                ipc("configure", width, height, "expanded").check_returncode()
                if width != 1120:
                    assert state()["laneGeometry"]["selected"] == "fixture/board#issue:1", "resize lost selection"
                    assert state()["search"] == "Synthetic", "resize lost filter"
                ipc("filter").check_returncode()
                ipc("population", "empty").check_returncode()
                ipc("selectFirst").check_returncode()
                for scenario in ("expanded", "arrival", "empty", "full"):
                    if scenario in ("arrival", "empty", "full"):
                        ipc("population", scenario).check_returncode()
                    ipc("configure", width, height, scenario).check_returncode()
                    time.sleep(.12)
                    value = state()
                    assert value["repo"] == "fixture/board" and value["search"] == "Synthetic"
                    geometry = value["laneGeometry"]
                    lanes = geometry["lanes"]
                    populated = [lane["width"] for lane in lanes if not lane["minimized"]]
                    assert len(lanes) == 5 and max(populated) - min(populated) < .01, geometry
                    assert geometry["content"] <= geometry["viewport"] + .01, geometry
                    assert geometry["selected"] == "fixture/board#issue:1", geometry
                    if scenario in ("expanded", "empty", "arrival"):
                        assert sum(lane["minimized"] for lane in lanes) == (1 if scenario == "arrival" else 2)
                    if scenario == "arrival":
                        assert lanes[1]["width"] > empty_geometry["lanes"][1]["width"]
                        assert lanes[0]["width"] < empty_geometry["lanes"][0]["width"]
                    if scenario == "empty":
                        assert geometry["lanes"] == empty_geometry["lanes"], "empty lane did not restore its width"
                        ipc("move", 1, 0).check_returncode()
                        assert state()["laneGeometry"]["selected"] == "fixture/board#pr:3"
                        ipc("move", 0, 1).check_returncode()
                        assert state()["laneGeometry"]["selected"] == "fixture/board#pr:8"
                        ipc("selectFirst").check_returncode()
                    if scenario == "expanded":
                        empty_geometry = geometry
                    name = f'{palette}-s1-f12-{width}-{scenario}'
                    if width == 1120 and scenario == "full":
                        capture(probe, artifacts, name)
                        capture_count += 1
                    record(records, palette, 1, 12, width, height, scenario, value)
    assert capture_count == 2, capture_count
    (artifacts / "board-metrics.json").write_text(json.dumps(records, indent=2) + "\n")

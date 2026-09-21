"""Merged header fixture proof, driven through the standalone app's test IPC."""
import json
import time

QML = r'''
        function mergedFixture(flag: bool): void {
            var snapshot = JSON.parse(JSON.stringify(root.appController.currentSnapshot));
            snapshot.items = [];
            for (var lane of ["ready", "working", "review", "blocked", "merged"]) {
                for (var n = 1; n <= (lane === "merged" ? 30 : 1); n++) {
                    snapshot.items.push({id: lane + n, repo: "fixture/one", kind: "pr", number: n,
                        title: "Synthetic pull request", lane: lane, labels: [], assignees: [],
                        checkState: "none", reviewState: "none", mergeState: "unknown"});
                }
            }
            snapshot.truncated = {issues: false, openPrs: false, mergedPrs: flag};
            root.appController.currentSnapshot = snapshot;
        }
        function mergedInfo(): string {
            var heading = input.findChild(root.appController.board, "laneHeading-merged");
            var link = input.findChild(heading, "mergedListLink");
            var label = input.findChild(link, "mergedListText");
            return JSON.stringify({visible: link.visible, text: label.text,
                status: root.appController.header.statusText, height: heading.height,
                rect: [link.mapToItem(heading, 0, 0).x, link.mapToItem(heading, 0, 0).y, link.width, link.height], width: heading.width});
        }
        function mergedClick(): void {
            var heading = input.findChild(root.appController.board, "laneHeading-merged");
            input.mouseClick(input.findChild(heading, "mergedListLink"));
        }
        function mergedResize(width: int): void { root.probeWindow.contentItem.Window.window.width = width; }
        function mergedCapture(path: string): void {
            var heading = input.findChild(root.appController.board, "laneHeading-merged");
            heading.grabToImage(result => result.saveToFile(path));
        }
'''

def run(root, ipc, wait_trace, wait_state, emit):
    initial = json.loads(ipc("probe", "mergedInfo").stdout)
    assert not initial["visible"], initial
    artifacts = root / "artifacts/runtime/merged-limit"
    artifacts.mkdir(parents=True, exist_ok=True)
    for width in (1120, 620):
        ipc("probe", "mergedResize", str(width))
        for flag in (False, True):
            ipc("probe", "mergedFixture", str(flag).lower())
            time.sleep(0.2)
            info = json.loads(ipc("probe", "mergedInfo").stdout)
            assert info["visible"] == flag, info
            assert info["text"] == "Latest 30 · full list on GitHub", info
            assert "merged" not in info["status"].lower(), info
            if flag:
                assert info["width"] < (110 if width == 620 else 220), info
                x, y, w, h = info["rect"]
                assert x >= 0 and w > 0 and x + w <= info["width"] + 1, info
                ipc("probe", "mergedClick")
                focused = json.loads(ipc("probe", "mergedInfo").stdout)
                assert focused["rect"] == info["rect"] and focused["height"] == info["height"], focused
                wait_trace("open-list", ["--repo", "fixture/one", "--kind", "merged"])
            capture = artifacts / f"header-{width}-{'after' if flag else 'before'}.png"
            capture.unlink(missing_ok=True)
            ipc("probe", "mergedCapture", str(capture))
            deadline = time.monotonic() + 30
            while not capture.exists() and time.monotonic() < deadline:
                time.sleep(0.05)
            assert capture.exists(), capture
            emit("merged-limit-header", windowWidth=width, truncated=flag, **info)
    ipc("probe", "mergedResize", "1120")
    ipc("probe", "refresh")
    wait_state("restore original fixture", lambda value: value["cards"] == 1 and not value["backendRunning"])

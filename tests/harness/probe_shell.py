"""Standalone lifecycle probe shell."""
from merged_probe import QML as MERGED_QML


QML = '''//@ pragma AppId io.github.broken-branch.kanban
import QtQuick
import QtQuick.Window
import QtTest
import Quickshell.Io

Main {
    id: root
    TestCase {
        id: input
        when: false
    }
    IpcHandler {
        target: "probe"
        function state(): string {
            return JSON.stringify({title: root.probeWindow.title,
                width: root.probeWindow.width, height: root.probeWindow.height,
                minimumWidth: root.probeWindow.minimumSize.width,
                minimumHeight: root.probeWindow.minimumSize.height,
                visible: root.probeWindow.visible, backend: root.appController.probeBackendPath,
                mode: root.appController.contentMode,
                pickerReady: root.appController.header.probePicker.popupOpen
                    && root.appController.header.probePicker.probeResults.itemAtIndex(1) !== null,
                cards: root.appController.currentSnapshot.items.length,
                activeRepo: root.appController.activeRepo,
                snapshotRepo: root.appController.currentSnapshot.repo || "",
                detailCardId: root.appController.detailCardId,
                detailItemId: root.appController.detailItem ? root.appController.detailItem.id : "",
                detailError: root.appController.detailError,
                snapshotError: root.appController.snapshotErrors[root.appController.activeRepo] || "",
                configError: root.appController.configError,
                refreshRunning: root.appController.probeRefreshRunning,
                cacheCount: Object.keys(root.appController.snapshots).length,
                queued: root.appController.requestQueue.length,
                activeCommand: root.appController.activeRequest ? root.appController.activeRequest.command : "",
                backendRunning: root.appController.probeBackendRunning});
        }
''' + MERGED_QML + '''
        function credentialRace(action: string): void {
            root.appController.authOwner = "FIXTURE";
            root.appController.refreshSnapshot();
            root.appController.enqueue("snapshot", ["--repo", "fixture/queued"], "snapshot:fixture/queued", 45000, {repo: "fixture/queued"});
            if (action === "token") root.appController.storeToken();
            else root.appController.connectGh();
        }
        function windows(): string {
            return JSON.stringify(root.windows.map(entry => ({
                repo: entry.appController.activeRepo,
                title: entry.appWindow.title,
                snapshot: entry.appController.currentSnapshot.repo || "",
                cards: entry.appController.currentSnapshot.items.map(card => card.id),
                refreshing: entry.appController.probeRefreshRunning,
                visible: entry.appWindow.visible
            })));
        }
        function clickNewWindow(): void {
            input.mouseClick(root.appController.header.probeNewWindowButton);
        }
        function chooseTwo(): void {
            var picker = root.appController.header.probePicker;
            var index = picker.filtered.findIndex(option => picker.optionValue(option) === "fixture/two");
            input.mouseClick(picker.probeResults.itemAtIndex(index));
        }
        function closeTwo(): void { root.findWindow("fixture/two").appWindow.contentItem.Window.window.close(); }
        function openThree(): void { root.openWindow("alternate/three"); }
        function hideTwo(): void { root.findWindow("fixture/two").appWindow.visible = false; }
        function hide(): void { root.probeWindow.visible = false; }
        function retryConfig(): void { root.appController.loadConfig(); }
        function switchToTwo(): void { root.select(root.appController, "fixture/two", false); }
        function refresh(): void { root.appController.refreshSnapshot(); }
        function timedRefresh(): void { root.appController.refreshSnapshot(false); }
        function detailA(): void { root.appController.showDetail({id: "fixture/two#issue:1", repo: "fixture/two", kind: "issue", number: 1}); }
        function detailB(): void { root.appController.showDetail({id: "fixture/two#issue:2", repo: "fixture/two", kind: "issue", number: 2}); }
        function timeoutDetail(): void { root.appController.showDetail({id: "fixture/two#issue:99", repo: "fixture/two", kind: "issue", number: 99}, true); }
        function close(): void { root.probeWindow.contentItem.Window.window.close(); }
    }
}
'''

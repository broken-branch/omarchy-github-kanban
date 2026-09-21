//@ pragma AppId io.github.broken-branch.kanban
import QtQuick
import Quickshell
import Quickshell.Io
import "Bridge.js" as Bridge
import "Commons"

Windows {
    id: root
    property bool startupHandled: false
    property bool quitting: false
    property bool windowsWriteInFlight: false
    property bool windowsWriteDirty: false
    property var windowsWriteController: null

    onLastWindowClosed: {
        if (!quitting)
            Qt.quit();
    }

    function initializeConfig(source, data, request) {
        if (!startupHandled && request.command === "config") {
            startupHandled = true;
            var saved = Array.isArray(data.windows) ? data.windows : [];
            if (saved.length) {
                var restored = saved.filter(repo => Bridge.repositoryEntry(data.repositories, repo));
                if (restored.length) {
                    source.applyConfig(data, {
                        selectedRepo: restored[0]
                    }, true);
                    for (var i = 1; i < restored.length; ++i)
                        openWindow(restored[i], false);
                    if (restored.length !== saved.length)
                        rememberWindows();
                    return true;
                }
            }
            source.applyConfig(data, request.context, true);
            if (source.activeRepo)
                rememberWindows();
            return true;
        }
        if (request.context.windowsWrite) {
            windowsWritten(data, request.context.repos);
            return true;
        }
        return false;
    }

    function windowRepos() {
        return windows.filter(entry => !entry.closeRequested).map(entry => entry.appController.activeRepo).filter(repo => repo.length > 0);
    }

    function rememberWindows() {
        windowsWriteDirty = true;
        writeWindows();
    }

    function writeWindows() {
        if (quitting || windowsWriteInFlight || !windowsWriteDirty)
            return;
        var entry = windows.find(candidate => !candidate.closeRequested);
        if (!entry)
            entry = windows.length ? windows[windows.length - 1] : null;
        if (!entry)
            return;
        var repos = windowRepos();
        windowsWriteDirty = false;
        windowsWriteInFlight = true;
        windowsWriteController = entry.appController;
        windowsWriteController.enqueue("windows-set", repos.reduce((argumentsList, repo) => argumentsList.concat(["--repo", repo]), []), "windows-mutation", 15000, {
            windowsWrite: true,
            repos: repos
        });
    }

    function requestWindowClose(entry) {
        if (quitting || entry.closeRequested)
            return;
        entry.closeRequested = true;
        if (entry.appController !== windowsWriteController)
            entry.appController.close();
        rememberWindows();
    }

    function windowsWritten(data, savedRepos) {
        windowsWriteInFlight = false;
        windowsWriteController = null;
        for (var entry of windows.slice()) {
            var saved = savedRepos.some(repo => repo.toLowerCase() === entry.appController.activeRepo.toLowerCase());
            if (entry.closeRequested && !saved) {
                entry.appController.close();
                windowClosed(entry);
            } else {
                entry.appController.applyConfig(data, {}, false);
            }
        }
        writeWindows();
    }

    function windowsWriteFailed() {
        windowsWriteInFlight = false;
        windowsWriteController = null;
        windowsWriteDirty = false;
        for (var entry of windows.slice()) {
            if (entry.closeRequested) {
                entry.appController.close();
                windowClosed(entry);
            }
        }
    }

    function quit() {
        quitting = true;
        for (var entry of windows) {
            entry.appController.close();
        }
        Qt.quit();
    }

    IpcHandler {
        target: "window"
        function openNextProject(): void {
            for (var repository of root.appController.repositories) {
                if (!root.findWindow(repository.repo)) {
                    root.openWindow(repository.repo);
                    return;
                }
            }
            root.openWindow(root.lastRepo);
        }
        function quit(): void {
            root.quit();
        }
    }

    Component.onCompleted: openWindow("")
}

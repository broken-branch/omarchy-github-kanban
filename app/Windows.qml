import QtQuick
import Quickshell
import "Commons"
import "Bridge.js" as Bridge

Scope {
    id: root
    signal lastWindowClosed
    property var windows: []
    property string lastRepo: ""
    readonly property var appController: windows.length ? windows[0].appController : null

    function rememberWindows() {
    }
    function initializeConfig(source, data, request) {
        return false;
    }
    function requestWindowClose(entry) {
        entry.appController.close();
        windowClosed(entry);
    }
    function quit() {
        for (var entry of windows.slice())
            requestWindowClose(entry);
    }

    function findWindow(repo) {
        return windows.find(entry => entry.appController.activeRepo.toLowerCase() === repo.toLowerCase());
    }

    function showWindow(entry) {
        entry.appWindow.minimized = false;
        entry.appWindow.visible = true;
    }

    function openWindow(repo, remember) {
        var existing = findWindow(repo);
        if (existing) {
            showWindow(existing);
            return existing;
        }
        var entry = projectWindow.createObject(root, {
            manager: root,
            initialRepo: repo
        });
        windows = windows.concat([entry]);
        if (remember !== false && repo)
            rememberWindows();
        return entry;
    }

    function select(controller, repo, newWindow) {
        var existing = findWindow(repo);
        var target = existing ? existing.appController : newWindow ? openWindow(repo).appController : controller;
        if (existing)
            showWindow(existing);
        target.enqueue("repo-select", ["--repo", repo], "config-mutation", 15000, {
            selectedRepo: repo
        });
    }

    function publishConfig(source, data, request) {
        lastRepo = data.activeRepo || "";
        if (initializeConfig(source, data, request))
            return;
        for (var entry of windows.slice()) {
            var controller = entry.appController;
            var context = controller === source ? request.context : {};
            var nextRepo = context.selectedRepo || (Bridge.repositoryEntry(data.repositories, controller.activeRepo) ? controller.activeRepo : lastRepo);
            var existing = findWindow(nextRepo);
            if (existing && existing !== entry && !controller.startInSetup && !controller.addingRepository) {
                showWindow(existing);
                requestWindowClose(entry);
            } else {
                controller.applyConfig(data, context, controller === source);
            }
        }
    }

    function invalidateCredentials(owner) {
        for (var entry of windows)
            entry.appController.invalidateCredentials(owner);
    }

    function windowClosed(entry) {
        windows = windows.filter(candidate => candidate !== entry);
        entry.destroy();
        if (!windows.length)
            lastWindowClosed();
    }

    Component {
        id: projectWindow
        ProjectWindow {}
    }
    ThemeSource {}
}

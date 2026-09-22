import QtQuick
import Quickshell.Io
import "app" as App
import "app/Bridge.js" as Bridge
import "app/views/Time.js" as Time

App.Windows {
    id: root
    readonly property var pluginTransport: root
    property int refreshIntervalSec
    property string badgeLane
    property bool popupOpen: false
    property var config: ({
            repositories: []
        })
    property bool configAvailable: false
    property var counts: ({})
    property var errors: ({})
    property var retryAts: ({})
    readonly property var projects: config.repositories
    readonly property string badgeText: {
        if (badgeLane === "None")
            return "";
        if (!configAvailable)
            return "?";
        var total = 0;
        for (var project of projects) {
            if (!counts[project.repo])
                return "?";
            total += counts[project.repo][badgeLane.toLowerCase()];
        }
        return total > 0 ? String(total) : "";
    }

    property var clients: []
    property var client: null
    property bool busy: false
    property bool stdoutDone: false
    property bool exitSeen: false
    property string output: ""
    property int exitCode: -1

    function submit(source) {
        source.deadline.stop();
        clients = clients.concat([source]);
        startNext();
    }
    function cancel(source) {
        clients = clients.filter(candidate => candidate !== source);
        if (client === source)
            process.running = false;
    }
    function startNext() {
        if (busy || process.running || !clients.length)
            return;
        var queue = clients.slice();
        busy = true;
        client = queue.shift();
        clients = queue;
        stdoutDone = false;
        exitSeen = false;
        output = "";
        process.command = client.command;
        client.deadline.restart();
        process.running = true;
    }
    function finish() {
        if (!stdoutDone || !exitSeen)
            return;
        var source = client;
        client = null;
        busy = false;
        if (source) {
            source.running = false;
            var request = source.controller.activeRequest;
            if (request) {
                request.stdout = output;
                request.stdoutDone = true;
                request.exitSeen = true;
                request.exitCode = exitCode;
                source.controller.maybeFinishRequest();
            }
        }
        Qt.callLater(startNext);
    }
    function refresh(force) {
        reader.enqueue("config", [], "config", 15000, {
            poll: force === true
        });
    }
    function pollProjects(force) {
        for (var project of projects) {
            if (Bridge.accessPending(config, project.repo))
                continue;
            if (!force && Bridge.retryPending(retryAts[project.repo]))
                continue;
            reader.enqueue("snapshot", ["--repo", project.repo], "snapshot:" + project.repo, 45000, {
                repo: project.repo
            });
        }
    }
    function initializeConfig(source, data, request) {
        counts = Bridge.retainAccessCompatibleCache(config, data, counts, {}).snapshots;
        errors = Bridge.retainAccessCompatibleCache(config, data, errors, {}).snapshots;
        retryAts = Bridge.retainAccessCompatibleCache(config, data, retryAts, {}).snapshots;
        config = data;
        configAvailable = true;
        reader.requestQueue = Bridge.invalidateCredentialReads("", reader.latestRequest, reader.requestQueue, reader.activeRequest);
        var retained = {};
        for (var project of projects)
            if (!Bridge.accessPending(config, project.repo) && counts[project.repo])
                retained[project.repo] = counts[project.repo];
        counts = retained;
        if (badgeLane !== "None" || popupOpen || request.context.poll)
            pollProjects(request.context.poll === true);
        return false;
    }
    function invalidateCredentials(owner) {
        counts = owner ? Bridge.invalidateOwnerCache(owner, counts, {}).snapshots : ({});
        errors = owner ? Bridge.invalidateOwnerCache(owner, errors, {}).snapshots : ({});
        retryAts = owner ? Bridge.invalidateOwnerCache(owner, retryAts, {}).snapshots : ({});
        reader.requestQueue = Bridge.invalidateCredentialReads(owner, reader.latestRequest, reader.requestQueue, reader.activeRequest);
        for (var entry of windows)
            entry.appController.invalidateCredentials(owner);
    }
    function addProject() {
        var entry = openWindow("");
        entry.appController.startInSetup = true;
        entry.appController.addingRepository = true;
    }
    onBadgeLaneChanged: refresh()
    onPopupOpenChanged: {
        if (popupOpen)
            refresh(true);
    }
    Component.onCompleted: refresh()

    App.RequestQueue {
        id: reader
        manager: root
        function handleSuccess(request, data) {
            if (request.command === "config") {
                root.publishConfig(reader, data, request);
            } else {
                var next = Bridge.copyMap(root.counts);
                next[request.context.repo] = data.counts;
                root.counts = next;
                var errors = Bridge.copyMap(root.errors);
                delete errors[request.context.repo];
                root.errors = errors;
                var retries = Bridge.copyMap(root.retryAts);
                delete retries[request.context.repo];
                root.retryAts = retries;
            }
        }
        function handleFailure(request, code, message, retryAt) {
            if (request.command === "config")
                root.configAvailable = false;
            else {
                var next = Bridge.copyMap(root.counts);
                delete next[request.context.repo];
                root.counts = next;
                var errors = Bridge.copyMap(root.errors);
                errors[request.context.repo] = code === "rate_limited" && retryAt ? "GitHub rate limit reached; retrying at " + Time.clock(retryAt) : message;
                root.errors = errors;
                var retries = Bridge.copyMap(root.retryAts);
                if (code === "rate_limited" && retryAt)
                    retries[request.context.repo] = retryAt;
                else
                    delete retries[request.context.repo];
                root.retryAts = retries;
            }
        }
    }
    Timer {
        interval: Math.max(60, Math.min(3600, root.refreshIntervalSec)) * 1000
        running: root.badgeLane !== "None"
        repeat: true
        onTriggered: root.refresh()
    }
    Process {
        id: process
        stdout: StdioCollector {
            waitForEnd: true
            onStreamFinished: {
                root.output = text;
                root.stdoutDone = true;
                root.finish();
            }
        }
        onExited: code => {
            root.exitCode = code;
            root.exitSeen = true;
            root.finish();
        }
    }
}

import QtQuick
import "Bridge.js" as Bridge

Item {
    id: root
    required property var manager
    property alias backend: backend
    readonly property string backendPath: decodeURIComponent(Qt.resolvedUrl(".").toString().replace("file://", "")) + "/../backend.py"
    property var requestQueue: []
    property var activeRequest: null
    property var latestRequest: ({})
    property int nextRequestId: 1

    function enqueue(command, argumentsList, key, timeout, context) {
        var request = {
            "id": nextRequestId++,
            "command": command,
            "arguments": argumentsList || [],
            "key": key || "",
            "timeout": timeout,
            "context": context || {},
            "stdout": "",
            "stdoutDone": false,
            "exitSeen": false,
            "exitCode": -1,
            "timedOut": false
        };
        if (request.key)
            latestRequest[request.key] = request.id;
        var queued = [];
        for (var i = 0; i < requestQueue.length; ++i) {
            if (!request.key || requestQueue[i].key !== request.key)
                queued.push(requestQueue[i]);
        }
        queued.push(request);
        requestQueue = queued;
        startNextRequest();
        return request.id;
    }

    function startNextRequest() {
        if (activeRequest || backend.running || requestQueue.length === 0)
            return;
        var queued = requestQueue.slice();
        var request = queued.shift();
        requestQueue = queued;
        if (request.key && latestRequest[request.key] !== request.id) {
            Qt.callLater(startNextRequest);
            return;
        }
        activeRequest = request;
        backend.command = ["python3", "-B", backendPath, request.command].concat(request.arguments);
        backend.deadline.interval = request.timeout;
        backend.deadline.restart();
        backend.running = true;
    }

    function maybeFinishRequest() {
        var request = activeRequest;
        if (!request || !request.exitSeen || !request.stdoutDone)
            return;
        backend.deadline.stop();
        activeRequest = null;
        var stale = request.key && latestRequest[request.key] !== request.id;
        if (!stale) {
            if (request.timedOut)
                handleFailure(request, "backend_error", "The backend request timed out.");
            else if (request.exitCode !== 0)
                handleFailure(request, "backend_error", "The backend process failed.");
            else
                parseReply(request);
        }
        Qt.callLater(startNextRequest);
    }

    function parseReply(request) {
        var parsed = Bridge.parseReply(request.stdout, request.command);
        if (!parsed.valid) {
            handleFailure(request, "backend_error", parsed.message);
            return;
        }
        var reply = parsed.reply;
        if (!reply.ok) {
            handleFailure(request, String(reply.code || "backend_error"), String(reply.message || "The request failed."), reply.retryAt);
            return;
        }
        var unwrapped = Bridge.unwrapData(reply.data, request.command, request.context);
        if (!unwrapped.valid) {
            handleFailure(request, "backend_error", "The backend returned invalid command data.");
            return;
        }
        handleSuccess(request, unwrapped.value);
    }

    function handleSuccess(request, data) {
    }
    function handleFailure(request, code, message, retryAt) {
    }
    BackendProcess {
        id: backend
        controller: root
        transport: root.manager.pluginTransport || null
    }
}

import QtQuick
import Quickshell.Io

Item {
    id: root
    required property var controller
    property var transport: null
    property bool running: false
    property var command: []
    onRunningChanged: {
        if (transport) {
            if (running)
                transport.submit(root);
            else
                transport.cancel(root);
        }
    }
    Component.onDestruction: {
        if (transport)
            transport.cancel(root);
    }
    property alias deadline: requestTimeout

    Loader {
        active: !root.transport
        sourceComponent: Component {
            Process {
                command: root.command
                running: root.running

                stdout: StdioCollector {
                    waitForEnd: true
                    onStreamFinished: {
                        if (!root.controller.activeRequest)
                            return;
                        root.controller.activeRequest.stdout = String(text || "");
                        root.controller.activeRequest.stdoutDone = true;
                        root.controller.maybeFinishRequest();
                    }
                }
                onExited: exitCode => {
                    root.running = false;
                    if (!root.controller.activeRequest)
                        return;
                    root.controller.activeRequest.exitCode = exitCode;
                    root.controller.activeRequest.exitSeen = true;
                    root.controller.maybeFinishRequest();
                }
            }
        }
    }

    Timer {
        id: requestTimeout

        repeat: false
        onTriggered: {
            if (!root.controller.activeRequest)
                return;
            root.controller.activeRequest.timedOut = true;
            if (root.running)
                root.running = false;
        }
    }
}

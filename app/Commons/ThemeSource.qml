import QtQuick
import Quickshell
import Quickshell.Io

// Instantiate once at the application root; Process is stopped with its owner.
Process {
    command: ["python3", "-B", decodeURIComponent(Qt.resolvedUrl("theme.py").toString().replace("file://", ""))]
    running: true
    stdout: SplitParser {
        onRead: data => {
            try {
                Color.snapshot = JSON.parse(data);
            } catch (error) {
                console.warn("Theme snapshot unavailable");
            }
        }
    }
    Component.onDestruction: running = false
}

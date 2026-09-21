pragma Singleton
import QtQuick

QtObject {
    id: root
    property var snapshot: ({
            palette: {},
            shell: {},
            available: false
        })
    readonly property bool available: snapshot.available
    readonly property color foreground: snapshot.palette.foreground || "#cacccc"
    readonly property color background: snapshot.palette.background || "#101315"
    readonly property color accent: snapshot.palette.accent || "#cacccc"
    readonly property color muted: snapshot.palette.muted || "#707880"
    readonly property color urgent: snapshot.palette.urgent || "#a55555"
    readonly property QtObject lane: QtObject {
        readonly property color ready: root.snapshot.lane?.ready || "#cacccc"
        readonly property color working: root.snapshot.lane?.working || "#d9dbdc"
        readonly property color review: root.snapshot.lane?.review || "#aeaeae"
        readonly property color blocked: root.snapshot.lane?.blocked || "#a55555"
        readonly property color merged: root.snapshot.lane?.merged || "#9fa5a9"
    }
    function token(key, fallback) {
        return snapshot.shell[key] === undefined ? fallback : snapshot.shell[key];
    }
    readonly property QtObject popups: QtObject {
        readonly property color background: Qt.alpha(root.token("popups.background", root.background), root.token("popups.background-alpha", 1))
        readonly property color text: root.token("popups.text", root.foreground)
        readonly property color border: Qt.alpha(root.token("popups.border", root.accent), root.token("popups.border-alpha", 1))
    }
}

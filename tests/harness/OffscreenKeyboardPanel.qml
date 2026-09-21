import QtQuick
import Quickshell

// Offscreen has no layer-shell backend; retain the production popup's content.
FloatingWindow {
    required property Item anchorItem
    required property QtObject bar
    property var owner
    property bool open: false
    property Item focusTarget
    property int contentWidth
    property int contentHeight
    implicitWidth: contentWidth
    implicitHeight: contentHeight
    visible: open
    function fittedContentWidth(value) {
        return value;
    }
    function fittedContentHeight(value) {
        return value;
    }
    onOpenChanged: {
        if (open && focusTarget)
            Qt.callLater(() => focusTarget.forceActiveFocus());
    }
}

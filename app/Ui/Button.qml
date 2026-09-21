import QtQuick
import "../Commons"

Rectangle {
    id: root
    property string text: ""
    property bool focusable: false
    property bool hasCursor: false
    property bool bordered: false
    property color foreground: Color.foreground
    property color background: "transparent"
    property color accent: Color.accent
    property string fontFamily: Style.font.family
    property real fontSize: Style.font.body
    property real horizontalPadding: Style.spacing.controlPaddingX
    property real verticalPadding: Style.spacing.controlPaddingY
    readonly property bool hot: enabled && (mouse.containsMouse || hasCursor)
    readonly property bool pressed: mouse.pressed
    readonly property color effectiveForeground: enabled ? foreground : Color.muted
    readonly property color effectiveAccent: enabled ? accent : Color.muted
    readonly property color textColor: effectiveForeground
    signal clicked
    activeFocusOnTab: focusable
    implicitWidth: label.implicitWidth + 2 * (horizontalPadding + Style.reservedBorder)
    implicitHeight: label.implicitHeight + 2 * (verticalPadding + Style.reservedBorder)
    radius: Style.cornerRadius
    color: !enabled ? background : pressed ? Style.pressedFillFor(effectiveForeground, effectiveAccent) : activeFocus ? Style.focusFillFor(effectiveForeground, effectiveAccent) : hot ? Style.hoverFillFor(effectiveForeground, effectiveAccent) : background
    border.width: activeFocus ? Style.focusBorderWidth : hot ? Style.hoverBorderWidth : bordered ? Style.normalBorderWidth : 0
    border.color: activeFocus ? Style.focusBorderFor(effectiveForeground, effectiveAccent) : hot ? Style.hoverBorderFor(effectiveForeground, effectiveAccent) : Style.normalBorderFor(effectiveForeground, effectiveAccent)
    Keys.onPressed: event => {
        if (enabled && focusable && [Qt.Key_Return, Qt.Key_Enter, Qt.Key_Space].indexOf(event.key) >= 0) {
            clicked();
            event.accepted = true;
        }
    }
    Text {
        id: label
        anchors.centerIn: parent
        text: root.text
        textFormat: Text.PlainText
        color: root.textColor
        font.family: root.fontFamily
        font.pixelSize: root.fontSize
    }
    MouseArea {
        id: mouse
        anchors.fill: parent
        hoverEnabled: true
        cursorShape: root.enabled ? Qt.PointingHandCursor : Qt.ArrowCursor
        onClicked: {
            if (root.focusable)
                root.forceActiveFocus();
            root.clicked();
        }
    }
}

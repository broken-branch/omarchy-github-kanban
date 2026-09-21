import QtQuick
import QtQuick.Controls as Controls
import "../Commons"

Controls.TextField {
    id: root
    property color foreground: Color.foreground
    property color accent: Color.accent
    property bool hasCursor: false
    property real horizontalPadding: Style.spacing.controlPaddingX
    property real verticalPadding: Style.spacing.inputPaddingY
    readonly property color effectiveForeground: enabled ? foreground : Color.muted
    readonly property color effectiveAccent: enabled ? accent : Color.muted
    font.family: Style.font.family
    font.pixelSize: Style.font.body
    color: effectiveForeground
    placeholderTextColor: Color.muted
    selectionColor: Style.selectionFillFor(foreground, accent)
    selectedTextColor: foreground
    leftPadding: horizontalPadding + Style.reservedBorder
    rightPadding: leftPadding
    topPadding: verticalPadding + Style.reservedBorder
    bottomPadding: topPadding
    implicitWidth: contentWidth + leftPadding + rightPadding
    background: Rectangle {
        radius: Style.cornerRadius
        color: Style.controlFill(root.activeFocus, root.enabled && (root.hovered || root.hasCursor), root.effectiveForeground, root.effectiveAccent)
        border.width: Style.controlBorderWidth(root.activeFocus, root.enabled && (root.hovered || root.hasCursor))
        border.color: Style.controlBorder(root.activeFocus, root.enabled && (root.hovered || root.hasCursor), root.effectiveForeground, root.effectiveAccent)
    }
}

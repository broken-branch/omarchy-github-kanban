import QtQuick
import QtQuick.Controls as Controls
import "../Commons"

Controls.ScrollBar {
    id: root

    policy: Controls.ScrollBar.AsNeeded
    visible: policy === Controls.ScrollBar.AlwaysOn || (policy === Controls.ScrollBar.AsNeeded && size < 1)

    contentItem: Rectangle {
        implicitWidth: Style.space(6)
        implicitHeight: Style.space(6)
        radius: Math.min(width, height) / 2
        color: root.pressed ? Color.foreground : root.hovered ? Color.accent : Color.muted
    }

    background: Item {
        implicitWidth: Style.space(6)
        implicitHeight: Style.space(6)
    }
}

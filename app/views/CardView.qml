import QtQuick
import QtQuick.Layouts
import "../Commons"
import "BoardModel.js" as BoardModel
import "Time.js" as Time

FocusScope {
    id: root

    required property var card
    property bool selected: false
    property bool hovered: pointer.containsMouse
    signal activated

    implicitHeight: content.implicitHeight + Style.space(12)
    activeFocusOnTab: true

    function badgeText() {
        if (!card || card.kind !== "pr")
            return [];
        var badges = [];
        var merged = card.lane === "merged";
        if (card.isDraft)
            badges.push("Draft");
        if (merged && card.checkState === "fail")
            badges.push("Checks: fail");
        else if (!merged && card.checksAvailable === false)
            badges.push("Checks unavailable");
        else if (!merged && card.checkState && card.checkState !== "none")
            badges.push("Checks: " + String(card.checkState));
        if (merged && card.reviewState === "changes_requested")
            badges.push("Review: changes requested");
        else if (!merged && card.reviewState && card.reviewState !== "none")
            badges.push("Review: " + String(card.reviewState).replace("_", " "));
        if (!merged && card.mergeState)
            badges.push("Merge: " + String(card.mergeState));
        return badges;
    }

    Keys.onReturnPressed: event => {
        root.activated();
        event.accepted = true;
    }
    Keys.onEnterPressed: event => {
        root.activated();
        event.accepted = true;
    }
    Keys.onSpacePressed: event => {
        root.activated();
        event.accepted = true;
    }

    Rectangle {
        anchors.fill: parent
        radius: Style.cornerRadius
        color: root.activeFocus ? Style.focusFillFor(Color.foreground, Color.accent) : root.hovered ? Style.hoverFillFor(Color.foreground, Color.accent) : root.selected ? Style.selectedFillFor(Color.foreground, Color.accent) : Color.popups.background
        border.width: root.activeFocus ? Style.focusBorderWidth : root.hovered ? Style.hoverBorderWidth : root.selected ? Math.max(Style.normalBorderWidth, Style.selectedBorderWidth) : Style.normalBorderWidth
        border.color: root.activeFocus ? Style.focusBorderFor(Color.foreground, Color.accent) : root.hovered ? Style.hoverBorderFor(Color.foreground, Color.accent) : root.selected ? Style.selectedBorderFor(Color.foreground, Color.accent) : Color.popups.border
    }

    ColumnLayout {
        id: content

        anchors.fill: parent
        anchors.margins: Style.space(6)
        spacing: Style.space(7)

        ColumnLayout {
            Layout.fillWidth: true
            spacing: Style.space(8)

            Text {
                textFormat: Text.PlainText
                Layout.fillWidth: true
                wrapMode: Text.Wrap
                text: (root.card.kind === "pr" ? "PR" : "Issue") + " #" + root.card.number
                color: root.selected ? Style.selectedStateColor(Color.foreground, Color.accent) : Color.foreground
                font.family: Style.font.family
                font.pixelSize: Style.font.bodySmall
                font.bold: true
            }

            Text {
                textFormat: Text.PlainText
                visible: root.card.author !== null && root.card.author !== undefined
                text: visible ? "@" + root.card.author : ""
                color: root.selected ? Style.selectedStateColor(Color.popups.text, Color.accent) : Color.popups.text
                font.family: Style.font.family
                font.pixelSize: Style.font.bodySmall
                wrapMode: Text.WrapAnywhere
                Layout.fillWidth: true
            }
        }

        Text {
            textFormat: Text.PlainText
            Layout.fillWidth: true
            text: root.card.title || "Untitled"
            color: root.selected ? Style.selectedStateColor(Color.foreground, Color.accent) : Color.foreground
            font.family: Style.font.family
            font.pixelSize: Style.font.body
            font.bold: true
            wrapMode: Text.Wrap
        }

        Text {
            textFormat: Text.PlainText
            Layout.fillWidth: true
            visible: text.length > 0
            text: root.card.lane === "blocked" ? String(root.card.blockedReason || "") : ""
            color: root.selected ? Style.selectedStateColor(Color.popups.text, Color.accent) : Color.popups.text
            font.family: Style.font.family
            font.pixelSize: Style.font.bodySmall
            font.bold: true
            wrapMode: Text.Wrap
        }

        Text {
            textFormat: Text.PlainText
            Layout.fillWidth: true
            visible: text.length > 0
            text: {
                var labels = root.card && root.card.labels ? root.card.labels : [];
                if (!labels.length)
                    return "";
                var visibleLabels = labels.slice(0, 3).join(" · ");
                return labels.length > 3 ? visibleLabels + " · +" + (labels.length - 3) : visibleLabels;
            }
            color: root.selected ? Style.selectedStateColor(Color.popups.text, Color.accent) : Color.popups.text
            font.family: Style.font.family
            font.pixelSize: Style.font.bodySmall
            wrapMode: Text.Wrap
        }

        Text {
            textFormat: Text.PlainText
            Layout.fillWidth: true
            visible: text.length > 0
            text: BoardModel.linkedIssuesText(root.card)
            color: root.selected ? Style.selectedStateColor(Color.popups.text, Color.accent) : Color.popups.text
            font.family: Style.font.family
            font.pixelSize: Style.font.bodySmall
            font.bold: true
            wrapMode: Text.Wrap
        }

        Flow {
            id: badges
            Layout.fillWidth: true
            spacing: Style.space(5)
            visible: repeater.count > 0

            Repeater {
                id: repeater
                model: root.badgeText()

                Rectangle {
                    required property string modelData
                    readonly property bool urgentBadge: modelData.indexOf("fail") !== -1 || modelData.indexOf("changes requested") !== -1 || modelData.indexOf("dirty") !== -1 || modelData.indexOf("blocked") !== -1

                    width: Math.min(badges.width, badgeLabel.implicitWidth + Style.space(12))
                    height: badgeLabel.contentHeight + Style.space(6)
                    radius: height / 2
                    color: root.selected ? Style.selectedFillFor(Color.foreground, Color.accent) : Color.popups.background
                    border.width: Style.normalBorderWidth
                    border.color: urgentBadge ? Color.urgent : Color.popups.border

                    Text {
                        id: badgeLabel
                        textFormat: Text.PlainText
                        anchors.centerIn: parent
                        width: parent.width - Style.space(12)
                        wrapMode: Text.Wrap
                        text: parent.modelData
                        color: root.selected ? Style.selectedStateColor(Color.popups.text, Color.accent) : Color.popups.text
                        font.family: Style.font.family
                        font.pixelSize: Style.font.bodySmall
                    }
                }
            }
        }

        Text {
            textFormat: Text.PlainText
            Layout.fillWidth: true
            visible: text.length > 0
            text: root.card && root.card.updatedAt ? "Updated " + Time.local(root.card.updatedAt) : ""
            color: root.selected ? Style.selectedStateColor(Color.popups.text, Color.accent) : Color.popups.text
            font.family: Style.font.family
            font.pixelSize: Style.font.bodySmall
            wrapMode: Text.Wrap
        }
    }

    MouseArea {
        id: pointer
        anchors.fill: parent
        hoverEnabled: true
        cursorShape: Qt.PointingHandCursor
        onClicked: {
            root.forceActiveFocus();
            root.activated();
        }
    }
}

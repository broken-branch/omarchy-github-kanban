import QtQuick
import QtQuick.Controls as Controls
import QtQuick.Layouts
import "../Commons"
import "../Ui" as Ui
import "Time.js" as Time

FocusScope {
    id: root

    property var item: null
    property bool loading: false
    property string errorMessage: ""
    readonly property bool narrow: width < 620
    readonly property bool hasItem: item !== null && item !== undefined

    signal closeRequested
    signal retryRequested
    signal openItemRequested(string repo, string kind, int number)

    activeFocusOnTab: true

    function displayDate(value) {
        if (!value)
            return "Unavailable";
        return Time.local(value) || "Unavailable";
    }

    function listText(values) {
        return values && values.length ? values.join(", ") : "None";
    }

    function statusText() {
        if (!hasItem)
            return "";
        if (item.kind !== "pr")
            return "Issue · " + String(item.lane || "unknown");
        return "PR · " + String(item.lane || "unknown") + " · Checks " + String(item.checkState || "unknown") + " · Review " + String(item.reviewState || "unknown") + " · Merge " + String(item.mergeState || "unknown");
    }

    function unblockText() {
        var numbers = [];
        var blockedBy = item && item.blockedBy ? item.blockedBy : [];
        for (var i = 0; i < blockedBy.length; ++i) {
            if (blockedBy[i].state === "open")
                numbers.push("#" + blockedBy[i].number);
        }
        if (!numbers.length)
            return "";
        if (numbers.length === 1)
            return "Unblocks when " + numbers[0] + " closes";
        return "Unblocks when " + numbers.slice(0, -1).join(", ") + " and " + numbers[numbers.length - 1] + " close";
    }

    Keys.onEscapePressed: event => {
        closeRequested();
        event.accepted = true;
    }

    Keys.onPressed: event => {
        var lineStep = Style.space(40);
        if (event.key === Qt.Key_Up)
            detailScroll.contentY = Math.max(0, detailScroll.contentY - lineStep);
        else if (event.key === Qt.Key_Down)
            detailScroll.contentY = Math.min(Math.max(0, detailScroll.contentHeight - detailScroll.height), detailScroll.contentY + lineStep);
        else if (event.key === Qt.Key_PageUp)
            detailScroll.contentY = Math.max(0, detailScroll.contentY - detailScroll.height);
        else if (event.key === Qt.Key_PageDown)
            detailScroll.contentY = Math.min(Math.max(0, detailScroll.contentHeight - detailScroll.height), detailScroll.contentY + detailScroll.height);
        else if (event.key === Qt.Key_Home)
            detailScroll.contentY = 0;
        else if (event.key === Qt.Key_End)
            detailScroll.contentY = Math.max(0, detailScroll.contentHeight - detailScroll.height);
        else
            return;
        event.accepted = true;
    }

    onVisibleChanged: {
        if (visible)
            Qt.callLater(() => closeButton.forceActiveFocus());
    }

    Rectangle {
        anchors.fill: parent
        color: Qt.tint(Color.background, Style.selectedFillFor(Color.foreground, Color.accent))
        border.width: root.narrow ? 0 : Style.normalBorderWidth
        border.color: Color.popups.border
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: Style.space(14)
        spacing: Style.space(10)

        RowLayout {
            Layout.fillWidth: true
            spacing: Style.space(8)

            Text {
                textFormat: Text.PlainText
                Layout.fillWidth: true
                text: root.hasItem ? (root.item.kind === "pr" ? "PR " : "Issue ") + "#" + root.item.number : "Details"
                color: Color.foreground
                font.family: Style.font.family
                font.pixelSize: Style.font.title
                font.bold: true
                elide: Text.ElideRight
            }

            Ui.Button {
                id: closeButton

                text: "Close"
                focusable: true
                onClicked: root.closeRequested()
            }
        }

        Rectangle {
            Layout.fillWidth: true
            implicitHeight: Math.max(stateMessage.implicitHeight, retryButton.implicitHeight) + Style.space(20)
            visible: root.loading || root.errorMessage.length > 0
            radius: Style.cornerRadius
            color: Color.popups.background
            border.width: Style.normalBorderWidth
            border.color: root.errorMessage.length > 0 ? Color.urgent : Color.popups.border

            RowLayout {
                anchors.fill: parent
                anchors.margins: Style.space(10)
                spacing: Style.space(8)

                Text {
                    id: stateMessage
                    textFormat: Text.PlainText

                    Layout.fillWidth: true
                    text: root.errorMessage.length > 0 ? root.errorMessage : "Loading details…"
                    color: root.errorMessage.length > 0 ? Color.urgent : Color.popups.text
                    font.family: Style.font.family
                    font.pixelSize: Style.font.body
                    wrapMode: Text.Wrap
                }

                Ui.Button {
                    id: retryButton
                    visible: root.errorMessage.length > 0
                    text: "Retry"
                    focusable: true
                    onClicked: root.retryRequested()
                }
            }
        }

        Flickable {
            id: detailScroll

            Layout.fillWidth: true
            Layout.fillHeight: true
            visible: root.hasItem
            clip: true
            contentWidth: width
            contentHeight: detailContent.implicitHeight
            boundsBehavior: Flickable.StopAtBounds
            flickableDirection: Flickable.VerticalFlick
            activeFocusOnTab: true

            TapHandler {
                acceptedButtons: Qt.LeftButton
                onTapped: root.forceActiveFocus()
            }

            Controls.ScrollBar.vertical: ThemedScrollBar {
                id: verticalScrollBar
            }

            ColumnLayout {
                id: detailContent

                width: detailScroll.width - (verticalScrollBar.visible ? verticalScrollBar.width + Style.space(6) : 0)
                spacing: Style.space(12)

                Text {
                    textFormat: Text.PlainText
                    Layout.fillWidth: true
                    text: root.item ? root.item.title || "Untitled" : ""
                    color: Color.foreground
                    font.family: Style.font.family
                    font.pixelSize: Style.font.title
                    font.bold: true
                    wrapMode: Text.Wrap
                }

                Ui.SupportingText {
                    text: root.statusText()
                }

                GridLayout {
                    Layout.fillWidth: true
                    columns: root.narrow ? 1 : 2
                    columnSpacing: Style.space(16)
                    rowSpacing: Style.space(8)

                    DetailField {
                        Layout.fillWidth: true
                        label: "Author"
                        value: root.item && root.item.author ? "@" + root.item.author : "Unavailable"
                    }

                    DetailField {
                        Layout.fillWidth: true
                        label: "Updated"
                        value: root.displayDate(root.item ? root.item.updatedAt : "")
                    }

                    DetailField {
                        Layout.fillWidth: true
                        label: "Created"
                        value: root.displayDate(root.item ? root.item.createdAt : "")
                    }

                    DetailField {
                        Layout.fillWidth: true
                        label: "Assignees"
                        value: root.listText(root.item ? root.item.assignees : [])
                    }

                    DetailField {
                        Layout.fillWidth: true
                        label: "Labels"
                        value: root.listText(root.item ? root.item.labels : [])
                    }

                    DetailField {
                        Layout.fillWidth: true
                        label: "Linked issues"
                        value: root.item && root.item.linkedIssues && root.item.linkedIssues.length ? "#" + root.item.linkedIssues.join(", #") : "None"
                    }
                }

                Text {
                    textFormat: Text.PlainText
                    Layout.fillWidth: true
                    visible: root.item && root.item.kind === "issue" && root.item.blockedBy && root.item.blockedBy.length > 0
                    text: "Blocked by"
                    color: Color.foreground
                    font.family: Style.font.family
                    font.pixelSize: Style.font.body
                    font.bold: true
                }

                ColumnLayout {
                    Layout.fillWidth: true
                    visible: root.item && root.item.kind === "issue" && root.item.blockedBy && root.item.blockedBy.length > 0
                    spacing: Style.space(5)

                    Repeater {
                        model: root.item && root.item.blockedBy ? root.item.blockedBy : []

                        Text {
                            required property var modelData

                            textFormat: Text.PlainText
                            Layout.fillWidth: true
                            text: "#" + modelData.number + " · " + (modelData.state === "closed" ? "Done" : "Open") + " · " + modelData.title
                            color: Color.foreground
                            font.family: Style.font.family
                            font.pixelSize: Style.font.bodySmall
                            wrapMode: Text.Wrap
                        }
                    }

                    Ui.SupportingText {
                        visible: text.length > 0
                        text: root.unblockText()
                        font.bold: true
                    }
                }

                Ui.SupportingText {
                    visible: root.item && root.item.kind === "pr" && root.item.blockedReason
                    text: visible ? "Blocked because " + root.item.blockedReason + "." : ""
                    font.bold: true
                }

                Text {
                    textFormat: Text.PlainText
                    Layout.fillWidth: true
                    text: "Checks"
                    visible: root.item && root.item.kind === "pr"
                    color: Color.foreground
                    font.family: Style.font.family
                    font.pixelSize: Style.font.body
                    font.bold: true
                }

                ColumnLayout {
                    Layout.fillWidth: true
                    visible: root.item && root.item.kind === "pr"
                    spacing: Style.space(5)

                    Repeater {
                        model: root.item && root.item.checks ? root.item.checks : []

                        RowLayout {
                            required property var modelData

                            Layout.fillWidth: true
                            spacing: Style.space(8)

                            Text {
                                textFormat: Text.PlainText
                                Layout.fillWidth: true
                                text: parent.modelData.name || "Unnamed check"
                                color: Color.foreground
                                font.family: Style.font.family
                                font.pixelSize: Style.font.bodySmall
                                wrapMode: Text.Wrap
                            }

                            Text {
                                textFormat: Text.PlainText
                                text: parent.modelData.state || "unknown"
                                color: parent.modelData.state === "fail" ? Color.urgent : Color.popups.text
                                font.family: Style.font.family
                                font.pixelSize: Style.font.bodySmall
                                font.bold: true
                            }
                        }
                    }

                    Text {
                        textFormat: Text.PlainText
                        Layout.fillWidth: true
                        visible: !root.item || !root.item.checks || root.item.checks.length === 0
                        text: root.item && root.item.checksAvailable === false ? "Checks unavailable for this credential; they are not treated as passing." : "No checks reported"
                        color: Color.popups.text
                        font.family: Style.font.family
                        font.pixelSize: Style.font.bodySmall
                    }
                }

                Text {
                    textFormat: Text.PlainText
                    Layout.fillWidth: true
                    text: "Description"
                    color: Color.foreground
                    font.family: Style.font.family
                    font.pixelSize: Style.font.body
                    font.bold: true
                }

                Text {
                    textFormat: Text.PlainText
                    Layout.fillWidth: true
                    text: root.item && root.item.body ? root.item.body : "No description provided."
                    color: Color.foreground
                    font.family: Style.font.family
                    font.pixelSize: Style.font.body
                    wrapMode: Text.Wrap
                }
            }
        }

        Text {
            textFormat: Text.PlainText
            Layout.fillWidth: true
            Layout.fillHeight: true
            visible: !root.hasItem && !root.loading && root.errorMessage.length === 0
            text: "This card is no longer available. Close details and choose another card."
            color: Color.popups.text
            font.family: Style.font.family
            font.pixelSize: Style.font.body
            horizontalAlignment: Text.AlignHCenter
            verticalAlignment: Text.AlignVCenter
            wrapMode: Text.Wrap
        }

        Ui.Button {
            Layout.alignment: Qt.AlignRight
            visible: root.hasItem
            text: "Open on GitHub"
            focusable: true
            onClicked: root.openItemRequested(root.item.repo, root.item.kind, root.item.number)
        }
    }

    component DetailField: ColumnLayout {
        property string label: ""
        property string value: ""

        spacing: Style.space(3)

        Text {
            textFormat: Text.PlainText
            Layout.fillWidth: true
            text: parent.label
            color: Color.popups.text
            font.family: Style.font.family
            font.pixelSize: Style.font.bodySmall
            font.bold: true
        }

        Text {
            textFormat: Text.PlainText
            Layout.fillWidth: true
            text: parent.value
            color: Color.foreground
            font.family: Style.font.family
            font.pixelSize: Style.font.body
            wrapMode: Text.Wrap
        }
    }
}

import QtQuick
import QtQuick.Controls as Controls
import QtQuick.Layouts
import "../Commons"
import "../Ui" as Ui
import "BoardModel.js" as BoardModel
import "Time.js" as Time

FocusScope {
    id: root

    property var snapshot: ({
            "items": [],
            "counts": {}
        })
    property string searchText: ""
    property bool loading: false
    property bool stale: false
    property string errorMessage: ""
    property string selectedCardId: ""
    readonly property var columns: BoardModel.project(snapshot && snapshot.items ? snapshot.items : [], searchText)
    readonly property bool hasSourceCards: snapshot && snapshot.items && snapshot.items.length > 0
    readonly property var emptyPresentation: BoardModel.emptyState(snapshot, loading, stale, errorMessage, snapshot && snapshot.fetchedAt ? Time.local(snapshot.fetchedAt) : "")
    readonly property int populatedLanes: columns.filter(column => column.cards.length > 0).length
    // Reserve card width, lane margins and scrollbar clearance before adding a drawer.
    readonly property real scrollbarWidth: columnRepeater.count ? columnRepeater.itemAt(0)?.scrollbarWidth || 0 : 0
    readonly property real minimumDrawerBoardWidth: populatedLanes * (Style.space(94) + 2 * Style.space(4) + scrollbarWidth + Style.space(6)) + (5 - populatedLanes) * Style.space(32) + 4 * Style.space(6)
    property string selectionNotice: ""

    signal cardSelected(var card)
    signal cardActivated(var card)
    signal mergedListRequested
    signal retryRequested

    activeFocusOnTab: true

    function selectCard(id) {
        var card = BoardModel.cardById(columns, id);
        if (!card)
            return;
        selectedCardId = id;
        selectionNotice = "";
        cardSelected(card);
        revealSelection();
    }

    function moveCursor(dx, dy) {
        var next = BoardModel.move(columns, selectedCardId, dx, dy);
        if (next)
            selectCard(next);
    }

    function activateCurrent() {
        var card = BoardModel.cardById(columns, selectedCardId);
        if (card)
            cardActivated(card);
    }

    function reconcileSelection() {
        if (!selectedCardId)
            return;
        var next = BoardModel.selectionState(columns, selectedCardId);
        if (!next.id) {
            selectedCardId = next.id;
            selectionNotice = next.notice;
            cardSelected(null);
        }
    }

    function revealSelection() {
        var found = BoardModel.position(columns, selectedCardId);
        if (!found)
            return;
        var laneItem = columnRepeater.itemAt(found.column);
        if (!laneItem)
            return;
        laneItem.revealCard(found.row);
    }

    onColumnsChanged: reconcileSelection()

    ColumnLayout {
        anchors.fill: parent
        spacing: Style.space(8)

        Rectangle {
            Layout.fillWidth: true
            implicitHeight: stateText.implicitHeight + Style.space(16)
            visible: root.stale || (root.loading && root.hasSourceCards) || root.selectionNotice.length > 0
            radius: Style.cornerRadius
            color: Color.popups.background
            border.width: Style.normalBorderWidth
            border.color: root.stale ? Color.urgent : Color.popups.border

            Text {
                id: stateText
                textFormat: Text.PlainText
                anchors.left: parent.left
                anchors.right: retryButton.visible ? retryButton.left : parent.right
                anchors.verticalCenter: parent.verticalCenter
                anchors.margins: Style.space(8)
                text: root.stale ? (root.errorMessage || "Showing the last successful update.") + (root.snapshot && root.snapshot.fetchedAt ? " Last updated " + Time.local(root.snapshot.fetchedAt) + "." : "") : root.loading ? "Refreshing…" : root.selectionNotice
                color: Color.popups.text
                font.family: Style.font.family
                font.pixelSize: Style.font.bodySmall
                wrapMode: Text.Wrap
            }

            Ui.Button {
                id: retryButton

                anchors.right: parent.right
                anchors.verticalCenter: parent.verticalCenter
                anchors.rightMargin: Style.space(8)
                visible: root.stale
                text: "Retry"
                focusable: true
                bordered: true
                foreground: Color.popups.text
                background: Color.popups.background
                fontSize: Style.font.bodySmall
                onClicked: root.retryRequested()
            }
        }

        Item {
            id: board
            objectName: "boardViewport"
            Layout.fillWidth: true
            Layout.fillHeight: true
            clip: true

            Row {
                id: lanes
                objectName: "boardColumns"
                width: board.width
                height: board.height
                spacing: Style.space(6)
                readonly property real availableWidth: Math.max(0, width - spacing * 4)
                readonly property real minimizedWidth: Math.min(Style.space(32), availableWidth / 5)

                Repeater {
                    id: columnRepeater
                    model: root.columns

                    Rectangle {
                        id: lane
                        required property var modelData
                        objectName: "boardLane"
                        readonly property bool minimized: modelData.cards.length === 0
                        readonly property real scrollbarWidth: verticalScrollBar.implicitWidth
                        width: minimized ? lanes.minimizedWidth : (lanes.availableWidth - (5 - root.populatedLanes) * lanes.minimizedWidth) / root.populatedLanes
                        height: lanes.height
                        radius: Style.cornerRadius
                        color: Color.background
                        border.width: Style.normalBorderWidth
                        border.color: Color.lane[lane.modelData.key]

                        function revealCard(row) {
                            cardList.positionViewAtIndex(row, ListView.Contain);
                        }

                        Text {
                            visible: lane.minimized
                            anchors.centerIn: parent
                            rotation: -90
                            text: lane.modelData.title + "  0"
                            textFormat: Text.PlainText
                            color: Color.lane[lane.modelData.key]
                            font.family: Style.font.family
                            font.pixelSize: Style.font.body
                            font.bold: true
                        }

                        ColumnLayout {
                            visible: !lane.minimized
                            anchors.fill: parent
                            anchors.margins: Style.space(4)
                            spacing: Style.space(8)

                            Rectangle {
                                Layout.fillWidth: true
                                implicitHeight: Style.space(3)
                                radius: height / 2
                                color: Color.lane[lane.modelData.key]
                            }

                            ColumnLayout {
                                objectName: "laneHeading-" + lane.modelData.key
                                Layout.fillWidth: true

                                Text {
                                    objectName: "laneHeader-" + lane.modelData.key
                                    textFormat: Text.PlainText
                                    Layout.fillWidth: true
                                    wrapMode: Text.Wrap
                                    text: lane.modelData.title
                                    color: Color.lane[lane.modelData.key]
                                    font.family: Style.font.family
                                    font.pixelSize: Style.font.title
                                    font.bold: true
                                }

                                RowLayout {
                                    Layout.fillWidth: true
                                    spacing: Style.space(4)
                                    Rectangle {
                                        implicitWidth: laneCount.implicitWidth + Style.space(14)
                                        implicitHeight: laneCount.implicitHeight + Style.space(6)
                                        radius: height / 2
                                        color: Color.background
                                        border.width: Style.normalBorderWidth
                                        border.color: Color.lane[lane.modelData.key]

                                        Text {
                                            id: laneCount
                                            textFormat: Text.PlainText
                                            anchors.centerIn: parent
                                            text: lane.modelData.count
                                            color: Color.lane[lane.modelData.key]
                                            font.family: Style.font.family
                                            font.pixelSize: Style.font.bodySmall
                                            font.bold: true
                                        }
                                    }

                                    Ui.Button {
                                        id: mergedList
                                        objectName: "mergedListLink"
                                        visible: lane.modelData.key === "merged" && !lane.minimized && !!(root.snapshot && root.snapshot.truncated && root.snapshot.truncated.mergedPrs)
                                        Layout.fillWidth: true
                                        Layout.minimumWidth: 0
                                        implicitWidth: linkLabel.implicitWidth + 2 * Style.reservedBorder
                                        implicitHeight: linkLabel.implicitHeight + 2 * Style.reservedBorder
                                        horizontalPadding: 0
                                        verticalPadding: 0
                                        foreground: Color.accent
                                        focusable: true
                                        onClicked: root.mergedListRequested()

                                        Text {
                                            id: linkLabel
                                            objectName: "mergedListText"
                                            anchors.fill: parent
                                            anchors.margins: Style.reservedBorder
                                            text: "Latest 30 · full list on GitHub"
                                            textFormat: Text.PlainText
                                            wrapMode: Text.Wrap
                                            color: mergedList.textColor
                                            font.family: Style.font.family
                                            font.pixelSize: Style.font.bodySmall
                                            font.underline: true
                                        }
                                    }
                                }
                            }

                            ListView {
                                id: cardList
                                Layout.fillWidth: true
                                Layout.fillHeight: true
                                clip: true
                                spacing: Style.space(8)
                                model: lane.modelData.cards
                                boundsBehavior: Flickable.StopAtBounds

                                Controls.ScrollBar.vertical: ThemedScrollBar {
                                    id: verticalScrollBar
                                }

                                delegate: CardView {
                                    objectName: "boardCard"
                                    required property var modelData

                                    width: cardList.width - (verticalScrollBar.visible ? verticalScrollBar.width + Style.space(6) : 0)
                                    card: modelData
                                    selected: root.selectedCardId === modelData.id
                                    onActivated: {
                                        root.selectCard(modelData.id);
                                        root.cardActivated(modelData);
                                    }
                                }
                            }
                        }
                    }
                }
            }
        }
    }

    Rectangle {
        anchors.fill: parent
        anchors.leftMargin: !root.loading && !root.errorMessage ? lanes.minimizedWidth * 5 + lanes.spacing * 4 + Style.space(8) : 0
        visible: root.emptyPresentation.visible
        color: Color.background

        Column {
            anchors.centerIn: parent
            width: Math.min(parent.width - Style.space(48), 420)
            spacing: Style.space(12)

            Text {
                textFormat: Text.PlainText
                anchors.horizontalCenter: parent.horizontalCenter
                width: parent.width
                horizontalAlignment: Text.AlignHCenter
                text: root.emptyPresentation.title
                color: root.emptyPresentation.hasError ? Color.urgent : Color.foreground
                font.family: Style.font.family
                font.pixelSize: Style.font.title
                font.bold: true
                wrapMode: Text.Wrap
            }

            Text {
                textFormat: Text.PlainText
                visible: root.emptyPresentation.detail.length > 0
                width: parent.width
                horizontalAlignment: Text.AlignHCenter
                text: root.emptyPresentation.detail
                color: Color.popups.text
                font.family: Style.font.family
                font.pixelSize: Style.font.body
                wrapMode: Text.Wrap
            }

            Ui.Button {
                anchors.horizontalCenter: parent.horizontalCenter
                visible: root.emptyPresentation.canRetry
                text: "Retry"
                focusable: true
                bordered: true
                background: Color.popups.background
                onClicked: root.retryRequested()
            }
        }
    }
}

import QtQuick
import QtQuick.Controls as Controls
import QtQuick.Layouts
import Quickshell
import "Commons"
import "Ui" as Ui
import "views"
import "views/Time.js" as Time
import "Bridge.js" as Bridge

Scope {
    id: root
    property alias appWindow: window
    property alias appController: controller
    required property var manager
    property string initialRepo: ""
    property bool closeRequested: false

    function statusText() {
        if (controller.actionError)
            return controller.actionError;
        if (controller.snapshotLoading)
            return "Refreshing " + controller.activeRepo + "…";
        if (controller.activeRepo && controller.hasOwn(controller.snapshotErrors, controller.activeRepo))
            return controller.snapshotErrors[controller.activeRepo];
        if (controller.currentSnapshot && controller.currentSnapshot.fetchedAt) {
            var status = "Updated " + Time.local(controller.currentSnapshot.fetchedAt);
            var limited = Bridge.limitedSources(controller.currentSnapshot);
            if (limited.length)
                status += " · Result limit reached for " + limited.join(", ") + "; GitHub has the complete list.";
            return status;
        }
        return "";
    }

    function handleTextKey(text) {
        if (detail.activeFocus)
            return;
        var key = String(text).toLowerCase();
        if (key === "/")
            header.focusSearch();
        else if (key === "r")
            controller.refreshSnapshot();
        else if (key === "o")
            controller.openItem(controller.detailItem || controller.selectedCard);
        else if (key === "p" && controller.activePath)
            controller.openProject(controller.activeRepo);
    }

    Controller {
        id: controller
        manager: root.manager
        activeRepo: root.initialRepo
        window: window
        header: header
        board: board
        setup: setup
        keyCatcher: keyCatcher
    }

    FloatingWindow {
        id: window
        title: controller.activeRepo ? "Kanban — " + controller.activeRepo : "Kanban"
        color: Color.background
        implicitWidth: 1120
        implicitHeight: 720
        minimumSize: Qt.size(620, 440)
        visible: true
        onVisibleChanged: controller.setWindowVisible(visible)
        onClosed: root.manager.requestWindowClose(root)

        FocusScope {
            anchors.fill: parent
            focus: true

            Ui.KeyCatcher {
                id: keyCatcher
                anchors.fill: parent
                blocked: header.editorActive || setup.editorActive || authView.visible
                onMoveRequested: (dx, dy) => {
                    if (!detail.activeFocus && !controller.addingRepository)
                        board.moveCursor(dx, dy);
                }
                onActivateRequested: {
                    if (!detail.activeFocus && !controller.addingRepository)
                        board.activateCurrent();
                }
                onCloseRequested: {
                    if (controller.detailOpen)
                        controller.closeDetail();
                    else if (controller.addingRepository)
                        controller.cancelSetup();
                    else if (controller.authOpen)
                        controller.closeAuth();
                    else
                        controller.requestClose();
                }
                onQuitRequested: root.manager.quit()
                onTextKey: text => root.handleTextKey(text)

                ColumnLayout {
                    anchors.fill: parent
                    anchors.margins: Style.space(14)
                    spacing: Style.space(12)

                    Text {
                        id: themeStatus
                        Layout.fillWidth: true
                        visible: !Color.available
                        text: "Your theme is unavailable. Colors will update when it returns."
                        textFormat: Text.PlainText
                        color: Color.foreground
                        font.family: Style.font.family
                        font.pixelSize: Style.font.bodySmall
                        wrapMode: Text.Wrap
                    }

                    Header {
                        id: header
                        Layout.fillWidth: true
                        visible: controller.contentMode === "board" && controlsExpanded
                        repositoryOptions: controller.repositoryOptions
                        activeRepo: controller.activeRepo
                        activePath: controller.activePath
                        refreshing: controller.snapshotLoading
                        statusText: root.statusText()
                        onRepositorySelected: repo => root.manager.select(controller, repo, false)
                        onNewWindowRequested: repo => root.manager.select(controller, repo, true)
                        onAddRepositoryRequested: controller.addingRepository = true
                        onRemoveRepositoryRequested: repo => controller.removeRepository(repo)
                        onSearchTextEdited: text => board.searchText = text
                        onSearchDismissed: board.forceActiveFocus()
                        onRefreshRequested: controller.refreshSnapshot()
                        onOpenProjectRequested: repo => controller.openProject(repo)
                        onAccessRequested: controller.openAuth()
                    }

                    Item {
                        Layout.fillWidth: true
                        Layout.fillHeight: true

                        SetupView {
                            id: setup
                            anchors.fill: parent
                            visible: controller.contentMode === "setup"
                            busy: controller.activeRequest && controller.activeRequest.command === "repo-add"
                            onAddRequested: (repo, path) => controller.addRepository(repo, path)
                            onCancelRequested: controller.cancelSetup()
                        }

                        AuthView {
                            id: authView
                            anchors.fill: parent
                            visible: controller.contentMode === "board" && controller.authOpen
                            owner: controller.authOwner
                            mode: controller.authChoicePending ? "" : Bridge.accessMode(controller.config, controller.authOwner + "/repository")
                            statusText: controller.authChoicePending ? "Choose how Kanban should access this owner's repositories." : controller.authLoading ? "" : Bridge.authStatusText(controller.authStatus)
                            errorText: controller.authError
                            repositoryError: controller.activeRepo && controller.hasOwn(controller.snapshotErrors, controller.activeRepo) ? Bridge.repositoryAuthError(controller.snapshotErrors[controller.activeRepo]) : ""
                            busy: controller.authLoading
                            onModeRequested: mode => controller.setAuthMode(mode)
                            onTokenPageRequested: controller.openTokenPage()
                            onStoreTokenRequested: controller.storeToken()
                            onGhLoginRequested: controller.connectGh()
                            onRetryRequested: controller.retryAuth()
                            onCloseRequested: controller.closeAuth()
                        }

                        Column {
                            anchors.centerIn: parent
                            width: Math.min(parent.width - Style.space(40), 520)
                            visible: controller.contentMode === "loading" || controller.contentMode === "error"
                            spacing: Style.space(12)

                            Text {
                                textFormat: Text.PlainText
                                width: parent.width
                                text: controller.contentMode === "loading" ? "Loading saved projects…" : "Could not load saved projects"
                                color: Color.foreground
                                font.family: Style.font.family
                                font.pixelSize: Style.font.title
                                font.bold: true
                                horizontalAlignment: Text.AlignHCenter
                                wrapMode: Text.Wrap
                            }

                            Text {
                                textFormat: Text.PlainText
                                width: parent.width
                                visible: controller.contentMode === "error"
                                text: controller.configError
                                color: Color.urgent
                                font.family: Style.font.family
                                font.pixelSize: Style.font.body
                                horizontalAlignment: Text.AlignHCenter
                                wrapMode: Text.Wrap
                            }

                            Ui.Button {
                                anchors.horizontalCenter: parent.horizontalCenter
                                visible: controller.contentMode === "error"
                                text: "Retry"
                                focusable: true
                                onClicked: controller.loadConfig()
                            }
                        }

                        RowLayout {
                            anchors.fill: parent
                            visible: controller.contentMode === "board" && !controller.authOpen
                            spacing: controller.detailOpen && !controller.narrow ? 0 : Style.space(12)

                            BoardView {
                                id: board
                                Layout.fillWidth: true
                                Layout.fillHeight: true
                                visible: !controller.detailOpen || !controller.narrow
                                snapshot: controller.currentSnapshot
                                loading: controller.snapshotLoading
                                stale: controller.activeRepo && controller.hasOwn(controller.snapshotErrors, controller.activeRepo)
                                errorMessage: stale ? controller.snapshotErrors[controller.activeRepo] : ""
                                onCardSelected: card => {
                                    controller.selectedCard = card;
                                    if (!card && controller.detailOpen)
                                        controller.closeDetail();
                                }
                                onCardActivated: card => controller.showDetail(card)
                                onRetryRequested: controller.refreshSnapshot()
                                onMergedListRequested: controller.openMergedList()
                            }

                            DetailView {
                                id: detail
                                Layout.fillHeight: true
                                Layout.fillWidth: controller.narrow
                                Layout.preferredWidth: controller.narrow ? -1 : controller.detailDrawerWidth
                                Layout.minimumWidth: controller.narrow ? 0 : controller.detailDrawerWidth
                                Layout.maximumWidth: controller.narrow ? Number.POSITIVE_INFINITY : controller.detailDrawerWidth
                                visible: controller.detailOpen
                                item: controller.detailItem
                                loading: controller.detailLoading
                                errorMessage: controller.detailError
                                onCloseRequested: controller.closeDetail()
                                onRetryRequested: {
                                    if (controller.selectedCard)
                                        controller.showDetail(controller.selectedCard, true);
                                }
                                onOpenItemRequested: (repo, kind, number) => controller.openItem({
                                        "repo": repo,
                                        "kind": kind,
                                        "number": number
                                    })
                            }
                        }
                    }
                }

                Ui.Button {
                    id: disclosure
                    anchors.top: parent.top
                    anchors.right: parent.right
                    anchors.rightMargin: Style.space(14)
                    visible: controller.contentMode === "board" && !controller.authOpen
                    z: 1
                    property real size: Style.space(14)
                    implicitWidth: size
                    implicitHeight: size
                    fontSize: Style.space(10)
                    text: header.controlsExpanded ? "󰅃" : "󰅀"
                    focusable: true
                    onClicked: {
                        header.toggleControls();
                        forceActiveFocus();
                    }
                    Controls.ToolTip {
                        id: disclosureTooltip
                        visible: disclosure.hot
                        text: header.controlsExpanded ? "Hide controls" : "Show controls · " + (controller.activeRepo || "No project") + (header.searchText ? " · Filter: " + header.searchText : "")
                        font.family: Style.font.family
                        font.pixelSize: Style.font.bodySmall
                        contentItem: Text {
                            text: disclosureTooltip.text
                            textFormat: Text.PlainText
                            color: Color.popups.text
                            font: disclosureTooltip.font
                        }
                        background: Rectangle {
                            color: Color.popups.background
                            border.color: Color.popups.border
                            border.width: Style.normalBorderWidth
                        }
                    }
                }
            }
        }
    }

    Component.onCompleted: controller.open()
}

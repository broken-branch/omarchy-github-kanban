import QtQuick
import QtQuick.Layouts
import "../Commons"
import "../Ui" as Ui

FocusScope {
    id: root

    property var repositoryOptions: []
    property string activeRepo: ""
    property string activePath: ""
    property bool refreshing: false
    property string statusText: ""
    property bool controlsExpanded: true
    property alias searchText: searchField.text
    readonly property bool editorActive: controlsExpanded && (searchField.activeFocus || repositoryPicker.popupOpen)
    readonly property bool narrow: width < actionRow.implicitWidth + Style.space(230)

    signal searchDismissed
    signal repositorySelected(string repo)
    signal newWindowRequested(string repo)
    property bool openingNewWindow: false
    signal addRepositoryRequested
    signal removeRepositoryRequested(string repo)
    signal searchTextEdited(string text)
    signal refreshRequested
    signal openProjectRequested(string repo)
    signal accessRequested

    implicitHeight: content.implicitHeight

    function toggleControls() {
        if (controlsExpanded) {
            repositoryPicker.close();
            controlsExpanded = false;
        } else {
            controlsExpanded = true;
        }
    }

    function focusSearch() {
        controlsExpanded = true;
        Qt.callLater(() => searchField.forceActiveFocus());
    }

    function focusAdd() {
        controlsExpanded = true;
        Qt.callLater(() => addButton.forceActiveFocus());
    }

    ColumnLayout {
        id: content

        width: parent.width
        spacing: Style.space(8)

        GridLayout {
            Layout.fillWidth: true
            columns: root.narrow ? 2 : 3
            columnSpacing: Style.space(8)
            rowSpacing: Style.space(8)

            Text {
                textFormat: Text.PlainText
                visible: root.controlsExpanded
                text: "Project"
                color: Color.foreground
                font.family: Style.font.family
                font.pixelSize: Style.font.body
                font.bold: true
            }

            Ui.SearchableDropdown {
                id: repositoryPicker

                visible: root.controlsExpanded
                Layout.fillWidth: true
                value: root.activeRepo
                options: root.repositoryOptions
                placeholderText: "Search projects…"
                triggerLabel: "Choose a repository"
                rowHeight: Math.max(Style.spacing.controlHeight, addButton.implicitHeight)
                onChanged: value => {
                    if (root.openingNewWindow)
                        root.newWindowRequested(value);
                    else
                        root.repositorySelected(value);
                    root.openingNewWindow = false;
                }
                onPopupOpenChanged: {
                    if (!popupOpen)
                        root.openingNewWindow = false;
                }
            }

            RowLayout {
                Layout.columnSpan: root.narrow ? 2 : 1
                spacing: Style.space(8)
                Ui.Button {
                    Layout.fillHeight: true
                    visible: root.controlsExpanded
                    text: "Open in new window"
                    focusable: true
                    onClicked: {
                        repositoryPicker.open();
                        root.openingNewWindow = true;
                    }
                }

                Ui.Button {
                    id: addButton

                    Layout.fillHeight: true
                    visible: root.controlsExpanded
                    text: "Add"
                    focusable: true
                    onClicked: root.addRepositoryRequested()
                }

                Ui.Button {
                    Layout.fillHeight: true
                    visible: root.controlsExpanded
                    text: "Remove"
                    focusable: true
                    enabled: root.activeRepo.length > 0
                    onClicked: root.removeRepositoryRequested(root.activeRepo)
                }
            }
        }

        GridLayout {
            visible: root.controlsExpanded
            Layout.fillWidth: true
            columns: root.narrow ? 1 : 2
            columnSpacing: Style.space(10)
            rowSpacing: Style.space(8)

            Ui.TextField {
                id: searchField

                Layout.fillWidth: true
                placeholderText: "Search number, title, author, or label"
                onTextChanged: root.searchTextEdited(text)
                Keys.onEscapePressed: event => {
                    root.searchDismissed();
                    event.accepted = true;
                }
            }

            RowLayout {
                id: actionRow
                Layout.fillHeight: true
                Layout.fillWidth: root.narrow
                spacing: Style.space(6)

                Ui.Button {
                    text: root.refreshing ? "Refreshing…" : "Refresh"
                    Layout.fillHeight: true
                    focusable: true
                    enabled: !root.refreshing && root.activeRepo.length > 0
                    onClicked: root.refreshRequested()
                }

                Ui.Button {
                    text: "Open folder"
                    Layout.fillHeight: true
                    focusable: true
                    enabled: root.activeRepo.length > 0 && root.activePath.length > 0
                    onClicked: root.openProjectRequested(root.activeRepo)
                }

                Ui.Button {
                    text: "GitHub access"
                    Layout.fillHeight: true
                    focusable: true
                    enabled: root.activeRepo.length > 0
                    onClicked: root.accessRequested()
                }

                Item {
                    Layout.fillWidth: true
                    visible: root.narrow
                }
            }
        }

        RowLayout {
            Layout.fillWidth: true
            visible: root.controlsExpanded && (root.statusText.length > 0 || root.activeRepo.length > 0)
            spacing: Style.space(8)

            Ui.SupportingText {
                text: root.statusText
            }

            Text {
                textFormat: Text.PlainText
                visible: root.activeRepo.length > 0
                text: root.activePath.length > 0 ? root.activePath : "No folder associated"
                color: Color.popups.text
                font.family: Style.font.family
                font.pixelSize: Style.font.bodySmall
                elide: Text.ElideMiddle
                horizontalAlignment: Text.AlignRight
                Layout.maximumWidth: root.narrow ? root.width * 0.46 : root.width * 0.38
            }
        }
    }
}

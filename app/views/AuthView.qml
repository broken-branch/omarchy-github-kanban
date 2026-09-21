import QtQuick
import QtQuick.Controls as Controls
import QtQuick.Layouts
import "../Commons"
import "../Ui" as Ui

FocusScope {
    id: root

    property string owner: ""
    property string mode: "gh"
    property string statusText: ""
    property string errorText: ""
    property string repositoryError: ""
    property bool busy: false

    signal modeRequested(string mode)
    signal tokenPageRequested
    signal storeTokenRequested
    signal ghLoginRequested
    signal retryRequested
    signal closeRequested

    onVisibleChanged: {
        if (visible)
            Qt.callLater(() => root.forceActiveFocus());
    }

    Keys.onEscapePressed: event => {
        root.closeRequested();
        event.accepted = true;
    }

    component AccessOption: Rectangle {
        id: option

        required property bool selected
        required property string title
        default property alias optionContent: optionColumn.data

        Layout.fillWidth: true
        implicitHeight: optionColumn.implicitHeight + Style.space(24)
        radius: Style.cornerRadius
        color: selected ? Style.selectedFillFor(Color.foreground, Color.accent) : Color.popups.background
        border.width: selected ? Math.max(Style.normalBorderWidth, Style.selectedBorderWidth) : Style.normalBorderWidth
        border.color: selected ? Style.selectedBorderFor(Color.foreground, Color.accent) : Color.popups.border

        ColumnLayout {
            id: optionColumn

            anchors.fill: parent
            anchors.margins: Style.space(12)
            spacing: Style.space(8)

            Text {
                textFormat: Text.PlainText
                Layout.fillWidth: true
                text: option.title
                color: Color.foreground
                font.family: Style.font.family
                font.pixelSize: Style.font.body
                font.bold: true
                wrapMode: Text.Wrap
            }
        }
    }

    Rectangle {
        anchors.fill: parent
        color: Color.background
    }

    Flickable {
        id: authScroll

        anchors.fill: parent
        contentHeight: content.implicitHeight
        clip: true
        flickableDirection: Flickable.VerticalFlick

        Controls.ScrollBar.vertical: ThemedScrollBar {
            id: verticalScrollBar
        }

        ColumnLayout {
            id: content

            width: Math.min(parent.width - (verticalScrollBar.visible ? verticalScrollBar.width + Style.space(6) : 0), 760)
            x: (parent.width - (verticalScrollBar.visible ? verticalScrollBar.width + Style.space(6) : 0) - width) / 2
            spacing: Style.space(12)

            RowLayout {
                Layout.fillWidth: true

                Text {
                    textFormat: Text.PlainText
                    Layout.fillWidth: true
                    text: "GitHub access for " + root.owner
                    color: Color.foreground
                    font.family: Style.font.family
                    font.pixelSize: Style.font.title
                    font.bold: true
                    wrapMode: Text.Wrap
                }

                Ui.Button {
                    text: "Close"
                    focusable: true
                    onClicked: root.closeRequested()
                }
            }

            Text {
                textFormat: Text.PlainText
                Layout.fillWidth: true
                text: root.statusText || "Checking GitHub access…"
                color: Color.foreground
                font.family: Style.font.family
                font.pixelSize: Style.font.body
                font.bold: true
                wrapMode: Text.Wrap
            }

            Text {
                textFormat: Text.PlainText
                Layout.fillWidth: true
                visible: root.errorText.length > 0 || root.repositoryError.length > 0
                text: [root.errorText, root.repositoryError].filter(value => value.length > 0).join("\n")
                color: Color.urgent
                font.family: Style.font.family
                font.pixelSize: Style.font.body
                wrapMode: Text.Wrap
            }

            AccessOption {
                selected: root.mode === "selected"
                title: "Selected repositories · Recommended"

                Ui.SupportingText {
                    text: "Create one fine-grained token for " + root.owner + " and choose one or more repositories on GitHub. You can edit that token's selected repositories later. Each owner needs its own token, and an organization may require approval."
                }

                Ui.SupportingText {
                    text: "The GitHub page is prefilled with read access for Issues, Pull requests, and Commit statuses; Metadata read is implicit."
                }

                Flow {
                    Layout.fillWidth: true
                    spacing: Style.space(8)

                    Ui.Button {
                        text: root.mode === "selected" ? "Selected repositories ✓" : "Use selected repositories"
                        focusable: true
                        enabled: !root.busy
                        onClicked: root.modeRequested("selected")
                    }

                    Ui.Button {
                        text: "1. Create token on GitHub"
                        focusable: true
                        enabled: !root.busy && root.mode === "selected"
                        onClicked: root.tokenPageRequested()
                    }

                    Ui.Button {
                        text: "2. Paste token in terminal"
                        focusable: true
                        enabled: !root.busy && root.mode === "selected"
                        onClicked: root.storeTokenRequested()
                    }
                }

                Ui.SupportingText {
                    text: "Paste the token only into the terminal helper, never into this app. Then choose Retry connection."
                }
            }

            AccessOption {
                selected: root.mode === "gh"
                title: "Use current GitHub CLI credentials"

                Ui.SupportingText {
                    text: "Uses the account `gh` is signed in as, or a GH_TOKEN / GITHUB_TOKEN from the environment. Kanban never switches accounts."
                }

                Flow {
                    Layout.fillWidth: true
                    spacing: Style.space(8)

                    Ui.Button {
                        text: root.mode === "gh" ? "GitHub CLI credentials ✓" : "Use GitHub CLI credentials"
                        focusable: true
                        enabled: !root.busy
                        onClicked: root.modeRequested("gh")
                    }

                    Ui.Button {
                        text: "Connect with gh in terminal"
                        focusable: true
                        enabled: !root.busy && root.mode === "gh"
                        onClicked: root.ghLoginRequested()
                    }
                }

                Ui.SupportingText {
                    text: "This explicit login runs gh auth login --web --hostname github.com and can change the global active gh account. It is never launched automatically."
                }
            }

            Ui.Button {
                Layout.alignment: Qt.AlignHCenter
                text: root.busy ? "Checking…" : "Retry connection"
                focusable: true
                enabled: !root.busy
                onClicked: root.retryRequested()
            }
        }
    }
}

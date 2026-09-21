import QtQuick
import QtQuick.Controls as Controls
import QtQuick.Layouts
import "../Commons"
import "../Ui" as Ui

FocusScope {
    id: root

    property bool busy: false
    property string errorMessage: ""
    readonly property string repository: repositoryField.text.trim()
    readonly property string projectPath: pathField.text.trim()
    readonly property bool repositoryLooksValid: /^[A-Za-z0-9_.-]+\/[A-Za-z0-9_.-]+$/.test(repository) && repository.indexOf("..") === -1
    readonly property bool editorActive: repositoryField.activeFocus || pathField.activeFocus

    signal addRequested(string repo, string path)
    signal cancelRequested

    activeFocusOnTab: true

    function submit() {
        if (!repositoryLooksValid || busy)
            return;
        addRequested(repository, projectPath);
    }

    onVisibleChanged: {
        if (visible)
            Qt.callLater(() => repositoryField.forceActiveFocus());
    }

    Keys.onEscapePressed: event => {
        if (!root.busy)
            root.cancelRequested();
        event.accepted = true;
    }

    Rectangle {
        anchors.fill: parent
        color: Color.background
    }

    Flickable {
        id: setupScroll
        anchors.fill: parent
        contentHeight: content.implicitHeight
        clip: true
        flickableDirection: Flickable.VerticalFlick
        Controls.ScrollBar.vertical: ThemedScrollBar {}

        ColumnLayout {
            id: content
            x: (parent.width - width) / 2
            y: Math.max(0, (setupScroll.height - height) / 2)
            width: Math.min(parent.width - Style.space(40), 520)
            spacing: Style.space(12)

            Text {
                textFormat: Text.PlainText
                Layout.fillWidth: true
                text: "Add a project"
                color: Color.foreground
                font.family: Style.font.family
                font.pixelSize: Style.font.title
                font.bold: true
                horizontalAlignment: Text.AlignHCenter
                wrapMode: Text.Wrap
            }

            Text {
                textFormat: Text.PlainText
                Layout.fillWidth: true
                text: "A local folder is optional; it only gives Open folder somewhere to go."
                color: Color.popups.text
                font.family: Style.font.family
                font.pixelSize: Style.font.body
                horizontalAlignment: Text.AlignHCenter
                wrapMode: Text.Wrap
            }

            Text {
                textFormat: Text.PlainText
                Layout.fillWidth: true
                text: "Repository"
                color: Color.foreground
                font.family: Style.font.family
                font.pixelSize: Style.font.bodySmall
                font.bold: true
            }

            Ui.TextField {
                id: repositoryField

                Layout.fillWidth: true
                enabled: !root.busy
                placeholderText: "OWNER/REPO"
            }

            Text {
                textFormat: Text.PlainText
                Layout.fillWidth: true
                visible: root.repository.length > 0 && !root.repositoryLooksValid
                text: "Use OWNER/REPO with letters, numbers, dots, underscores, or hyphens."
                color: Color.urgent
                font.family: Style.font.family
                font.pixelSize: Style.font.bodySmall
                wrapMode: Text.Wrap
            }

            Text {
                textFormat: Text.PlainText
                Layout.fillWidth: true
                text: "Local folder (optional)"
                color: Color.foreground
                font.family: Style.font.family
                font.pixelSize: Style.font.bodySmall
                font.bold: true
            }

            Ui.TextField {
                id: pathField

                Layout.fillWidth: true
                enabled: !root.busy
                placeholderText: "/absolute/path"
            }

            Text {
                textFormat: Text.PlainText
                Layout.fillWidth: true
                visible: root.errorMessage.length > 0
                text: root.errorMessage
                color: Color.urgent
                font.family: Style.font.family
                font.pixelSize: Style.font.body
                horizontalAlignment: Text.AlignHCenter
                wrapMode: Text.Wrap
            }

            Ui.Button {
                Layout.alignment: Qt.AlignHCenter
                text: root.busy ? "Adding…" : "Add project"
                focusable: true
                enabled: root.repositoryLooksValid && !root.busy
                onClicked: root.submit()
            }

            Ui.Button {
                Layout.alignment: Qt.AlignHCenter
                text: "Cancel"
                focusable: true
                enabled: !root.busy
                onClicked: root.cancelRequested()
            }
        }
    }
}

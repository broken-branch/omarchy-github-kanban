import QtQuick
import Quickshell.Io
import qs.Ui as ShellUi
import qs.Commons as ShellCommons
import "app/Commons"

ShellUi.BarWidget {
    id: root
    readonly property var service: bar && bar.shell
        ? bar.shell.serviceFor("io.github.broken-branch.kanban") : null
    property bool opened: false
    readonly property string badgeText: badgeLane === "None" ? "" : service ? service.badgeText : "?"
    readonly property int refreshSeconds: Number(setting("refreshIntervalSec", 300))
    readonly property string badgeLane: String(setting("badgeLane", "Review"))
    implicitWidth: vertical ? barSize : label.implicitWidth + Style.space(16)
    implicitHeight: vertical ? label.implicitHeight + Style.space(16) : barSize

    function configure() {
        if (!service)
            return;
        service.refreshIntervalSec = refreshSeconds;
        service.badgeLane = badgeLane;
    }
    onServiceChanged: configure()
    onRefreshSecondsChanged: configure()
    onBadgeLaneChanged: configure()
    Component.onCompleted: configure()
    Component.onDestruction: {
        if (service && opened)
            service.popupOpen = false;
    }
    function open() {
        opened = !opened;
    }
    function close() {
        opened = false;
    }
    onOpenedChanged: {
        if (service)
            service.popupOpen = opened;
        if (opened)
            list.currentIndex = 0;
    }
    function openProject(repo) {
        if (!service)
            return;
        service.openWindow(repo);
        service.lastRepo = repo;
        close();
    }
    function activate(index) {
        if (!service)
            return;
        if (index < service.projects.length)
            openProject(service.projects[index].repo);
        else {
            service.addProject();
            close();
        }
    }

    Row {
        id: label
        anchors.centerIn: parent
        spacing: Style.space(4)
        Text {
            text: "\uf0db"
            font.family: Style.font.family
            font.pixelSize: ShellCommons.Style.bar.iconFont
            color: root.bar ? root.bar.barForeground : Color.foreground
        }
        Text {
            text: root.badgeText
            visible: text !== ""
            font.family: Style.font.family
            font.pixelSize: Style.font.body
            color: root.bar && root.bar.urgent !== undefined ? root.bar.urgent : Color.token("bar.active", Color.urgent)
        }
    }
    ShellUi.WidgetButton {
        anchors.fill: parent
        bar: root.bar
        labelVisible: false
        hasVisualContent: true
        onPressed: button => {
            if (button === Qt.MiddleButton) {
                if (root.service)
                    root.service.refresh(true);
            } else if (button === Qt.LeftButton)
                root.open();
        }
    }
    ShellUi.KeyboardPanel {
        anchorItem: root
        owner: root
        bar: root.bar
        open: root.opened
        focusTarget: list
        contentWidth: fittedContentWidth(Style.space(580))
        contentHeight: fittedContentHeight(list.contentHeight)
        ListView {
            id: list
            anchors.fill: parent
            clip: true
            model: root.service ? root.service.projects.concat([
                {
                    repo: ""
                }
            ]) : [
                {
                    repo: ""
                }
            ]
            keyNavigationWraps: true
            Keys.onEscapePressed: root.close()
            Keys.onReturnPressed: root.activate(currentIndex)
            Keys.onEnterPressed: root.activate(currentIndex)
            delegate: Rectangle {
                required property var modelData
                required property int index
                readonly property bool selected: list.currentIndex === index
                width: list.width
                height: Math.max(Style.spacing.popupRowHeight, rowText.implicitHeight + Style.space(12))
                color: selected ? Style.selectedFillFor(Color.foreground, Color.accent) : Color.popups.background
                Rectangle {
                    id: selectionMarker
                    visible: parent.selected
                    anchors.left: parent.left
                    height: parent.height
                    width: Math.max(Style.normalBorderWidth, Style.selectedBorderWidth)
                    color: Style.selectedBorderFor(Color.foreground, Color.accent)
                }
                Text {
                    id: rowText
                    anchors.fill: parent
                    anchors.margins: Style.space(6)
                    textFormat: Text.PlainText
                    wrapMode: Text.Wrap
                    font.family: Style.font.family
                    font.pixelSize: Style.font.body
                    color: Color.popups.text
                    text: {
                        if (!modelData.repo)
                            return "Add a project…";
                        var counts = root.service.configAvailable && root.service.counts[modelData.repo];
                        if (!counts)
                            return modelData.repo + " — " + (root.service.retryAts[modelData.repo]
                                ? root.service.errors[modelData.repo] : "unavailable");
                        return modelData.repo + "\n" + ["Ready", "Working", "Review", "Blocked", "Merged"].map(lane => lane + " " + counts[lane.toLowerCase()]).join(" · ");
                    }
                }
                MouseArea {
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onEntered: list.currentIndex = index
                    onClicked: root.activate(index)
                }
            }
        }
    }
    IpcHandler {
        target: "io.github.broken-branch.kanban"
        function open(): void {
            root.open();
        }
        function openProject(repo: string): void {
            root.openProject(repo);
        }
        function closeAll(): void {
            if (root.service)
                root.service.quit();
        }
    }
}

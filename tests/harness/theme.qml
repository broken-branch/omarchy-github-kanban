import QtQuick
import Quickshell
import Quickshell.Io
import "Commons"
import "Ui" as Ui
import "views" as Kanban

ShellRoot {
    id: root

    ThemeSource {}
    FloatingWindow {
        visible: true
        implicitWidth: 500
        implicitHeight: 400
        color: Color.background
        Column {
            id: controls
            Ui.Button {
                id: button
                text: "Refresh"
                focusable: true
            }
            Ui.TextField {
                id: field
                text: "Search"
            }
            Ui.SearchableDropdown {
                id: picker
                value: "Example"
                options: ["Example"]
            }
        }
        Kanban.BoardView {
            id: board
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.top: controls.bottom
            anchors.bottom: parent.bottom
            snapshot: ({
                    items: [
                        {
                            id: "ready",
                            lane: "ready",
                            title: "Ready"
                        },
                        {
                            id: "working",
                            lane: "working",
                            title: "Working"
                        },
                        {
                            id: "review",
                            lane: "review",
                            title: "Review"
                        },
                        {
                            id: "blocked",
                            lane: "blocked",
                            title: "Blocked"
                        },
                        {
                            id: "merged",
                            lane: "merged",
                            title: "Merged"
                        }
                    ],
                    counts: {}
                })
        }
    }
    IpcHandler {
        target: "theme"

        function findNamed(item, name) {
            if (item.objectName === name)
                return item;
            for (let child of item.children) {
                let found = findNamed(child, name);
                if (found)
                    return found;
            }
            return null;
        }

        function state(): string {
            let lanes = ["ready", "working", "review", "blocked", "merged"];
            let laneColors = lanes.map(lane => findNamed(board, "laneHeader-" + lane).color.toString());
            return JSON.stringify({
                available: Color.available,
                foreground: button.foreground.toString(),
                accent: field.accent.toString(),
                background: picker.background.toString(),
                font: button.fontSize,
                family: button.fontFamily,
                focusColor: String(Style.stateColor("focus", Color.foreground, Color.accent)),
                padding: button.horizontalPadding,
                height: button.implicitHeight,
                laneColors: laneColors,
                laneDistinct: new Set(laneColors).size === laneColors.length
            });
        }
        function capture(path: string): void {
            controls.grabToImage(result => result.saveToFile(path));
        }
        function quit(): void {
            Qt.quit();
        }
    }
}

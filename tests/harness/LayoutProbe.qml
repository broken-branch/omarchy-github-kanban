import QtQuick
import QtQuick.Window
import QtTest
import Quickshell.Io
import "Commons"

Item {
    id: root
    required property var captureRoot
    required property var window
    required property var controller
    required property var header
    required property var board
    required property var detail
    required property var disclosure
    required property var setup
    required property var themeStatus

    TestCase {
        id: keyboard
        parent: root.captureRoot
        when: false
    }

    function rect(item) {
        var p = item.mapToItem(window.contentItem, 0, 0);
        return {
            x: p.x,
            y: p.y,
            width: item.width,
            height: item.height
        };
    }

    function controls(item, result) {
        if (!item.visible)
            return;
        if (item.hasOwnProperty("focusable") && item.hasOwnProperty("text") || item.hasOwnProperty("placeholderText") && item.hasOwnProperty("text")) {
            result.push({
                text: item.text || item.placeholderText,
                rect: rect(item),
                implicitWidth: item.implicitWidth,
                implicitHeight: item.implicitHeight
            });
        }
        for (var i = 0; i < item.children.length; ++i)
            controls(item.children[i], result);
        if (item.contentItem && item.children.indexOf(item.contentItem) < 0)
            controls(item.contentItem, result);
    }

    property var fixtureCards: []

    function prepare() {
        controller.activeRepo = "fixture/board";
        controller.configStatus = "ready";
        controller.config = {
            version: 1,
            activeRepo: "fixture/board",
            repositories: [
                {
                    repo: "fixture/board",
                    path: "/projects/fixture"
                }
            ],
            access: {
                fixture: "selected"
            }
        };
        var cards = [];
        var lanes = ["ready", "working", "review", "blocked", "merged"];
        for (var i = 0; i < 20; ++i) {
            var lane = lanes[i % 5];
            var isPullRequest = lane === "review" || lane === "merged";
            cards.push({
                id: "fixture/board#" + (isPullRequest ? "pr:" : "issue:") + (i + 1),
                repo: "fixture/board",
                kind: isPullRequest ? "pr" : "issue",
                number: i + 1,
                title: "Synthetic task " + (i + 1) + (i === 2 ? " with a longer title and unbrokentextforwrapping" : ""),
                lane: lane,
                author: "fixture",
                labels: [],
                assignees: [],
                linkedIssues: [],
                blockedBy: lane === "blocked" ? [
                    {
                        number: 12,
                        state: "open",
                        title: "Synthetic dependency"
                    },
                    {
                        number: 15,
                        state: "closed",
                        title: "Completed dependency"
                    }
                ] : [],
                blockedReason: lane === "blocked" ? "blocked by #12" : "",
                updatedAt: "2026-01-01T00:00:00Z",
                body: "Fixture detail.\n\n".repeat(40),
                checks: [],
                checksAvailable: lane !== "review",
                checkState: lane === "merged" ? "pass" : "none",
                reviewState: lane === "merged" ? "approved" : "none",
                mergeState: "unknown"
            });
        }
        fixtureCards = cards;
        controller.currentSnapshot = {
            repo: "fixture/board",
            items: cards,
            counts: {},
            fetchedAt: "2026-01-01T00:00:00Z"
        };
        controller.detailItem = cards[3];
        controller.authOwner = "fixture";
        controller.authChoicePending = true;
    }

    function find(item, name, result) {
        if (item.objectName === name)
            result.push(item);
        for (var i = 0; i < item.children.length; ++i)
            find(item.children[i], name, result);
    }

    function geometry() {
        var lanes = [], viewport = [], columns = [], cards = [];
        find(board, "boardLane", lanes);
        find(board, "boardCard", cards);
        find(board, "boardViewport", viewport);
        find(board, "boardColumns", columns);
        return {
            cardWidths: cards.filter(card => card.visible).map(card => card.width),
            viewport: viewport[0].width,
            content: columns[0].childrenRect.width,
            lanes: lanes.map(lane => ({
                        title: lane.modelData.title,
                        width: lane.width,
                        minimized: lane.minimized
                    })),
            selected: board.selectedCardId
        };
    }

    function disclosureState() {
        var bounds = rect(disclosure);
        bounds.tooltipText = disclosure.probeTooltipText;
        return bounds;
    }

    IpcHandler {
        target: "layout"
        function configure(width: int, height: int, state: string): void {
            root.captureRoot.Window.window.width = width;
            root.captureRoot.Window.window.height = height;
            root.controller.addingRepository = state === "setup";
            root.controller.authOpen = state === "access";
            root.controller.detailOpen = ["detail", "loading", "error"].indexOf(state) >= 0;
            root.controller.detailItem = state === "loading" || state === "error" ? null : root.controller.currentSnapshot.items[3];
            root.controller.detailLoading = state === "loading";
            root.controller.detailError = state === "error" ? "Fixture detail unavailable" : "";
            root.header.controlsExpanded = state !== "collapsed";
        }
        function invalidConfigReply(): void {
            root.controller.parseReply({
                command: "config",
                context: {},
                stdout: JSON.stringify({
                    version: 1,
                    ok: true,
                    command: "config",
                    data: {
                        config: {}
                    }
                }) + "\n"
            });
        }
        function restoreConfig(): void {
            root.controller.configStatus = "ready";
        }
        function focusSearch(): void {
            root.header.focusSearch();
        }
        function focusDetail(): void {
            root.detail.forceActiveFocus();
        }
        function press(key: int): void {
            keyboard.keyClick(key);
        }
        function scrollSetup(toEnd: bool): void {
            var scroll = root.setup.probeScroll;
            scroll.contentY = toEnd ? Math.max(0, scroll.contentHeight - scroll.height) : 0;
        }
        function population(mode: string): void {
            var cards = root.fixtureCards.filter(card => mode === "full" || card.lane !== "working" && card.lane !== "blocked");
            if (mode === "arrival")
                cards.push(root.fixtureCards[1]);
            root.controller.currentSnapshot = {
                repo: "fixture/board",
                items: cards,
                counts: {},
                fetchedAt: "2026-01-01T00:00:00Z"
            };
        }
        function selectFirst(): void {
            root.board.selectCard("fixture/board#issue:1");
        }
        function move(dx: int, dy: int): void {
            root.board.moveCursor(dx, dy);
        }
        function filter(): void {
            root.header.searchText = "Synthetic";
        }
        function toggle(): void {
            root.header.toggleControls();
        }
        function hot(value: bool): void {
            function visit(item) {
                if (item.hasOwnProperty("hasCursor"))
                    item.hasCursor = value;
                for (var i = 0; i < item.children.length; ++i)
                    visit(item.children[i]);
            }
            visit(root.header);
            if (value)
                root.header.focusSearch();
        }
        function state(): string {
            var controls = [];
            root.controls(root.window.contentItem, controls);
            return JSON.stringify({
                laneGeometry: root.geometry(),
                setupViewport: root.rect(root.setup.probeScroll),
                setupContentHeight: root.setup.probeScroll.contentHeight,
                setupContentY: root.setup.probeScroll.contentY,
                font: Style.font.body,
                foreground: String(Color.foreground),
                configStatus: root.controller.configStatus,
                configError: root.controller.configError,
                available: Color.available,
                themeStatusVisible: root.themeStatus.visible,
                themeStatus: root.themeStatus.text,
                editorActive: root.header.editorActive,
                boardFocus: root.board.activeFocus,
                detailFocus: root.detail.activeFocus,
                nextRequestId: root.controller.nextRequestId,
                minimumDrawerBoardWidth: root.board.minimumDrawerBoardWidth,
                minimumCardWidth: Style.space(94),
                headerVisible: root.header.visible,
                controls: controls,
                disclosure: root.disclosureState(),
                margin: Style.space(14),
                board: root.rect(root.board),
                boardVisible: root.board.visible,
                detail: root.rect(root.detail),
                detailVisible: root.detail.visible,
                drawerWidth: root.controller.detailDrawerWidth,
                search: root.header.searchText,
                repo: root.header.activeRepo
            });
        }
        function capture(path: string): void {
            root.captureRoot.grabToImage(result => result.saveToFile(path), Qt.size(root.window.width, root.window.height));
        }
        function quit(): void {
            Qt.quit();
        }
    }
}

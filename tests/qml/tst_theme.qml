import QtQuick
import QtQuick.Controls as Controls
import QtTest
import "../../app/Commons"
import "../../app/views" as Kanban

TestCase {
    name: "LiveScrollTokens"
    when: windowShown
    width: 200
    height: 200
    visible: true

    Kanban.ThemedScrollBar {
        id: bar
        width: 6
        height: 100
    }

    function cleanup() {
        Color.snapshot = {
            palette: {},
            shell: {},
            available: false
        };
    }

    function test_existing_scrollbar_follows_theme() {
        compare(bar.contentItem.color.toString(), Color.muted.toString());
        Color.snapshot = {
            palette: {
                muted: "#336699"
            },
            shell: {
                "spacing.scale": 2
            },
            available: true
        };
        tryCompare(bar.contentItem, "color", "#336699");

        tryCompare(bar.contentItem, "implicitWidth", 12);
    }

    function test_scrollbar_visibility_follows_content_and_policy() {
        bar.size = 1;
        compare(bar.visible, false);
        bar.size = 0.5;
        compare(bar.visible, true);
        bar.policy = Controls.ScrollBar.AlwaysOff;
        compare(bar.visible, false);
        bar.policy = Controls.ScrollBar.AlwaysOn;
        compare(bar.visible, true);
    }
}

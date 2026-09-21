import QtQuick
import QtTest
import "../../app/views" as Kanban

TestCase {
    name: "PlainGitHubText"
    when: windowShown
    width: 340
    height: 240
    visible: true

    Kanban.CardView {
        id: cardView
        width: 320
        height: 220
        card: ({
                kind: "issue",
                number: 7,
                title: "<b>Example title</b>",
                author: "<i>example-user</i>",
                labels: ["<img src='bad'>"],
                linkedIssues: []
            })
    }

    function findText(item, value) {
        if ("textFormat" in item && item.text === value)
            return item;
        for (var i = 0; i < item.children.length; ++i) {
            var found = findText(item.children[i], value);
            if (found)
                return found;
        }
        return null;
    }

    function test_github_fields_render_markup_literally() {
        var fields = ["<b>Example title</b>", "@<i>example-user</i>", "<img src='bad'>"];
        for (var i = 0; i < fields.length; ++i) {
            var label = findText(cardView, fields[i]);
            verify(label !== null, "Missing card text: " + fields[i]);
            compare(label.textFormat, Text.PlainText);
        }
    }
}

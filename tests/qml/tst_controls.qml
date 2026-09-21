import QtQuick
import QtTest
import "../../app/Commons"
import "../../app/Ui" as Ui

TestCase {
    id: testCase
    name: "AppControls"
    when: windowShown
    width: 600
    height: 500
    visible: true
    Ui.Button {
        id: button
        text: "Refresh"
        focusable: true
    }
    Ui.TextField {
        id: field
        y: 50
        text: "Refresh"
    }
    property string chosenRepo: "One"
    Ui.SearchableDropdown {
        id: picker
        y: 100
        value: testCase.chosenRepo
        onChanged: value => testCase.chosenRepo = value
        options: ["One",
            {
                value: "two",
                label: "Second"
            },
            "Three"]
    }
    Ui.KeyCatcher {
        id: catcher
        y: 160
        width: 100
        height: 30
    }
    SignalSpy {
        id: clicks
        target: button
        signalName: "clicked"
    }
    SignalSpy {
        id: moves
        target: catcher
        signalName: "moveRequested"
    }
    SignalSpy {
        id: quits
        target: catcher
        signalName: "quitRequested"
    }
    SignalSpy {
        id: choices
        target: picker
        signalName: "changed"
    }
    function init() {
        Color.snapshot = {
            palette: {},
            shell: {},
            available: false
        };
        button.enabled = true;
        button.hasCursor = false;
        field.enabled = true;
        catcher.blocked = false;
        chosenRepo = "One";
        picker.close();
        clicks.clear();
        moves.clear();
        quits.clear();
        choices.clear();
    }
    function test_default_geometry_and_reserved_focus() {
        compare(button.implicitHeight, 30);
        compare(field.implicitHeight, 32);
        compare(picker.implicitHeight, 28);
        fuzzyCompare(button.implicitWidth, field.implicitWidth, 1);
        var width = button.implicitWidth;
        button.forceActiveFocus();
        compare(button.implicitWidth, width);
        compare(button.border.width, Style.focusBorderWidth);
        compare(button.color, Style.focusFillFor(Color.foreground, Color.accent));
        keyClick(Qt.Key_Return);
        compare(clicks.count, 1);
    }
    function test_live_mapping_and_large_font() {
        Color.snapshot = {
            palette: {
                foreground: "#123456",
                accent: "#987654"
            },
            shell: {
                "font.base-size": 18,
                "spacing.control-padding-x": 13,
                "controls.focus-color": "accent",
                "popups.background": "#abcdef"
            },
            available: true
        };
        compare(button.foreground.toString(), "#123456");
        compare(picker.background.toString(), "#abcdef");
        compare(button.fontSize, 18);
        compare(button.horizontalPadding, 13);
        verify(button.implicitHeight > 30);
        compare(Style.space(6), 9);
        compare(Style.stateColor("focus", Color.foreground, Color.accent), Color.accent);
        Color.snapshot = {
            palette: {},
            shell: {},
            available: true
        };
        compare(button.fontSize, 12);
        compare(picker.background, Color.background);
    }
    function test_disabled_and_cursor_states() {
        catcher.forceActiveFocus();
        button.hasCursor = true;
        compare(button.color, Style.hoverFillFor(Color.foreground, Color.accent));
        mousePress(button, 5, 5);
        compare(button.color, Style.pressedFillFor(Color.foreground, Color.accent));
        mouseRelease(button, 5, 5);
        clicks.clear();
        button.enabled = false;
        compare(button.textColor, Color.muted);
        compare(button.effectiveForeground, Color.muted);
        compare(button.effectiveAccent, Color.muted);
        compare(button.border.color, Style.normalBorderFor(Color.muted, Color.muted));
        field.enabled = false;
        compare(field.color, Color.muted);
        compare(field.background.border.color, Style.controlBorder(false, false, Color.muted, Color.muted));
        mouseClick(button, 5, 5);
        compare(clicks.count, 0);
    }
    function test_picker_filter_keyboard_and_clear() {
        picker.open();
        tryCompare(picker, "popupOpen", true);
        var search = findChild(picker, "search");
        verify(search !== null);
        search.text = "SECOND";
        compare(picker.filtered.length, 1);
        keyClick(Qt.Key_Down);
        keyClick(Qt.Key_Return);
        compare(picker.value, "two");
        chosenRepo = "Three";
        compare(picker.value, "Three");
        compare(choices.count, 1);
        tryCompare(picker, "popupOpen", false);
        compare(search.text, "");
        picker.open();
        tryCompare(picker, "popupOpen", true);
        search.text = "missing";
        compare(picker.filtered.length, 0);
        keyClick(Qt.Key_Return);
        compare(choices.count, 1);
        keyClick(Qt.Key_Escape);
        tryCompare(picker, "popupOpen", false);
    }
    function test_key_block() {
        catcher.forceActiveFocus();
        keyClick(Qt.Key_Down);
        compare(moves.count, 1);
        catcher.blocked = true;
        keyClick(Qt.Key_Q, Qt.ControlModifier);
        compare(quits.count, 1);
        keyClick(Qt.Key_Down);
        compare(moves.count, 1);
    }
}

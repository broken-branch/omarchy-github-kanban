import QtQuick
import QtQuick.Controls as Controls
import "../Commons"

Item {
    id: root
    property string value: ""
    property var options: []
    property string placeholderText: "Search…"
    property string triggerLabel: ""
    property bool hasCursor: false
    property color foreground: Color.popups.text
    property color background: Color.popups.background
    property color popupBorder: Color.popups.border
    property color accent: Color.accent
    property string fontFamily: Style.font.family
    property int rowHeight: Style.spacing.controlHeight
    property int popupRowHeight: Style.spacing.popupRowHeight
    property int popupMinHeight: Style.spacing.searchablePopupMinHeight
    readonly property bool popupOpen: popup.opened
    readonly property var filtered: options.filter(option => optionLabel(option).toLowerCase().indexOf(search.text.toLowerCase()) >= 0)
    signal changed(string value)
    function optionValue(option) {
        return typeof option === "object" ? String(option.value) : String(option);
    }
    function optionLabel(option) {
        return typeof option === "object" ? String(option.label) : String(option);
    }
    function currentLabel() {
        for (var i = 0; i < options.length; i++)
            if (optionValue(options[i]) === value)
                return optionLabel(options[i]);
        return value;
    }
    function open() {
        if (enabled)
            popup.open();
    }
    function close() {
        popup.close();
    }
    function toggle() {
        popupOpen ? close() : open();
    }
    function choose(index) {
        if (index < 0 || index >= filtered.length)
            return;
        changed(optionValue(filtered[index]));
        close();
    }
    implicitWidth: trigger.implicitWidth
    implicitHeight: trigger.height
    TextMetrics {
        id: metrics
        font.family: root.fontFamily
        font.pixelSize: Style.font.body
        text: root.currentLabel() || root.placeholderText
    }
    Button {
        id: trigger
        width: parent.width
        height: Math.max(root.rowHeight, metrics.height + 2 * Style.reservedBorder)
        text: (root.currentLabel() || root.triggerLabel || root.placeholderText) + "  ▾"
        fontFamily: root.fontFamily
        foreground: root.foreground
        background: root.background
        accent: root.accent
        hasCursor: root.hasCursor
        bordered: true
        focusable: true
        onClicked: root.toggle()
        Keys.onDownPressed: root.open()
    }
    Controls.Popup {
        id: popup
        y: root.height
        width: Math.max(root.width, Style.space(220))
        height: Math.max(root.popupMinHeight, search.implicitHeight + Style.space(60))
        padding: Style.space(6)
        closePolicy: Controls.Popup.CloseOnEscape | Controls.Popup.CloseOnPressOutside
        onOpened: {
            results.currentIndex = -1;
            search.forceActiveFocus();
        }
        onClosed: {
            search.text = "";
            trigger.forceActiveFocus();
        }
        background: Rectangle {
            color: root.background
            border.color: root.popupBorder
            border.width: Style.normalBorderWidth
            radius: Style.cornerRadius
        }
        contentItem: Column {
            spacing: Style.space(4)
            TextField {
                id: search
                objectName: "search"
                width: parent.width
                placeholderText: root.placeholderText
                foreground: root.foreground
                accent: root.accent
                onTextChanged: results.currentIndex = -1
                Keys.onDownPressed: {
                    if (root.filtered.length) {
                        results.currentIndex = 0;
                        results.forceActiveFocus();
                    }
                }
                Keys.onReturnPressed: root.choose(0)
            }
            ListView {
                id: results
                width: parent.width
                height: parent.height - search.height - parent.spacing
                clip: true
                model: root.filtered
                keyNavigationEnabled: true
                Keys.onUpPressed: {
                    if (currentIndex <= 0) {
                        currentIndex = -1;
                        search.forceActiveFocus();
                    } else
                        currentIndex--;
                }
                Keys.onReturnPressed: root.choose(currentIndex)
                Keys.onEnterPressed: root.choose(currentIndex)
                delegate: Button {
                    required property var modelData
                    required property int index
                    width: results.width
                    height: Math.max(root.popupRowHeight, implicitHeight)
                    text: root.optionLabel(modelData)
                    foreground: root.foreground
                    accent: root.accent
                    fontFamily: root.fontFamily
                    hasCursor: results.currentIndex === index
                    onClicked: root.choose(index)
                }
                Text {
                    visible: root.filtered.length === 0
                    text: "No matches"
                    color: root.foreground
                    font.family: root.fontFamily
                    font.pixelSize: Style.font.body
                }
            }
        }
    }
}

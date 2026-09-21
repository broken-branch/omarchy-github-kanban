import QtQuick

Item {
    property bool blocked: false
    signal moveRequested(int dx, int dy)
    signal activateRequested
    signal closeRequested
    signal quitRequested
    signal textKey(string text)
    focus: true
    Keys.onPressed: event => {
        if (event.key === Qt.Key_Q && (event.modifiers & Qt.ControlModifier)) {
            quitRequested();
            event.accepted = true;
            return;
        }
        if (blocked)
            return;
        if (event.key === Qt.Key_Escape)
            closeRequested();
        else if (event.key === Qt.Key_Return || event.key === Qt.Key_Enter || event.key === Qt.Key_Space)
            activateRequested();
        else if (event.key === Qt.Key_Left || event.text === "h")
            moveRequested(-1, 0);
        else if (event.key === Qt.Key_Right || event.text === "l")
            moveRequested(1, 0);
        else if (event.key === Qt.Key_Up || event.text === "k")
            moveRequested(0, -1);
        else if (event.key === Qt.Key_Down || event.text === "j")
            moveRequested(0, 1);
        else if (event.text.length === 1)
            textKey(event.text);
        else
            return;
        event.accepted = true;
    }
}

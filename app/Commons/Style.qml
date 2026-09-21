pragma Singleton
import QtQuick

QtObject {
    id: root
    function token(key, fallback) {
        return Color.token(key, fallback);
    }
    function number(key, fallback) {
        var value = Number(token(key, fallback));
        return isFinite(value) && value >= 0 ? value : fallback;
    }
    readonly property real baseSize: Math.max(1, number("font.base-size", 12))
    readonly property real scale: number("spacing.scale", 1) * (token("spacing.scale-with-font", true) ? baseSize / 12 : 1)
    function space(px) {
        return Math.max(0, Math.round(px * scale));
    }
    function spacingToken(key, fallback) {
        return Math.round(number("spacing." + key, space(fallback)));
    }
    readonly property real cornerRadius: number("controls.corner-radius", 0)
    readonly property QtObject font: QtObject {
        readonly property string family: root.token("font.family", "monospace")
        readonly property int body: Math.max(1, Math.round(root.number("font.body", root.baseSize)))
        readonly property int bodySmall: Math.max(1, Math.round(root.number("font.body-small", root.baseSize * 0.917)))
        readonly property int title: Math.max(1, Math.round(root.number("font.title", root.baseSize * 1.167)))
    }
    readonly property QtObject spacing: QtObject {
        readonly property int controlPaddingX: root.spacingToken("control-padding-x", 10)
        readonly property int controlPaddingY: root.spacingToken("control-padding-y", 6)
        readonly property int inputPaddingY: root.spacingToken("input-padding-y", 7)
        readonly property int controlHeight: root.spacingToken("control-height", 28)
        readonly property int popupRowHeight: root.spacingToken("popup-row-height", 28)
        readonly property int searchablePopupMinHeight: root.spacingToken("searchable-popup-min-height", 220)
    }
    function stateToken(key, fallback) {
        return token("controls." + key, token("style." + key, fallback));
    }
    function stateColor(state, foreground, accent, border) {
        var fallback = (state === "focus" || state === "pressed") ? stateToken("hover-cursor-color", "foreground") : "foreground";
        var value = border ? stateToken(state + "-border", stateToken(state + "-color", fallback)) : stateToken(state + "-color", fallback);
        if (value === "accent")
            return accent;
        if (value === "urgent")
            return Color.urgent;
        if (value === "background")
            return Color.background;
        if (value === "foreground" || value === "text")
            return foreground;
        if (value === "hover" || value === "hover-cursor" || value === "inherit")
            return stateColor("hover-cursor", foreground, accent);
        return value;
    }
    function alpha(color, opacity) {
        return Qt.alpha(color, Math.max(0, Math.min(1, Number(opacity))));
    }
    function normalFillFor(fg, accent) {
        return alpha(stateColor("normal", fg, accent), stateToken("normal-fill-alpha", .04));
    }
    function normalBorderFor(fg, accent) {
        return alpha(stateColor("normal", fg, accent, true), stateToken("normal-border-alpha", .4));
    }
    readonly property int normalBorderWidth: Math.max(0, Math.round(stateToken("normal-border-width", 1)))
    function hoverFillFor(fg, accent) {
        return alpha(stateColor("hover-cursor", fg, accent), stateToken("hover-cursor-fill-alpha", .08));
    }
    function hoverBorderFor(fg, accent) {
        return alpha(stateColor("hover-cursor", fg, accent, true), stateToken("hover-cursor-border-alpha", .25));
    }
    readonly property int hoverBorderWidth: Math.max(0, Math.round(stateToken("hover-cursor-border-width", normalBorderWidth)))
    function selectedStateColor(fg, accent) {
        return stateColor("selected", fg, accent);
    }
    function selectedFillFor(fg, accent) {
        return alpha(selectedStateColor(fg, accent), stateToken("selected-fill-alpha", .18));
    }
    function selectedBorderFor(fg, accent) {
        return alpha(stateColor("selected", fg, accent, true), stateToken("selected-border-alpha", 1));
    }
    readonly property int selectedBorderWidth: Math.max(0, Math.round(stateToken("selected-border-width", 0)))
    function pressedFillFor(fg, accent) {
        return alpha(stateColor("pressed", fg, accent), stateToken("pressed-fill-alpha", .22));
    }
    function focusFillFor(fg, accent) {
        return alpha(stateColor("focus", fg, accent), stateToken("focus-fill-alpha", stateToken("hover-cursor-fill-alpha", .08)));
    }
    function focusBorderFor(fg, accent) {
        return alpha(stateColor("focus", fg, accent, true), stateToken("focus-border-alpha", stateToken("hover-cursor-border-alpha", .25)));
    }
    readonly property int focusBorderWidth: Math.max(0, Math.round(stateToken("focus-border-width", hoverBorderWidth)))
    function selectionFillFor(fg, accent) {
        return alpha(stateColor("selection", fg, accent), stateToken("selection-fill-alpha", .35));
    }
    readonly property int reservedBorder: Math.max(normalBorderWidth, hoverBorderWidth, focusBorderWidth, selectedBorderWidth)
    function controlFill(focused, hot, fg, accent) {
        return focused ? focusFillFor(fg, accent) : hot ? hoverFillFor(fg, accent) : normalFillFor(fg, accent);
    }
    function controlBorder(focused, hot, fg, accent) {
        return focused ? focusBorderFor(fg, accent) : hot ? hoverBorderFor(fg, accent) : normalBorderFor(fg, accent);
    }
    function controlBorderWidth(focused, hot) {
        return focused ? focusBorderWidth : hot ? hoverBorderWidth : normalBorderWidth;
    }
}

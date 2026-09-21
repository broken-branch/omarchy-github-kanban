.pragma library

var laneKeys = ["ready", "working", "review", "blocked", "merged"]
var laneTitles = ["Ready", "Working", "Review", "Blocked", "Merged"]

function text(value) {
    return value === undefined || value === null ? "" : String(value)
}

function cardId(card) {
    return card && card.id ? text(card.id) : ""
}

function matches(card, query) {
    var needle = text(query).trim().toLowerCase()
    if (!needle)
        return true

    var number = text(card.number)
    var fields = [number, "#" + number, text(card.title), text(card.author)]
    var labels = card.labels || []
    for (var i = 0; i < labels.length; ++i)
        fields.push(text(labels[i]))

    return fields.join("\n").toLowerCase().indexOf(needle) !== -1
}

function project(items, query) {
    var columns = []
    var cards = items || []

    for (var laneIndex = 0; laneIndex < laneKeys.length; ++laneIndex) {
        var laneCards = []
        for (var cardIndex = 0; cardIndex < cards.length; ++cardIndex) {
            var card = cards[cardIndex]
            if (card && card.lane === laneKeys[laneIndex] && matches(card, query))
                laneCards.push(card)
        }
        columns.push({
            "key": laneKeys[laneIndex],
            "title": laneTitles[laneIndex],
            "cards": laneCards,
            "count": laneCards.length
        })
    }
    return columns
}

function position(columns, id) {
    for (var columnIndex = 0; columnIndex < columns.length; ++columnIndex) {
        var cards = columns[columnIndex].cards
        for (var rowIndex = 0; rowIndex < cards.length; ++rowIndex) {
            if (cardId(cards[rowIndex]) === id)
                return { "column": columnIndex, "row": rowIndex }
        }
    }
    return null
}

function firstCardId(columns) {
    for (var i = 0; i < columns.length; ++i) {
        if (columns[i].cards.length)
            return cardId(columns[i].cards[0])
    }
    return ""
}

function cardById(columns, id) {
    var found = position(columns, id)
    return found ? columns[found.column].cards[found.row] : null
}

function linkedIssuesText(card) {
    if (!card || card.kind !== "pr" || !card.linkedIssues || !card.linkedIssues.length)
        return ""

    var issues = []
    for (var i = 0; i < card.linkedIssues.length; ++i)
        issues.push("#" + text(card.linkedIssues[i]))
    return "Closes " + issues.join(", ")
}

function emptyState(snapshot, loading, stale, errorMessage, fetchedAtText) {
    var items = snapshot && snapshot.items ? snapshot.items : []
    var hasSourceCards = items.length > 0
    var error = text(errorMessage)
    var hasError = error !== ""
    var visible = !hasSourceCards
    var title = loading ? "Loading board…"
                        : error ? "Board unavailable"
                                : "This repository has no cards"
    var detail = error

    if (stale) {
        if (detail)
            detail += " "
        detail += "Showing the retained snapshot"
        if (fetchedAtText)
            detail += " from " + text(fetchedAtText)
        detail += "."
    }

    return {
        "visible": visible,
        "title": title,
        "detail": detail,
        "hasError": hasError,
        "canRetry": hasError
    }
}

function selectionState(columns, id) {
    if (!id || cardById(columns, id))
        return { "id": id || "", "notice": "" }
    return {
        "id": "",
        "notice": "The selected card is not in the current board view."
    }
}

function move(columns, id, dx, dy) {
    if (!columns || !columns.length)
        return ""

    var current = position(columns, id)
    if (!current)
        return firstCardId(columns)

    if (dy) {
        var rows = columns[current.column].cards
        var nextRow = Math.max(0, Math.min(rows.length - 1, current.row + (dy < 0 ? -1 : 1)))
        return cardId(rows[nextRow])
    }

    if (dx) {
        var step = dx < 0 ? -1 : 1
        for (var nextColumn = current.column + step;
             nextColumn >= 0 && nextColumn < columns.length;
             nextColumn += step) {
            var nextCards = columns[nextColumn].cards
            if (nextCards.length)
                return cardId(nextCards[Math.min(current.row, nextCards.length - 1)])
        }
    }

    return id
}

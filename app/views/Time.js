.pragma library

function local(value) {
    if (!value)
        return ""
    var date = value instanceof Date ? value : new Date(value)
    if (isNaN(date.getTime()))
        return ""
    return Qt.formatDateTime(date, "yyyy-MM-dd HH:mm t")
}

function clock(value) {
    if (!value)
        return ""
    var date = value instanceof Date ? value : new Date(value)
    if (isNaN(date.getTime()))
        return ""
    return Qt.formatDateTime(date, "HH:mm")
}

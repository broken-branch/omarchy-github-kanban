import QtQuick
import QtTest
import "../../app/views/Time.js" as Time

TestCase {
    name: "LocalTime"

    function test_utc_instant_uses_local_zone_and_abbreviation() {
        var instant = new Date("2026-09-19T20:32:00Z");
        var expected = Qt.formatDateTime(instant, "yyyy-MM-dd HH:mm t");
        var actual = Time.local("2026-09-19T20:32:00Z");

        compare(actual, expected);
    }
}

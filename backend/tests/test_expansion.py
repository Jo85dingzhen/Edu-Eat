"""Offline coverage for published meal programs and the UH monthly calendar."""

from datetime import date
from unittest import TestCase
from unittest.mock import patch
from urllib.error import HTTPError, URLError

from backend import campus


DAY = date(2026, 12, 18)


def month(scope="manoa"):
    def entry(number, location, clock="10:30am"):
        path = f"/calendar/{scope}/2026/12/18/{number}.html?et_id=123"
        return (f'<tr><td>{clock}</td><td class="eventTitle">'
                f'<a href="{path}">Workshop {number}</a>{location}</td></tr>')

    return ('<div id="eventListDiv"><table class="eventList">'
            '<tr><td class="daterow"><h3>Friday, December 18</h3></td></tr>'
            + entry(1, "Mānoa Campus, Hamilton Library")
            + entry(2, "Mānoa Campus, RISE Center", "1:30pm")
            + entry(3, "Mānoa Campus, RISE Center", "TBD")
            + entry(4, "Hilo Campus, Hamilton Library")
            + "</table></div>").encode()


class HawaiiTest(TestCase):
    def load(self, responses):
        with patch.object(campus, "get", side_effect=responses):
            return [r for r in campus.SOURCES["UH Mānoa Events"][1](DAY) if r]

    def test_system_month_only_maps_manoa_and_uses_local_times(self):
        with self.assertLogs(level="WARNING"):
            rows = self.load([URLError("timeout"), month("uh"), TimeoutError()])
        self.assertEqual([r["start"] for r in rows], ["2026-12-18T10:30:00-10:00", "2026-12-18T13:30:00-10:00"])
        self.assertTrue(all(not r["food"] and not r["end"] for r in rows))

    def test_partial_timeout_keeps_successful_details_and_stops_repeated_requests(self):
        details = (b"BEGIN:VEVENT\nCLASS:PUBLIC\nDTSTART;TZID=Pacific/Honolulu:20261218T203000Z\n"
                   b"DTEND:20261218T213000Z\nDESCRIPTION:Free coffee.\nEND:VEVENT")
        with self.assertLogs(level="WARNING"):
            rows = self.load([month(), details, TimeoutError()])
        self.assertEqual(len(rows), 2)
        self.assertEqual((rows[0]["food"], rows[0]["end"]), ("Free food", "2026-12-18T11:30:00-10:00"))
        self.assertIsNone(rows[1]["end"])

    def test_restrictions_and_rate_limits_never_use_fallback(self):
        for error in (campus.RestrictedCalendar(), HTTPError("https://www.hawaii.edu", 403, "", {}, None),
                      HTTPError("https://www.hawaii.edu", 429, "", {}, None)):
            for steps in ([error], [month(), error]):
                with self.assertRaises(type(error)):
                    self.load(steps)

    def test_no_canceled_private_or_mismatched_calendar_entries(self):
        details = b"BEGIN:VEVENT\nDTSTART:20261218T203000Z\n%s\nEND:VEVENT"
        self.assertFalse(self.load([month(), details % b"STATUS:CANCELLED", details % b"CLASS:PRIVATE",
                                   details.replace(b"1218", b"1219") % b"CLASS:PUBLIC", details % b"CLASS:PRIVATE"]))


class ExpansionTest(TestCase):
    def test_sunday_programs_in_range_and_withdrawn_when_terms_change(self):
        for source, label, page in [
            ("ISKCON Minnesota", "UMN", 'Free vegetarian feast open to everyone, every Sunday. '
             'Sun 4:00–7:30 pm 4000 Minnehaha Ave, Minneapolis <form id="paypal-donate-form">Gifts paused</form>'),
            ("ISKCON Chicago", "Loyola Chicago", "A sumptuous vegetarian feast every Sunday at 5:00 PM - 8:00 PM "
             "1716 W Lunt Ave. Chicago. Everyone is invited to attend. Cost: free though donations are welcome."),
            ("ISKCON Dallas", "SMU", "Vegetarian dinner. A free dinner served on Sundays from 6:30pm - 8:30pm "
             "either outside or upstairs in the community hall. 5430 Gurley Ave, Dallas"),
        ]:
            with self.subTest(source=source):
                _, load, region = campus.SOURCES[source]
                school = campus.DIRECTORY[campus.REGIONS[region]["campuses"][label]]
                with patch.object(campus, "get", return_value=page.encode()):
                    rows = list(load(DAY))
                self.assertEqual(len(rows), 2)
                for row in rows:
                    self.assertEqual((row["campus"], row["food"]), ("City", "Free food"))
                    self.assertLessEqual(campus.km(school["center"], (row["lat"], row["lng"])), campus.CITY_KM)
                for changed in (page + " Program suspended.", page.lower().replace("free", "paid")):
                    with patch.object(campus, "get", return_value=changed.encode()):
                        self.assertFalse(list(load(DAY)))

    def test_student_calendar_resolves_building_only_for_its_campus(self):
        place = "Bechtel Innovation Design Center Purdue"
        self.assertIsNotNone(campus.locate(place, None, "west-lafayette", "Purdue"))
        self.assertIsNone(campus.locate(place, None, "auburn", "Auburn"))

"""Independent library, sports and New York offer feeds."""

from datetime import date
import unittest
from unittest.mock import patch

from backend import campus, civic, nyc


DAY = date(2026, 12, 18)
SLUG = "/events/sample"
CARD = b"""<a class="events_list-card" href="/events/sample">
    <div class="events_list-category">Food</div>
    <div event-data="start-date">December 18, 2026</div></a>"""
DETAIL = """<div class="event-details_map" data-name="Neighborhood pop-up" data-address="355 Greenwich St"
 data-category="Food" data-lat="40.718965" data-long="-74.010113"></div>
 <div event-data="start-date">December 18, 2026</div>
 <div event-data="end-date">December 19, 2026</div>
 <div event-data="start-time">10:00 AM</div><div event-data="end-time">4:00 PM</div>
 <div event-data="frequency">One-time</div>
 <div class="event_description-rt">{}</div>"""


def offers(message, template=DETAIL):
    fixture = {nyc.FREE_NYC: CARD, "https://www.nycforfree.co" + SLUG: template.format(message).encode()}
    with patch.object(campus, "get", side_effect=fixture.__getitem__):
        return list(campus.SOURCES["NYC for FREE · Food and drink"][1](DAY))


class NewYorkOfferTest(unittest.TestCase):
    def test_explicit_offer_with_daily_limits(self):
        rows = offers("Free sandwiches for the first 30 customers each day.")
        self.assertEqual([r["start"] for r in rows], ["2026-12-18T10:00:00-05:00", "2026-12-19T10:00:00-05:00"])
        self.assertEqual(rows[0]["food"], "Free food")
        self.assertIn("first 30", rows[0]["foodNote"])
        self.assertEqual(rows[0]["campus"], "City")
        self.assertEqual(offers("Free samples both days.")[0]["foods"], ["samples"])
        self.assertEqual(offers("Free matcha both days.")[0]["foods"], ["matcha"])

    def test_rejects_conditional_gifts_hidden_locations_and_ambiguous_hours(self):
        self.assertEqual(campus.food_label("Free latte with any purchase."), "")
        self.assertEqual(campus.food_label("Free pizza when you buy a drink."), "")
        for terms in ("Free entry. Coffee for sale.", "Free pizza with any drink.", "Free samples with purchase.",
                      "Free merch from a bakery.", "Repost for free coffee.", "Free lattes when you order.",
                      "Gluten-free sandwiches.", "Free latte for members only.", "Free food at a private event."):
            with self.subTest(terms=terms):
                self.assertEqual(offers(terms + " Both days."), [])
        self.assertEqual(offers("Free coffee.", DETAIL), [])  # two dates without recurring hours
        self.assertEqual(offers("Free coffee both days.", DETAIL.replace("355 Greenwich St", "TBD")), [])
        self.assertEqual(offers("Free coffee both days.", DETAIL.replace("4:00 PM", "9:00 AM")), [])

    def test_no_external_detail_links_or_cached_signin(self):
        with patch.object(campus, "get", return_value=CARD.replace(SLUG.encode(), b"//example.com/event")) as get:
            self.assertEqual(list(nyc.popups(get, DAY, 14)), [])
            get.assert_called_once_with(nyc.FREE_NYC)
        with patch.object(campus, "get", side_effect=[CARD, campus.RestrictedCalendar()]) as get:
            with self.assertRaises(campus.RestrictedCalendar):
                list(nyc.popups(get, DAY, 14))

    def test_program_checks_the_current_public_schedule(self):
        program = b"Every Saturday, in-person, 5:30-7:50pm at 26 Second Avenue followed by a free vegetarian feast."
        rows = list(nyc.saturday_program(lambda _: program, DAY, 14))
        self.assertEqual([r["start"].day for r in rows], [19, 26])
        self.assertEqual(list(nyc.saturday_program(lambda _: program + b" Program suspended.", DAY, 14)), [])
        with self.assertRaises(ValueError):
            list(nyc.saturday_program(lambda _: program.replace(b"free", b"paid"), DAY, 14))


class IndependentFeedsTest(unittest.TestCase):
    def test_scope_and_known_home_venues(self):
        for region, school, arena, branch in [
            ("hanover", "Dartmouth", "Leede Arena", "Howe Library"),
            ("durham", "Duke", "Cameron Indoor Stadium", "Durham County Library"),
        ]:
            self.assertEqual(campus.SOURCE_CAMPUS[branch], "City")
            self.assertEqual(campus.SOURCES[branch][2], region)
            self.assertEqual(campus.SOURCE_CAMPUS[school + " Athletics"], school)
            self.assertIsNotNone(campus.locate(arena, None, region, school))
            self.assertIsNone(campus.locate("Madison Square Garden", None, region, school))
        self.assertEqual(campus.SOURCE_CAMPUS["Nasher Museum of Art"], "Duke")

    def test_library_stays_in_branch_and_keeps_original_url(self):
        self.assertIsNone(civic.howe_room("Private home"))
        self.assertIsNone(civic.durham_room("Online, Main Library (300 N. Roxboro St)"))
        self.assertIsNotNone(civic.durham_room("Meeting room, Main Library (300 N. Roxboro St)"))
        feed = b"""BEGIN:VCALENDAR
VERSION:2.0
BEGIN:VEVENT
DTSTART:20261218T150000Z
DTEND:20261218T160000Z
SUMMARY:Study group
LOCATION:Mayer Room
URL:https://thehowe.libcal.com/event/12345
END:VEVENT
END:VCALENDAR"""
        with patch.object(campus, "get", return_value=feed):
            row, = campus.SOURCES["Howe Library"][1](DAY)
            self.assertEqual(row["venue"], "Howe Library, Mayer Room")
            self.assertEqual(row["url"], "https://thehowe.libcal.com/event/12345")

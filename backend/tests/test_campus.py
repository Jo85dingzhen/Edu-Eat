"""Offline checks for the Pittsburgh map. Run from the root with unittest discover."""

import json
import unittest
from datetime import datetime, timedelta
from unittest.mock import patch

from backend import campus
from backend.map_app import CalendarCache


class CampusTest(unittest.TestCase):
    def test_food_is_distinct_from_free_entry(self):
        for title in [
            "Free admission and a lecture",
            "Free food will not be provided",
            "Lunch and Learn",
            "Coffee available for purchase",
            "Free tickets, bring your own lunch",
            "Free pizza with museum admission",
            "Gluten-free snacks",
            "Snacks will not be provided",
            "Lunch will be provided. Registration $10.",
            "No complimentary meals",
            "Free food? Not included.",
        ]:
            self.assertEqual(campus.food_label(title), "", title)
        self.assertEqual(
            campus.food_label("Complimentary light refreshments."), "Free food"
        )
        self.assertEqual(campus.food_label("Join us for free pizza!"), "Free food")
        self.assertEqual(campus.food_label("Lunch will be provided."), "Food provided")
        self.assertEqual(
            campus.food_label("Guests receive a delicious holiday meal."),
            "Food provided",
        )

    def test_named_foods_diets_and_dietary_free(self):
        self.assertEqual(campus.food_label("Free pizza, gluten-free and vegan options."), "Free food")
        self.assertEqual(campus.food_label("Free boba for members!"), "Free food")
        self.assertEqual(campus.menu("Study break", "Free pizza and cookies. Vegan and halal options."),
                         (["pizza", "cookies"], ["Vegan", "Halal"]))
        # Foods are read only from sentences that offer food.
        self.assertEqual(campus.menu("Club meeting", "Free coffee. We will discuss pizza history."),
                         (["coffee"], []))
        self.assertEqual(campus.menu("Social", "Enjoy hot chocolate and free chocolates!")[0], ["candy", "coffee"])
        self.assertEqual(campus.menu("Talk", "Lunch will be provided.")[0], ["meal"])
        self.assertEqual(campus.menu("Pizza night", "Free pizza and dinner.")[0], ["pizza"])
        row = campus.event("CMU", "Social", "Wean Hall", None, datetime(2027, 1, 4, 12), None,
                           "https://example.org", "Free tacos and drinks.")
        self.assertEqual((row["foods"], row["diets"], row["host"]), (["tacos", "drinks"], [], ""))
        plain = campus.event("CMU", "Lecture on pizza", "Wean Hall", None, datetime(2027, 1, 4, 12), None,
                             "https://example.org")
        self.assertEqual((plain["food"], plain["foods"]), ("", []))

    def test_whole_campus_is_not_a_venue(self):
        center = (40.4443, -79.9532)
        for label in ("Pitt", "University of Pittsburgh", "Campus", "Pittsburgh"):
            self.assertIsNone(campus.locate(label, center, "pittsburgh", "Pitt"), label)
        self.assertEqual(campus.locate("Cathedral of Learning", center, "pittsburgh", "Pitt"), center)

    def test_longest_venue_name_wins(self):
        from backend import universities
        rooms = {"hanes": (35.910788, -79.051307), "hanes art center": (35.912401, -79.054391)}
        with patch.dict(universities.VENUES, {"Test U": rooms}):
            self.assertEqual(universities.venue("Test U", "Hanes ART Center Rm 222"), rooms["hanes art center"])
            self.assertEqual(universities.venue("Test U", "Hanes Hall 120"), rooms["hanes"])
            self.assertIsNone(universities.venue("Test U", "Hanesbrands office"))

    def test_locations_and_urls(self):
        self.assertIsNone(
            campus.locate("Sign in to download the location", (40.44, -79.95))
        )
        self.assertIsNone(campus.locate("Unknown hall", None))
        self.assertIsNone(campus.locate("Hunt Library", (37, -122)))
        self.assertEqual(
            campus.locate("Hunt Library, floor 2", None), campus.VENUES["hunt library"]
        )
        self.assertFalse(campus.url("javascript:alert(1)"))

    def test_regions_and_interests(self):
        nyu = (40.7295, -73.9973)
        self.assertEqual(campus.locate("Bobst Library", nyu, "new-york"), nyu)
        self.assertIsNone(campus.locate("Bobst Library", nyu, "boston"))
        self.assertIsNone(campus.locate("Hunt Library", None, "new-york"))
        self.assertEqual(
            campus.interests("Career Fair & Networking Reception"),
            ["Networking", "Career"],
        )
        self.assertEqual(
            campus.interests("Dissertation Defense", "A reception follows."), ["Talks"]
        )
        self.assertEqual(
            campus.interests("Lecture", "Network with recruiters after."),
            ["Networking", "Career", "Talks"],
        )
        for source in campus.SOURCES.values():
            self.assertIn(source[2], campus.REGIONS)

    def test_truncated_feed(self):
        cut = b"BEGIN:VCALENDAR\r\nBEGIN:VEVENT\r\nSUMMARY:A\r\nEND:VEVENT\r\nBEGIN:VEVENT\r\nSUMM"
        fixed = campus.complete(cut)
        self.assertTrue(fixed.endswith(b"END:VEVENT\r\nEND:VCALENDAR\r\n"))
        self.assertEqual(campus.complete(fixed), fixed)

    def test_ics(self):
        ics = b"""BEGIN:VCALENDAR
VERSION:2.0
BEGIN:VEVENT
DTSTART:20270110T170000Z
DTEND:20270110T180000Z
SUMMARY:Workshop
LOCATION:Wean Hall
URL:https://events.cmu.edu/1
DESCRIPTION:Lunch will be provided.
END:VEVENT
BEGIN:VEVENT
DTSTART;VALUE=DATE:20270110
SUMMARY:Open house
LOCATION:Campus gallery
GEO:40.441;-79.942
URL:https://events.cmu.edu/2
END:VEVENT
BEGIN:VEVENT
DTSTART:20270110T190000Z
STATUS:CANCELLED
SUMMARY:Free pizza
LOCATION:Hunt Library
URL:https://events.cmu.edu/3
END:VEVENT
END:VCALENDAR"""
        with patch.object(campus, "get", return_value=ics):
            a, b = list(
                campus.calendar_events("calendar", "CMU", datetime(2027, 1, 10).date())
            )
        self.assertEqual(a["start"], "2027-01-10T12:00:00-05:00")
        self.assertEqual(a["foodNote"], "Lunch will be provided.")
        self.assertTrue(b["allDay"])
        self.assertEqual(b["end"], "2027-01-11T00:00:00-05:00")

    def test_pitt_pages_and_private_filter(self):
        e = {
            "title": "Meetup",
            "status": "live",
            "location_name": "William Pitt Union",
            "localist_url": "https://calendar.pitt.edu/event/example",
            "event_instances": [
                {"event_instance": {"start": "2027-01-10T08:00:00-05:00"}}
            ],
        }
        pages = [
            {"events": [{"event": dict(e, private=True)}], "page": {"next_page": 2}},
            {"events": [{"event": e}], "page": {}},
        ]
        with patch.object(campus, "get", side_effect=[json.dumps(p) for p in pages]):
            self.assertEqual(len(list(campus.pitt())), 1)

    def test_expiry_and_source_failures(self):
        now = datetime.now(campus.ET)

        def row(day):
            return campus.event(
                "CMU",
                "Lecture",
                "Wean Hall",
                None,
                day,
                day + timedelta(hours=1),
                "https://events.cmu.edu/",
            )

        live = row(now)
        cache = CalendarCache(
            {
                "cmu": (
                    "home",
                    lambda _: [
                        live,
                        live,
                        row(now - timedelta(days=1)),
                        row(now + timedelta(days=15)),
                    ],
                )
            }
        )
        cache.load("cmu", now.date())
        self.assertEqual(len(cache.snapshot(now)["events"]), 1)
        cache.sources["cmu"] = ("home", lambda _: 1 / 0)
        with self.assertLogs("uvicorn.error", level="ERROR"):
            cache.load("cmu", now.date())
        self.assertTrue(cache.snapshot(now)["sources"][0]["error"])
        self.assertEqual(len(cache.snapshot(now)["events"]), 1)
        self.assertFalse(cache.snapshot(now + timedelta(hours=1))["events"])
        cache.state["cmu"]["updated"] = now - timedelta(hours=25)
        self.assertFalse(cache.snapshot(now)["events"])

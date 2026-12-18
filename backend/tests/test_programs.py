"""Public organizer schedules, campus food tags and the Pittsburgh holiday break."""

import json
import unittest
from datetime import date
from unittest.mock import patch

from backend import campus, programs


DAY = date(2026, 12, 18)


def load(name, pages, day=DAY):
    with patch.object(campus, "get", side_effect=pages.__getitem__):
        return [row for row in campus.SOURCES[name][1](day) if row]


class PublicPrograms(unittest.TestCase):
    def test_hillel_only_during_checked_teaching_weeks(self):
        page = (b"Every Friday night during the school year. All Shabbat meals are no fee for our students. "
                b"Shabbat Dinner | 6:30 PM. 4607 Forbes Avenue")
        name = "Hillel JUC · Student dinners"
        self.assertFalse(load(name, {}))  # winter break
        self.assertFalse(load(name, {}, date(2027, 5, 1)))
        rows = load(name, {programs.HILLEL: page}, date(2027, 3, 5))
        self.assertEqual([r["start"] for r in rows], ["2027-03-05T18:30:00-05:00"])
        self.assertEqual((rows[0]["campus"], rows[0]["food"]), ("City", "Free food"))
        self.assertFalse(load(name, {programs.HILLEL: page + b" Dinner cancelled."}, date(2027, 1, 11)))

    def test_confirm_program_time_cost_and_address_independently(self):
        pages = {
            programs.BOSTON: (b"Sunday Feast Program starts at 4:00 P.M. 7:00 Prasadam Feast (Dinner) "
                              b"Wednesday Feast Program starts at 6:15 P.M. 7:45 - Prasadam Feast (Dinner)"),
            programs.BOSTON_MEALS: (b"We distribute free food (prasadam) after temple services on Sunday, "
                                    b"Saturday and Wednesday. Vegetarian meal."),
            programs.BOSTON_ADDRESS: b"72 Commonwealth Ave. Boston",
        }
        rows = load("ISKCON Boston", pages)
        self.assertEqual(len(rows), 4)
        self.assertEqual({r["start"][11:16] for r in rows}, {"16:00", "18:15"})
        self.assertTrue(all(r["food"] == "Free food" and "Vegetarian" in r["diets"] for r in rows))
        for key in pages:
            self.assertFalse(load("ISKCON Boston", {**pages, key: b"Free entry. Dinner available."}))

    def test_berkeley_local_clock_and_pauses(self):
        page = (b"Every Sunday. Free vegetarian feast served to all attendees. "
                b"4:30 pm - 8:30 pm 2334 Stuart St, Berkeley")
        rows = load("ISKCON Berkeley", {programs.BERKELEY: page})
        self.assertEqual([r["start"] for r in rows], ["2026-12-20T16:30:00-08:00", "2026-12-27T16:30:00-08:00"])
        self.assertFalse(load("ISKCON Berkeley", {programs.BERKELEY: page + b" Program suspended."}))

    def test_cmu_no_guessed_year_time_or_free_price(self):
        card = b"""<div class="boxes"><div><p>Hot Chocolate and Junk Bingo</p>
            <p>Friday, Dec. 25, 6:30 p.m.<br>Morewood Gardens Lounge</p>
            <p>Enjoy hot chocolate!</p></div></div>"""
        name = "CMU Residential Education"
        row, = load(name, {programs.CMU_BREAK: card})
        self.assertEqual((row["campus"], row["food"], row["start"]),
                         ("CMU", "Food provided", "2026-12-25T18:30:00-05:00"))
        for old, new in [(b"Friday", b"Tuesday"), (b"6:30 p.m.", b"Time TBD"),
                         (b"Enjoy", b"Cancelled. Enjoy"), (b"Morewood Gardens Lounge", b"Private")]:
            self.assertFalse(load(name, {programs.CMU_BREAK: card.replace(old, new)}))
        self.assertFalse(load(name, {}, date(2027, 12, 18)))

    def test_pitt_correction_requires_live_instance_and_original_venue(self):
        instance = dict(start="2026-12-25T10:30:00-05:00", end="2026-12-25T14:30:00-05:00")
        event = dict(status="live", title="2026 Christmas Day at Pitt", location_name="Litchfield Towers",
                     room_number="The Eatery", geo=dict(latitude=40.443, longitude=-79.95),
                     localist_url="https://calendar.pitt.edu/event/2026-christmas-day-at-pitt",
                     description_text="Guests receive a holiday meal. Dec. 25, 2025",
                     event_instances=[dict(event_instance=instance)])

        def listings():
            data = json.dumps(dict(events=[dict(event=event)])).encode()
            with patch.object(campus, "get", return_value=data):
                return list(campus.pitt())

        row, = listings()
        self.assertEqual(row["food"], "Free food")
        self.assertIn("pittwire.pitt.edu", row["url"])
        self.assertNotIn("2025", row["summary"])
        event["room_number"] = "Another room"
        self.assertEqual(listings()[0]["food"], "Food provided")
        event.update(description_text="Talk", tags=["Free", "Food"])
        self.assertEqual(listings()[0]["food"], "")
        event["tags"] = ["Free Food"]
        self.assertEqual(listings()[0]["food"], "Free food")
        instance["canceled"] = True
        self.assertFalse(listings())

    def test_calendar_category_requires_explicit_offer_without_contradiction(self):
        raw = b"""BEGIN:VCALENDAR
VERSION:2.0
BEGIN:VEVENT
SUMMARY:Club meeting
LOCATION:Wean Hall
CATEGORIES:Social,Free Food
DTSTART:20261220T200000Z
URL:https://events.cmu.edu/event/test
END:VEVENT
END:VCALENDAR"""
        for listing, expected in [(raw, "Free food"), (raw.replace(b"Free Food", b"Free,Food"), ""),
                                  (raw.replace(b"Club meeting", b"Pizza for sale"), "")]:
            with patch.object(campus, "get", return_value=listing):
                row, = campus.SOURCES["CMU Events"][1](DAY)
            self.assertEqual(row["food"], expected)
        for phrase in ("Free hot holiday meal", "Complimentary community dinner", "Lunch provided at no charge"):
            self.assertEqual(campus.food_label(phrase), "Free food")
        self.assertEqual(campus.food_label("No free hot holiday meal"), "")
        self.assertEqual(campus.food_label("Free community dinner with any purchase"), "")

    def test_library_food_events_only_within_radius(self):
        entry = dict(status="publish", title="Reading party", description="Free refreshments.",
                     venue=dict(venue="CLP Main", geo_lat=40.443, geo_lng=-79.95),
                     utc_start_date="2026-12-19 18:00:00", url="https://carnegielibrary.org/event/test/")
        data = json.dumps(dict(events=[entry, dict(entry, description="Free admission"),
                                       dict(entry, venue=dict(entry["venue"], geo_lat=41))])).encode()
        with patch.object(campus, "get", return_value=data):
            row, = campus.SOURCES["Carnegie Library of Pittsburgh · Food events"][1](DAY)
        self.assertEqual((row["campus"], row["food"], row["foods"]), ("City", "Free food", ["refreshments"]))

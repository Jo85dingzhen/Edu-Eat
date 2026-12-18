"""Offline fixtures for NYC calendars and the Pages release gate."""

import unittest
from datetime import date, datetime, timedelta
from unittest.mock import patch

from backend import build_static, campus, map_app, nyc


class NewYorkTest(unittest.TestCase):
    def test_barnard_dates_and_school_specific_rooms(self):
        html = """<div class="e-loop-item type-event">
        <span class="event-date">February 4, 2027 • 6:00 pm</span>
        <p class="elementor-heading-title">Sulzberger Parlor, Barnard Hall</p>
        <h2><a href="/event/talk/">Talk</a></h2></div>""".encode()
        with patch.object(campus, "get", return_value=html):
            load = campus.SOURCES["Barnard Center for Research on Women"][1]
            row, = load(date(2027, 2, 4))
            self.assertEqual(row["start"], "2027-02-04T18:00:00-05:00")
            self.assertEqual(row["url"], "https://bcrw.barnard.edu/event/talk/")
            self.assertEqual(list(load(date(2027, 1, 21))), [])
        self.assertIsNone(nyc.locate("Columbia", "Diana Event Oval"))
        self.assertTrue(nyc.locate("BMCC", "Fiterman Hall F-307"))
        self.assertTrue(nyc.locate("Columbia", "Schiller Court at Levien Gymnasium"))
        self.assertIsNone(campus.locate("Zoom", None, "new-york", "BMCC"))

    def test_only_off_campus_arts_under_city(self):
        html = """<div class="featured-event-listing">
        <span class="featured-event-listing__event-type">Off-Campus Arts Event</span>
        <span class="featured-event-listing__date">December 20, 2026 | 1:00 pm</span>
        <span class="featured-event-listing__location">El Museo del Barrio</span>
        <h3><a href="/event/1/">Art</a></h3></div>"""
        with patch.object(campus, "get", return_value=(html + html.replace("Off-", "On-")).encode()):
            row, = campus.SOURCES["Columbia Arts · Off Campus"][1](date(2026, 12, 18))
            self.assertEqual((row["campus"], row["food"]), ("City", ""))
        with self.assertRaises(ValueError):
            list(nyc.arts(lambda _: b"<html>Unexpected page</html>", date.today(), 14))

    def test_fit_closures_and_hours(self):
        exhibits = """<main><div class="excard-long__details"><h2>Design</h2>
          <span class="date">December 16, 2026 – January 3, 2027</span>
          <span class="location">Goodman Lobby</span></div></main>"""
        hours = """<main>Wednesday–Friday, Noon–8pm Saturday–Sunday, 10 am–5 pm
          <span class="headline">Closed on 12/24/2026.</span></main>"""
        pages = {nyc.FIT: exhibits.encode(), nyc.VISIT: hours.encode()}
        rows = list(nyc.exhibitions(pages.__getitem__, date(2026, 12, 23), 7))
        self.assertEqual([(r["start"].day, r["start"].hour, r["end"].hour) for r in rows],
                         [(23, 12, 20), (26, 10, 17), (27, 10, 17)])
        pages[nyc.VISIT] = b"<main>Closed until further notice</main>"
        with self.assertRaises(ValueError):
            list(nyc.exhibitions(pages.__getitem__, date.today(), 14))

    def test_nyu_offer_and_long_syndicated_listings(self):
        now = datetime(2026, 12, 18, 8, tzinfo=campus.ET)
        link = "https://engage.nyu.edu/event/123"
        e = campus.event("NYU", "Study break", "2 MTC", None, now + timedelta(hours=1), None,
                         link, ("Relax, " * 25) + "there will be free boba!", region="new-york")
        self.assertIn("free boba", e["foodNote"])
        cache = map_app.CalendarCache({n: campus.SOURCES[n] for n in ("NYU Events", "NYU Engage")})
        copies = [dict(e, id=str(n), allDay=True, start=(now + timedelta(days=n)).isoformat())
                  for n in range(1, 6)]
        cache.state["NYU Events"].update(updated=now, events=copies + [e])
        cache.state["NYU Engage"].update(updated=now)
        self.assertEqual(cache.snapshot(now, "new-york")["events"], [e])


class PublishTest(unittest.TestCase):
    def test_release_threshold_and_empty_snapshot(self):
        now = datetime(2026, 12, 18, 8, tzinfo=campus.ET)
        cache = map_app.CalendarCache({str(i): None for i in range(5)})
        index = [dict(id="test", count=5)]
        with patch("builtins.print"):
            cache.state["0"]["error"] = True
            report = build_static.quality_report(index, cache, now)
            self.assertTrue(report["ready"])
            self.assertEqual(report["built"], "2026-12-18T13:00:00Z")
            self.assertEqual(report["failed"], ["0"])
            cache.state["1"]["error"] = True
            self.assertFalse(build_static.quality_report(index, cache, now)["ready"])
            cache.state["1"]["error"] = False
            index[0]["count"] = 0
            self.assertFalse(build_static.quality_report(index, cache, now)["ready"])

"""Offline integration tests for the public directory, calendars and static site."""

import asyncio
import json
import re
import tempfile
import unittest
from datetime import date, datetime, timedelta
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError

from fastapi import HTTPException

from backend import build_static, campus, civic, map_app, nyc, universities
from backend.assets import PUBLIC_FILES, WEB
from backend.regions import DIRECTORY, REGIONS, zone


def sample(campus_id="NYU", start="2027-01-04T15:00:00-05:00", link="https://events.nyu.edu/event/1"):
    when = datetime.fromisoformat(start)
    return campus.event(campus_id, "Guest lecture", "Kimmel", None, when, when + timedelta(hours=1),
                        link, region="new-york")


def snapshot_cache(source, region, events, stamp):
    cache = map_app.CalendarCache({source: ("https://example.org/", lambda _: [], region)})
    cache.state[source].update(events=events, updated=stamp)
    return cache


class DirectoryTest(unittest.TestCase):
    def test_public_directory(self):
        self.assertGreater(len(DIRECTORY), 3500)
        self.assertEqual(len({r["state"] for r in DIRECTORY.values()}), 51)
        for uid, school in DIRECTORY.items():
            self.assertEqual(set(school), {"id", "name", "center", "city", "state", "zip", "aliases", "host", "size"})
            self.assertEqual(uid, school["id"])
            self.assertRegex(school["zip"], r"^\d{5}$")
            self.assertTrue(18 < school["center"][0] < 72)
            self.assertTrue(-180 < school["center"][1] < -65)
            if school["host"]:
                self.assertRegex(school["host"], r"^[a-z0-9.-]+\.[a-z]{2,}$")

    def test_pittsburgh_and_ny(self):
        self.assertEqual(REGIONS["pittsburgh"]["campuses"], {"Pitt": 215293, "CMU": 211440})
        areas = json.loads((WEB / "areas.json").read_text())
        for uid in (215293, 211440, 193900, 190150):
            self.assertIn(str(uid), areas)
            for polygon in areas[str(uid)]:
                for ring in polygon:
                    self.assertEqual(ring[0], ring[-1])
                    self.assertGreaterEqual(len(ring), 4)
        self.assertNotEqual(areas["215293"], areas["211440"])
        self.assertTrue({"Columbia", "NYU", "Barnard", "FIT", "Hunter"} <= set(REGIONS["new-york"]["schools"]))

    def test_sources_and_index_stay_in_sync(self):
        regions = map_app.regions()
        self.assertEqual(set(campus.SOURCES), set(campus.SOURCE_CAMPUS))
        self.assertEqual(len({r["id"] for r in regions}), len(regions))
        for area in regions:
            key = area["id"]
            self.assertRegex(key, "^[a-z0-9-]+$")
            self.assertEqual(area["schools"], list(area["campuses"]))
            self.assertNotIn("City", area["campuses"])
            calendar_labels = {campus.SOURCE_CAMPUS[n] for n, source in campus.SOURCES.items() if source[2] == key}
            self.assertEqual(set(area["schools"]), calendar_labels - {"City"})
            self.assertEqual(bool(area["cityRadiusKm"]), "City" in calendar_labels)
            for uid in area["campuses"].values():
                self.assertIn(uid, DIRECTORY)
                self.assertEqual(area["state"], DIRECTORY[uid]["state"])
            self.assertEqual(area["timezone"], str(zone(key)))

    def test_school_scoped_buildings(self):
        self.assertEqual(campus.locate("Bobst Library, 2nd floor", None, "new-york", "NYU"),
                         nyc.VENUES["NYU"]["bobst library"])
        self.assertIsNone(campus.locate("Bobst Library", None, "new-york", "Columbia"))
        self.assertIsNone(campus.locate("Duke Chapel", None, "durham", "UNC"))
        self.assertEqual(campus.locate("Duke Chapel", None, "durham", "Duke"),
                         universities.VENUES["Duke"]["duke chapel"])
        self.assertIsNone(campus.locate("Campus", (38.65, 90.31), "st-louis", "WashU"))
        self.assertIsNone(campus.locate("Somewhere", (float("nan"), 3), "new-york", "City"))

    def test_published_venue_table(self):
        from backend.regions import FEEDS

        metro = {label: region for region, _, label, *_ in FEEDS}
        table = json.loads((Path(universities.__file__).with_name("venues.json")).read_text(encoding="utf-8"))
        self.assertGreater(sum(map(len, table.values())), 500)
        for school, rooms in table.items():
            self.assertIn(school, metro)
            for name, (lat, lng, source) in rooms.items():
                with self.subTest(school=school, name=name):
                    self.assertEqual(name, re.sub(r"[^\w]+", " ", name.casefold()).strip())
                    self.assertRegex(source, r"^https://[^/\s]+\.[a-z]{2,}/")
                    self.assertTrue(-90 <= lat <= 90 and -180 <= lng <= 180)
                    # Each key resolves to its own point through the real lookup, inside the region.
                    self.assertEqual(campus.locate(f"{name} room 101", None, metro[school], school),
                                     universities.VENUES[school][name])
        # A guard key keeps the East Campus union apart from the City Campus union.
        self.assertEqual(universities.venue("UNL", "Nebraska Union - East Campus"),
                         universities.VENUES["UNL"]["nebraska east union"])
        self.assertNotEqual(universities.venue("UNL", "Nebraska Union"),
                            universities.VENUES["UNL"]["nebraska east union"])

    def test_public_city_locations_need_a_nearby_school(self):
        # Downtown is outside the Pittsburgh campus box, but inside the city radius.
        point = (40.4483755, -80.0024907)
        self.assertIsNone(campus.locate("Other venue", point, "pittsburgh", "Pitt"))
        self.assertEqual(campus.locate("The Andy Warhol Museum", None, "pittsburgh", "City"), point)
        self.assertIsNone(campus.locate("Too far", (40.2, -79.9), "pittsburgh", "City"))
        self.assertIsNotNone(campus.locate("Near Stanford", DIRECTORY[243744]["center"], "bay-area", "City"))
        self.assertIsNone(campus.locate("Middle of bay", (37.63, -122.21), "bay-area", "City"))


class CalendarTest(unittest.TestCase):
    def test_zone_date_boundaries_and_dst(self):
        eastern = datetime.fromisoformat("2027-01-05T00:30:00-05:00")
        self.assertEqual(campus.local(eastern, "los-angeles").isoformat(), "2027-01-04T21:30:00-08:00")
        self.assertEqual(campus.local(date(2027, 7, 4), "chicago").isoformat(), "2027-07-04T00:00:00-05:00")
        row = campus.event("USC", "Festival", "Quad", DIRECTORY[123961]["center"],
                           date(2027, 3, 14), None, "https://usc.edu/1", all_day=True, region="los-angeles")
        self.assertEqual(row["start"], "2027-03-14T00:00:00-08:00")
        self.assertEqual(row["end"], "2027-03-15T00:00:00-07:00")
        cache = snapshot_cache("USC Events", "los-angeles", [], eastern)
        snap = cache.snapshot(eastern, "los-angeles")
        self.assertEqual(snap["today"], date(2027, 1, 4))
        self.assertEqual(snap["last"], date(2027, 1, 17))

    def test_end_exclusive_and_fourteen_local_dates(self):
        now = datetime.fromisoformat("2027-01-04T16:00:00-05:00")
        events = [sample(), sample(start="2027-01-17T23:55:00-05:00"),
                  sample(start="2027-01-18T00:00:00-05:00")]
        cache = snapshot_cache("NYU Events", "new-york", events, now)
        self.assertEqual(cache.snapshot(now, "new-york")["events"], [events[1]])

    def test_copy_removal_does_not_erase_other_sessions(self):
        now = datetime.fromisoformat("2027-01-04T12:00:00-05:00")
        first, second = sample(), sample(start="2027-01-04T18:00:00-05:00")
        daily = dict(first, id="a" * 16, allDay=True, start="2027-01-04T00:00:00-05:00", end="2027-01-05T00:00:00-05:00")
        cache = map_app.CalendarCache({name: ("https://example.org", None, "new-york")
                                      for name in ("NYU Events", "NYU Engage")})
        cache.state["NYU Events"].update(events=[daily, first], updated=now)
        cache.state["NYU Engage"].update(events=[dict(first, lat=40.729), second], updated=now)
        self.assertEqual(cache.snapshot(now, "new-york")["events"], [first, second])
        cache.state["NYU Engage"].update(updated=now - timedelta(hours=25))
        cache.state["NYU Events"].update(events=[daily])
        self.assertEqual(cache.snapshot(now, "new-york")["events"], [daily])

    def test_refresh_is_per_city_and_uses_source_time(self):
        cache = map_app.CalendarCache({"east": ("", None, "pittsburgh"), "west": ("", None, "seattle")})
        stamp = datetime.fromisoformat("2027-01-04T00:30:00-05:00")
        with patch.object(map_app, "datetime") as dt, patch.object(map_app.fetch_pool, "submit") as submit:
            dt.now.return_value = stamp
            cache.refresh(region="seattle")
            cache.refresh(region="seattle", manual=True)
            submit.assert_called_once_with(cache.load, "west", date(2027, 1, 3))
            self.assertFalse(cache.state["east"]["busy"])

    def test_private_locations_links_and_unusable_entries(self):
        now = datetime.now(campus.ET)
        for label in ["Sign in to download the location", "Virtual session", "TBA", "TBD", "Location is private"]:
            self.assertIsNone(campus.locate(label, DIRECTORY[215293]["center"]))
        for title in ("Canceled: Workshop", "CANCELLED - Talk", "Gala (postponed)", "Sold out: Concert"):
            self.assertIsNone(campus.event("CMU", title, "Wean Hall", None, now, None, "https://example.org"))
        for link in ("javascript:void(0)", "data:text/html,hello", "https://test:password@example.com/",
                     "https://test.invalid/?access_token=secret", "https://zoom.us/j/1"):
            self.assertFalse(campus.url(link))
        safe = campus.event("CMU", "Social", "Wean Hall", None, now, None, "https://example.org",
                            "Free pizza. Email user@example.org or call 412-555-0100. Meeting ID 123456. Passcode 2323")
        self.assertEqual(safe["food"], "Free food")
        self.assertNotRegex(json.dumps(safe), r"user@|555-0100|123456|Passcode")
        self.assertIsNone(campus.event("CMU", "Social", "Wean Hall", None, now, None, "https://example.org",
                                       "- - - CANCELLED - - - Event description"))

    def test_ics_private_and_bad_calendar(self):
        private = b"BEGIN:VCALENDAR\r\nVERSION:2.0\r\nBEGIN:VEVENT\r\nDTSTART:20270104T170000Z\r\nCLASS:PRIVATE\r\nSUMMARY:Meeting\r\nLOCATION:Wean Hall\r\nURL:https://cmu.edu/\r\nEND:VEVENT\r\nEND:VCALENDAR"
        with patch.object(campus, "get", return_value=private):
            self.assertEqual(list(campus.calendar_events("test", "CMU", date(2027, 1, 4))), [])
        with self.assertRaises(ValueError):
            civic.items(b"<html>Calendar unavailable</html>")

    def test_transient_errors_only(self):
        for code, attempts in [(429, 1), (404, 1), (503, 2)]:
            with patch.object(campus, "urlopen", side_effect=HTTPError("https://example.org", code, "test", {}, None)) as mock, patch.object(campus, "sleep"):
                with self.assertRaises(HTTPError):
                    campus.get("https://example.org/")
                self.assertEqual(mock.call_count, attempts)


class PublishersTest(unittest.TestCase):
    def test_nyc_parks(self):
        row = {"title": "Yoga", "guid": "1", "link": {"url": "http://www.nycgovparks.org/events/yoga"},
               "description": "Bring a mat.", "parknames": "Bryant Park", "location": "Upper Terrace",
               "starttime": "2027-01-05T11:00:00.000", "endtime": "2027-01-05T12:00:00.000",
               "contact_phone": "2125550100", "coordinates": "40.753, -73.983"}

        def rows(*items):
            raw = json.dumps(list(items)).encode()
            return [e for entry in civic.nyc_parks(lambda url: self.assertIn("data.cityofnewyork.us", url) or raw)
                    if (e := campus.event("City", region="new-york", **entry))]

        result, = rows(row)
        self.assertEqual(result["start"], "2027-01-05T11:00:00-05:00")
        self.assertEqual(result["end"], "2027-01-05T12:00:00-05:00")
        self.assertEqual(result["url"], "https://www.nycgovparks.org/events/yoga")
        self.assertEqual(result["venue"], "Upper Terrace")
        self.assertNotIn("555-0100", json.dumps(result))
        for bad in [{"title": "CANCELLED: Yoga"}, {"description": "Please note: this event has been cancelled."},
                    {"starttime": "unknown"}, {"coordinates": None}, {"coordinates": "38.1, -73.9"},
                    {"coordinates": "40.7, 38.1"}]:
            self.assertFalse(rows({**row, **bad}), bad)
        with self.assertRaises(ValueError):
            list(civic.nyc_parks(lambda _: b'{"error": true}'))

    def test_community_library(self):
        xml = b"""<rss xmlns:b="urn:library"><channel><item>
        <title>Book club</title><link>https://bpl.bibliocommons.com/events/1</link>
        <b:start_date_local>2027-01-05</b:start_date_local><b:end_date_local>2027-01-06</b:end_date_local>
        <b:is_virtual>false</b:is_virtual><b:is_cancelled>false</b:is_cancelled>
        <b:registration_info><b:is_full>false</b:is_full></b:registration_info>
        <b:location><b:name>Central Library</b:name><b:latitude>42.349</b:latitude>
        <b:longitude>-71.078</b:longitude></b:location>
        </item></channel></rss>"""
        def rows(raw):
            return list(civic.library(lambda _: raw, "bpl", "college", date(2027, 1, 4), 14))
        entry, = rows(xml)
        self.assertTrue(entry["all_day"])
        self.assertEqual(entry["end"], datetime(2027, 1, 7))
        for status in (b"is_full", b"is_virtual", b"is_cancelled"):
            self.assertFalse(rows(xml.replace(status + b">false", status + b">true")))

    def test_columbia_washington_and_ny(self):
        self.assertEqual(nyc.parse_dates("Jan 4 2027", "11:00 AM - 1:15 PM", False),
                         (datetime(2027, 1, 4, 11), datetime(2027, 1, 4, 13, 15), False))
        self.assertEqual(nyc.parse_dates("Monday, January 04, 2027", "All Day", True),
                         (date(2027, 1, 4), date(2027, 1, 5), True))
        parks = [{"title": "Museum tour", "location": "American History Museum",
                  "startDateTime": "2027-01-04T11:00:00", "permaLinkUrl": "https://example.org"}]
        with patch.object(campus, "get", return_value=json.dumps(parks + [dict(parks[0], canceled=True)])):
            a, = campus.trumba("smithsonian-events", "City", "washington-dc")
        self.assertEqual(a["lat"], civic.SMITHSONIAN["American History Museum"][0])

    def test_engage_free_food_perk_and_public_listings(self):
        row = {"id": "12495140", "name": "Weekly meeting", "description": "<p>Worship and small groups.</p>",
               "location": "Student Union 145", "startsOn": "2027-01-05T01:00:00+00:00",
               "endsOn": "2027-01-05T04:00:00+00:00", "imagePath": "abc-123.png", "benefitNames": ["Free Food"],
               "visibility": "Public", "status": "Approved", "latitude": "43.0011", "longitude": "-78.7862"}
        rows = [row, dict(row, id="2", visibility="Institution"), dict(row, id="3", status="Pending"),
                dict(row, id="../4"), dict(row, id="5", benefitNames=[], name="Lecture")]
        base = "https://buffalo.campuslabs.com/engage"
        with patch.object(campus, "get", return_value=json.dumps({"value": rows}).encode()) as fetch:
            first, plain = campus.SOURCES["UB Events"][1](date(2027, 1, 4))
        query = fetch.call_args[0][0]
        self.assertTrue(query.startswith(base + "/api/discovery/event/search?endsAfter=2027-01-04T05:00:00Z"
                                          "&startsBefore=2027-01-18T05:00:00Z"))
        self.assertEqual((first["food"], first["foodNote"]), ("Free food", "The organizer lists free food as a perk."))
        self.assertEqual(first["url"], base + "/event/12495140")
        self.assertEqual(first["image"], campus.ENGAGE_IMAGES + "abc-123.png?preset=med-w")
        self.assertEqual(first["start"], "2027-01-04T20:00:00-05:00")
        self.assertEqual(plain["food"], "")
        # A changed search format falls back to the public iCal export; a sign-in wall does not.
        ics = b"BEGIN:VCALENDAR\r\nVERSION:2.0\r\nEND:VCALENDAR"
        with patch.object(campus, "get", side_effect=[b"{}", ics]) as fetch:
            self.assertEqual(campus.SOURCES["UB Events"][1](date(2027, 1, 4)), [])
        self.assertEqual(fetch.call_args[0][0], base + "/events.ics")
        with patch.object(campus, "get", side_effect=campus.RestrictedCalendar()):
            with self.assertRaises(campus.RestrictedCalendar):
                campus.SOURCES["UB Events"][1](date(2027, 1, 4))

    def test_dartmouth_only_published_numeric_calendar_ids(self):
        page = b"""<a class="event-teaser__title-link" href="/events/event?event=23">Event</a>
        <a class="event-teaser__title-link" href="https://example.net">Other</a>"""
        self.assertEqual(list(universities.dartmouth_feeds(lambda _: page, "https://home.dartmouth.edu")),
                         ["https://events.dartmouth.edu/events/23/export.ics"])


class PublishTest(unittest.TestCase):
    def test_private_files_stay_out_of_both_sites(self):
        with tempfile.TemporaryDirectory() as folder:
            dest = Path(folder) / "out"
            build_static.copy_public(dest)
            names = {str(p.relative_to(dest)) for p in dest.rglob("*") if p.is_file()}
            self.assertEqual(names, set(PUBLIC_FILES) | {".nojekyll"})
            self.assertNotIn(".env", names)
            html = (dest / "index.html").read_text()
            for asset in ("app.js", "style.css", "directory.js", "campuses.js"):
                self.assertRegex(html, re.escape(asset) + r"\?v=[a-f0-9]{10}")
            self.assertRegex((dest / "app.js").read_text(), r"icons\.svg\?v=[a-f0-9]{10}#")
            (dest / "data").mkdir()
            (dest / "data" / "regions.json").write_text("[]")
            (dest / "notes.txt").write_text("keep this")
            with self.assertRaises(ValueError):
                build_static.copy_public(dest)
            self.assertEqual((dest / "notes.txt").read_text(), "keep this")
        server = map_app.PublicMap(directory=WEB, html=True)
        for name in (".env", "local.json", "secret.ics", "vendor/../private.txt"):
            with self.assertRaises(HTTPException) as ctx:
                asyncio.run(server.get_response(name, {"method": "GET"}))
            self.assertEqual(ctx.exception.status_code, 404)

    def test_previous_snapshot_has_its_original_age_and_only_failed_sources(self):
        stamp = datetime.fromisoformat("2027-01-04T11:15:00-05:00")
        old = dict(region="new-york", sources=[dict(name="NYU Events", updated=stamp.isoformat())],
                   events=[dict(sample(), source="NYU Events", extra="private", summary="Email user@example.org")])
        for hours, recover in [(1, True), (25, False)]:
            cache = snapshot_cache("NYU Events", "new-york", [], None)
            cache.state["NYU Events"].update(error=True)
            now = stamp + timedelta(hours=hours)
            build_static.restore_region(cache, old, now)
            snap = cache.snapshot(now, "new-york")
            self.assertEqual(bool(snap["events"]), recover)
            self.assertTrue(snap["sources"][0]["error"])
            if recover:
                self.assertEqual(snap["sources"][0]["updated"], stamp.isoformat())
                self.assertNotIn("extra", snap["events"][0])
                self.assertNotIn("user@", snap["events"][0]["summary"])

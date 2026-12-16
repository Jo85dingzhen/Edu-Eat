"""Offline regressions for public access and public location requirements."""

import json
import unittest
from datetime import date, datetime
from unittest.mock import MagicMock, patch
from urllib.error import HTTPError

from backend import build_static, campus, community, map_app, universities

URL = "https://luma.com/pittsburgh"
EVENT = {
    "@type": "Event",
    "eventStatus": "https://schema.org/EventScheduled",
    "eventAttendanceMode": "https://schema.org/OfflineEventAttendanceMode",
    "name": "Workshop",
    "startDate": "2027-01-04T18:30:00-05:00",
    "endDate": "2027-01-04T19:00:00-05:00",
    "url": "https://luma.com/on-campus",
    "image": "https://example.org/image.png",
    "description": "Do not copy.",
    "organizer": {"name": "Host"},
    "location": {
        "@type": "Place",
        "name": "Library",
        "address": {
            "streetAddress": "Library",
            "addressLocality": "Pittsburgh",
            "addressCountry": "US",
        },
        "geo": {"latitude": 40.4426, "longitude": -79.9542},
    },
    "offers": [{"availability": "https://schema.org/InStock", "price": 0}],
}


def public_html(items):
    listing = {"@type": "ItemList", "url": URL, "itemListElement": [{"item": e} for e in items]}
    return (
        '<script id="__NEXT_DATA__" type="application/json">{"other":1}</script>'
        '<script type="application/ld+json">{"@type":"Organization"}</script>'
        f'<script type="application/ld+json">{json.dumps(listing)}</script>'
    ).encode()


class CommunityTest(unittest.TestCase):
    def test_only_public_event_facts(self):
        with patch.object(campus, "get", return_value=public_html([EVENT])) as fetch:
            home, load, region = campus.SOURCES["Luma · Pittsburgh"]
            item, = load(date(2027, 1, 4))
            fetch.assert_called_once_with(URL)
        self.assertEqual((home, region, item["campus"]), (URL, "pittsburgh", "City"))
        self.assertEqual(item["venue"], "Library")
        self.assertEqual(item["start"], EVENT["startDate"])
        self.assertEqual(item["url"], EVENT["url"])
        for field in ("summary", "image", "food", "foodNote"):
            self.assertEqual(item[field], "")
        self.assertNotIn("Host", json.dumps(item))

    def test_hidden_address_cannot_use_approximate_coordinates(self):
        place = EVENT["location"]
        for location in (
            dict(place, address={"addressCountry":"US", "addressLocality":"Pittsburgh"}),
            dict(place, address="Pittsburgh, PA"),
            dict(place, address=dict(place["address"], streetAddress="Secret location")),
            dict(place, address=dict(place["address"], streetAddress="Pittsburgh")),
            dict(place, geo=None), dict(place, geo={}), None,
        ):
            self.assertIsNone(community.luma_item(dict(EVENT, location=location)))
        outside = dict(place, geo={"latitude": 40.729, "longitude": -73.99})
        with patch.object(campus, "get", return_value=public_html([dict(EVENT, location=outside)])):
            self.assertFalse(any(campus.SOURCES["Luma · Pittsburgh"][1](date(2027, 1, 4))))

    def test_hidden_status_and_invalid_links(self):
        for changes in (
            dict(eventAttendanceMode="https://schema.org/OnlineEventAttendanceMode"),
            dict(eventStatus="https://schema.org/EventCancelled"),
            dict(offers=[{"availability":"https://schema.org/SoldOut"}]),
            dict(url="https://luma.com/private?access_token=hidden"),
            dict(url="https://external.invalid/demo"), dict(endDate=None),
            dict(endDate=EVENT["startDate"]), dict(startDate="2027-01-04"),
        ):
            self.assertIsNone(community.luma_item(dict(EVENT, **changes)))
        self.assertEqual(list(community.luma(lambda _: public_html([]), URL)), [])
        for page in (b"<title>Sign in</title>", public_html([]).replace(b"pittsburgh", b"boston")):
            with self.assertRaises(ValueError):
                list(community.luma(lambda _: page, URL))

    def test_only_explicit_street_address_for_external_eventbrite(self):
        location = dict(EVENT["location"], address="123 Main St, Pittsburgh, PA 15213")
        row = dict(EVENT, location=location, url="https://www.eventbrite.com/e/campus-workshop-1234", offers=[])
        self.assertIn("123 Main St", community.luma_item(row)["place"])
        self.assertIsNone(community.luma_item(dict(row, location=dict(location, address="Pittsburgh, PA"))))

    def test_private_sources_not_registered_or_linked(self):
        for url, _, _ in campus.SOURCES.values():
            self.assertTrue(campus.url(url), url)
            self.assertNotIn("instagram.com", url)
        with patch.object(campus,"urlopen") as open_file:
            for link in ["https://tartanconnect.cmu.edu/rsvp?id=23", "https://experience.pitt.edu/",
                         "https://example.edu/login?returnpage=event", "https://sso.example.edu/"]:
                with self.assertRaises(campus.RestrictedCalendar):
                    campus.get(link)
                self.assertEqual(campus.url(link), "")
            open_file.assert_not_called()
        with self.assertRaises(campus.RestrictedCalendar):
            campus.PublicRedirect().redirect_request(None, None, 302, "", {}, "https://login.school.edu/")
        response = MagicMock()
        response.__enter__.return_value.read.return_value = b"<html><title>Sign In</title></html>"
        with patch.object(campus, "urlopen", return_value=response):
            with self.assertRaises(campus.RestrictedCalendar):
                campus.get("https://example.edu/events")

    def test_access_change_drops_cache_and_skips_recovery(self):
        now = datetime.fromisoformat("2027-01-04T12:00:00-05:00")
        name = "CMU Events"
        cache = map_app.CalendarCache({name: ("https://events.cmu.edu/", lambda _: [], "pittsburgh")})
        row = campus.event("CMU", "Talk", "Wean Hall", None, now.replace(hour=14), None, "https://events.cmu.edu/")
        old = {"region": "pittsburgh","events":[dict(row, source=name)],
               "sources":[{"name":name, "updated": now.isoformat()}]}
        for error in (HTTPError(URL, 403, "denied", {}, None), campus.RestrictedCalendar()):
            cache.state[name].update(events=old["events"], updated=now)
            cache.sources[name] = (URL, MagicMock(side_effect=error), "pittsburgh")
            with self.assertLogs("uvicorn.error", level="ERROR"):
                cache.load(name, now.date())
            build_static.restore_region(cache, old, now)
            self.assertEqual(cache.snapshot(now)["events"], [])
            self.assertIsNone(cache.state[name]["updated"])
        self.assertIsNone(build_static.archived_event(dict(row, summary="Invite only"), name, "pittsburgh"))

    def test_restricted_text_and_hidden_locations(self):
        start = datetime(2027, 1, 1, 13)
        for label in ["RSVP to see location", "Address shared upon registration", "Private residence",
                      "Sign in to view", "Location shared after approval"]:
            self.assertIsNone(campus.locate(label, (40.443, -79.945)))
        for summary in ["Invitation-only event", "You must log in to view", "Log in with your Andrew ID",
                        "Private meeting", "Students only", "Sign in to download this event"]:
            self.assertIsNone(campus.event("CMU", "Talk", "Wean Hall", None, start, None,
                                          "https://events.cmu.edu/", summary))

    def test_public_concert_venue_and_time(self):
        page = b"""<div class="card events"><div class="event-info">
        <p>Monday, January 04, 2027 | 6PM &amp; 8:30PM</p>
        <h3><a href="/events/first/">Recital<span class="hidden-visually">Jan 4</span></a></h3></div></div>"""
        details = b'<span class="location"><p>Richardson Auditorium, Alexander Hall</p></span>'
        fetch = MagicMock(side_effect=[page,details])
        rows = list(universities.princeton(fetch,"https://concerts.princeton.edu",date(2027,1,1),14))
        self.assertEqual([(r["title"],r["start"].strftime("%H:%M")) for r in rows],
                         [("Recital", "18:00"), ("Recital", "20:30")])
        self.assertIsNotNone(universities.venue("Princeton", rows[0]["place"]))


class RepositoryTest(unittest.TestCase):
    """The repository is public: nothing git would commit may carry secrets or personal data."""

    PATTERNS = [
        r"AKIA[0-9A-Z]{16}",
        r"gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{30,}",
        r"\bsk-(?:ant-)?[A-Za-z0-9_-]{20,}",
        r"xox[abprs]-[A-Za-z0-9-]{10,}",
        r"AIza[0-9A-Za-z_-]{35}",
        r"-----BEGIN (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----",
        r"\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}",
        r"(?i)\b(?:api[_-]?key|secret|password|client_secret|access_key)\b\s*[:=]\s*['\"][^'\"\s]{8,}['\"]",
        r"https?://[^/\s:@'\"]+:[^/\s@'\"]+@(?!example\.(?:com|org)/)",
        # "/home/" right after a host name is a web page ("library.org/home/programs/"), not a home folder.
        r"/Users/[A-Za-z0-9._-]+|/private/(?:tmp|var/folders)/|(?<![\w.-])/home/[a-z][a-z0-9_-]+/|C:\\\\Users\\\\",
    ]
    EMAIL = r"[A-Za-z0-9._%+-]+@([A-Za-z0-9.-]+\.[A-Za-z]{2,})"
    PUBLIC_EMAIL_HOSTS = ("example.com", "example.org", "users.noreply.github.com")

    def test_committable_files_hold_no_secrets_local_paths_or_emails(self):
        import re
        import subprocess
        from pathlib import Path

        root = Path(__file__).resolve().parents[2]
        try:
            listed = subprocess.run(["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z"],
                                    cwd=root, capture_output=True, text=True, check=True).stdout
        except (OSError, subprocess.CalledProcessError):
            self.skipTest("not a git checkout")
        found = []
        for name in filter(None, listed.split("\0")):
            try:
                text = (root / name).read_text(encoding="utf-8")
            except (UnicodeDecodeError, OSError):
                continue
            for pattern in self.PATTERNS:
                found += [f"{name}: {m.group(0)[:12]}…" for m in re.finditer(pattern, text)]
            found += [f"{name}: email at {m.group(1)}" for m in re.finditer(self.EMAIL, text)
                      if not m.group(1).casefold().endswith(self.PUBLIC_EMAIL_HOSTS)]
        self.assertEqual(found, [])

    def test_local_path_pattern(self):
        import re

        path = self.PATTERNS[-1]
        home = "/Users/" + "someone/"  # split so this file holds no path itself
        for leak in ("cd " + home, "/c" + home, "/mnt/c" + home, "vscode://file" + home, "/home/" + "someone/x",
                     "/private/" + "tmp/x"):
            self.assertRegex(leak, path, leak)
        self.assertNotRegex("https://www.missoulapubliclibrary.org" + "/home/" + "programs/", path)

    def test_sensitive_files_are_ignored(self):
        import subprocess
        from pathlib import Path

        root = Path(__file__).resolve().parents[2]
        names = [".env", ".env.local", "prod.env", "credentials.json", "client_secret_1.json", "deploy.pem",
                 "id_rsa", ".netrc", "cookies.txt", ".claude/launch.json", ".venv/bin/python",
                 "backend/web/data/pittsburgh.json", "calendar.ics", "build.log"]
        try:
            result = subprocess.run(["git", "check-ignore", "--no-index", *names], cwd=root,
                                    capture_output=True, text=True)
        except OSError:
            self.skipTest("git is not installed")
        if result.returncode == 128:
            self.skipTest("not a git checkout")
        self.assertEqual(sorted(set(names) - set(result.stdout.split())), [])
        kept = subprocess.run(["git", "check-ignore", "--no-index", ".env.example"], cwd=root,
                              capture_output=True, text=True)
        self.assertEqual(kept.stdout.strip(), "")

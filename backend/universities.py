"""Public university calendars with campus-specific formats. Keep venue matches school-scoped."""

import json
import logging
import re
import xml.etree.ElementTree as ElementTree
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from zoneinfo import ZoneInfo
from urllib.error import URLError
from urllib.parse import urljoin

from bs4 import BeautifulSoup

if __package__:
    from .civic import items
else:
    from civic import items

# Published building locations for calendars that supply names but no coordinates.
# These are venue reference points, never the center of a city or school.
VENUES = {
    "Princeton": {
        "richardson auditorium": (40.34833, -74.66058),
    },
    # University of Denver's public campus calendar /live/json/places.
    "Denver": {
        "gates concert hall": (39.674192, -104.960011),
        "hamilton gymnasium": (39.682483, -104.962388),
        "magness arena": (39.682122, -104.961634),
        "anderson academic commons": (39.677979, -104.961853),
    },
    "Utah": {
        "marriott library": (40.76248, -111.84618),
        "natural history museum of utah": (40.76413, -111.82271),
        "utah museum of fine arts": (40.76024, -111.84317),
    },
    "Wayne State": {
        "old main": (42.35517, -83.06681),
        "hilberry gateway": (42.35383, -83.06640),
    },
    "Duke": {
        # Cameron Indoor Stadium, https://mapcarta.com/25032414
        "cameron indoor stadium": (35.99745, -78.94227),
        # Published venue in the Nasher Museum's Events Calendar feed.
        "nasher museum of art": (35.9990359, -78.9290359),
        "hanes house": (36.007321, -78.934616),
        "duke chapel": (36.001664, -78.939811),
        "divinity school": (36.00188, -78.93933),
        "bryan research": (36.00507, -78.93914),
    },
    # Dartmouth campus map, Dartmouth Buildings (layer 23), and the DHMC campus.
    "Dartmouth": {
        # Venue map links at https://dartmouthsports.com/facilities
        "leede arena": (43.7029999, -72.2828307),
        "berry squash courts": (43.7029774, -72.2828314),
        "thompson arena": (43.7009854, -72.2808264),
        "baker library": (43.705206, -72.288702),
        "baker berry library": (43.705206, -72.288702),
        "berry 180a": (43.705704, -72.288615),
        "berry 183": (43.705704, -72.288615),
        "rauner library": (43.704459, -72.288193),
        "feldberg library": (43.705022, -72.295051),  # Murdough Center
        "haldeman": (43.706199, -72.289164),
        "baker 102": (43.705206, -72.288702),
        "rollins chapel": (43.704484, -72.287261),
        "remsen": (43.708438, -72.285336),
        "cummings hall": (43.704566, -72.294800),
        "paganucci lounge": (43.703034, -72.290966),
        "vail": (43.708933, -72.284925),
        "chilcott auditorium": (43.708933, -72.284925),
        "dhmc": (43.675387, -72.273738),
    },
    # Georgetown's public LiveWhale places, Car Barn and the Intercultural Center.
    "Georgetown": {
        "125 e st nw": (38.896349, -77.013058),
        "car barn": (38.90545, -77.06985),
        "icc": (38.90881, -77.07338),
        "copley hall": (38.90751, -77.072741),
        "healy hall": (38.907301, -77.072745),
    },
    "UCLA": {"billy wilder theater": (34.05944, -118.44361), "hammer museum": (34.05944, -118.44361)},
    "UVA": {"contemplative commons": (38.035689, -78.508859)},
    "UF": {"lake alice field": (29.64434, -82.35634)},
    "UNC": {"ackland art museum": (35.91236, -79.05443)},
    "UMD": {
        "hornbake library": (38.98817, -76.94155),
        "iribe center": (38.989219, -76.936458),
        "irb 1231": (38.989219, -76.936458),
    },
    "Georgia Tech": {
        "culc": (33.774358, -84.396463),
        "clough undergraduate learning commons": (33.774358, -84.396463),
        "klaus": (33.777524, -84.394128),
    },
    "SMU": {
        "moody coliseum": (32.84028, -96.78056),  # en.wikipedia.org/wiki/Moody_Coliseum
        "robson lindley aquatics center": (32.84142, -96.77320),  # mapcarta.com/W547767566
        "washburne soccer and track stadium": (32.839642, -96.783014),  # smumustangs.com/facilities
    },
    "Harvard": {"smith campus center": (42.372951, -71.118484)},
}

# More published building points, one table per school, each with the school-published source it
# came from (a campus map layer, the school's own calendar places, or its own event listings).
# Earlier entries above win if a name appears in both.
for _school, _rooms in json.loads(Path(__file__).with_name("venues.json").read_text(encoding="utf-8")).items():
    for _name, (_lat, _lng, _source) in _rooms.items():
        VENUES.setdefault(_school, {}).setdefault(_name, (_lat, _lng))


def venue(campus, place):
    cleaned = f' {re.sub(r"[^\w]+", " ", place.casefold()).strip()} '
    # The longest matching name wins, so "Hanes Art Center" is not read as "Hanes" Hall.
    found = [name for name in VENUES.get(campus, {}) if f" {name} " in cleaned]
    if found:
        return VENUES[campus][max(found, key=len)]


def wisconsin(fetch, base, today, days):
    for page in range(1, 5):
        rows = json.loads(fetch(f"{base}/events.json?per_page=200&page={page}"))
        for row in rows:
            if not row.get("startDate8601") or not row.get("latlon"):
                continue
            start = datetime.fromisoformat(row["startDate8601"])
            if start.date() >= today + timedelta(days=days):
                return
            end = row.get("endDate8601")
            yield dict(
                title=row["title"], place=row.get("location"), coords=row["latlon"].split(","),
                start=start, end=datetime.fromisoformat(end) if end else None, all_day=row.get("allDayEvent"),
                link=f"{base}/events/{row['id']}", summary=row.get("description"), image=row.get("image_url"),
            )
        if len(rows) < 200:
            break


def duke(fetch, base, today, days):
    payload = json.loads(fetch(f"{base}/events/index.json?future_days={days}&feed_type=simple"))
    for row in payload["events"]:
        if row.get("status") != "CONFIRMED" or not row.get("start_timestamp"):
            continue
        room = (row.get("location") or {}).get("address")
        end = row.get("end_timestamp")
        yield dict(
            title=row["summary"], place=room, coords=None, start=datetime.fromisoformat(row["start_timestamp"]),
            end=datetime.fromisoformat(end) if end else None, link=row.get("link"), summary=row.get("description"),
            image=row.get("image"), all_day=row.get("allday"),
        )


def ucla(fetch, base, today, days):
    soup = BeautifulSoup(fetch(base + "/").decode("utf-8"), "html.parser")
    rows = soup.select(".event-card[data-event-start]")
    if not rows and "no events" not in soup.get_text(" ", strip=True).lower():
        raise ValueError("Unrecognized UCLA calendar")
    for row in rows:
        link = row.select_one('.event-card-summary a[href^="/event/"]')
        location = row.select_one(".event-card-location")
        if not link or not location:
            continue
        start = datetime.fromisoformat(row["data-event-start"])
        end = row.get("data-event-stop")
        details = row.select_one(".event-card-description")
        yield dict(
            title=link.get_text(" ", strip=True), place=location.get_text(" ", strip=True), coords=None,
            start=start, end=datetime.fromisoformat(end) if end else None, link=urljoin(base, link["href"]),
            all_day=bool(row.select_one('[data-event-allday="true"]')),
            summary=details.get_text(" ", strip=True) if details else "",
        )


def penn_museum(fetch, base, today, days):
    """Use only unambiguous dated in-person events at the Penn Museum."""
    soup = BeautifulSoup(fetch(base + "/calendar/").decode("utf-8"), "html.parser")
    rows = soup.select(".card-body")
    if not rows:
        raise ValueError("Unrecognized Penn Museum calendar")
    for row in rows:
        link = row.select_one('a[href^="/calendar/"]')
        parts = [n.get_text(" ", strip=True) for n in row.select(".label p")]
        if not link or len(parts) != 2 or re.search(r"\b(?:online|virtual|off.?site)\b", row.get_text(), re.I):
            continue
        # Dates are shown as e.g. Sunday, Dec. 27. Check the year, weekday
        # and the 14-day horizon together, including across New Year's Day.
        parts[0] = parts[0].replace(".", "").replace("Sept ", "Sep ")
        times = re.fullmatch(r"(\d+:\d+ [ap]m)\s*[-–]\s*(\d+:\d+ [ap]m) ET", parts[1], re.I)
        if not times:
            continue
        for year in {today.year, (today + timedelta(days=days)).year}:
            try:
                day = datetime.strptime(f"{parts[0]} {year}", "%A, %b %d %Y")
                start, end = (datetime.combine(day, datetime.strptime(t, "%I:%M %p").time()) for t in times.groups())
            except ValueError:
                continue
            if today <= day.date() < today + timedelta(days=days) and parts[0].startswith(day.strftime("%A")):
                yield dict(
                    title=link.get_text(" ", strip=True), place="Penn Museum, 3260 South Street", coords=(39.949, -75.1911),
                    start=start, end=end, link=urljoin(base, link["href"]),
                    summary=" · ".join(n.get_text(" ", strip=True) for n in row.select(".h6, .tag")),
                )


def princeton(fetch, base, today, days):
    """Public concert listings only. The individual concert page names the hall."""
    page = BeautifulSoup(fetch(base + "/events/").decode("utf-8"), "html.parser")
    cards = page.select(".card.events .event-info")
    if not cards:
        raise ValueError("Unrecognized Princeton concert calendar")
    for card in cards:
        link = card.select_one('h3 a[href]')
        stamp = card.select_one("p")
        if not link or not stamp:
            continue
        detail = urljoin(base, link["href"])
        if not detail.startswith(base + "/events/"):
            continue
        day, _, times = stamp.get_text(strip=True).partition(" | ")
        try:
            day = datetime.strptime(day, "%A, %B %d, %Y").date()
        except ValueError:
            continue
        slots = re.findall(r"\d{1,2}(?::\d{2})?\s*[AP]M", times.upper())
        if not slots or not today <= day < today + timedelta(days=days):
            continue
        info = BeautifulSoup(fetch(detail).decode("utf-8"), "html.parser")
        location = info.select_one(".location")
        if not location or re.search(r"sold out|cancel+ed|postponed", card.get_text(" ", strip=True), re.I):
            continue
        for tag in link.select(".hidden-visually"):
            tag.decompose()
        for slot in slots:
            clock = datetime.strptime(slot.replace(" ", ""), "%I:%M%p" if ":" in slot else "%I%p")
            yield dict(title=link.get_text(" ", strip=True), place=location.get_text(" ", strip=True),
                       coords=None, start=datetime.combine(day, clock.time()), end=None, link=detail)


def wayne(fetch, base, today, days):
    """Wayne State publishes the start in pubDate and the end in display_time."""
    for row in items(fetch("https://feeds.apps.wayne.edu/events/main/xml")):
        venue = row.findtext("{*}location") or ""
        if not venue or row.findtext("{*}location_type") not in {"In-person", "Hybrid"}:
            continue
        if not (row.findtext("link") or "").startswith(base + "/"):
            continue
        start = parsedate_to_datetime(row.findtext("pubDate"))
        if not today <= start.date() < today + timedelta(days=days):
            continue
        times = (row.findtext("{*}display_time") or "").lower().replace(".", "")
        end = re.search(r"[-–] *(\d{1,2})(?::(\d{2}))? *(am|pm)$", times)
        if not end:
            continue
        stop = start.replace(hour=int(end[1]) % 12 + 12 * (end[3] == "pm"), minute=int(end[2] or 0))
        if stop <= start:
            continue
        room = row.findtext("{*}room_number")
        yield dict(title=row.findtext("title"), place=", ".join(filter(None, (venue, room))), coords=None,
                   start=start, end=stop, link=row.findtext("link"), summary=row.findtext("description"))


def uiowa(fetch, base, today, days):
    """University of Iowa's own read-only events API (documented at /help/api, no key). Localist-style rows."""
    last = today + timedelta(days=days)
    window = (f"display_id=month&filters%5Bstartdate%5D%5Bvalue%5D%5Bdate%5D={today:%m-%d-%Y}"
              f"&filters%5Benddate%5D%5Bvalue%5D%5Bdate%5D={last:%m-%d-%Y}&items_per_page=100")
    for page in range(5):
        payload = json.loads(fetch(f"{base}/api/v1/views/events_api.json?{window}&page={page}"))
        for row in payload["events"]:
            e = row["event"]
            if e.get("status") != "published" or e.get("canceled") or e.get("virtual") or e.get("scope") == "private":
                continue
            geo = e.get("geo") or {}
            place = ", ".join(filter(None, (e.get("location_name"), e.get("room_number"))))
            for item in e.get("event_instances") or []:
                instance = item["event_instance"]
                if not instance.get("start"):
                    continue
                start = datetime.fromisoformat(instance["start"])
                if not today <= start.date() < last:
                    continue
                end = instance.get("end")
                yield dict(
                    title=e["title"], place=place, coords=(geo.get("latitude"), geo.get("longitude")),
                    start=start, end=datetime.fromisoformat(end) if end else None,
                    link=instance.get("url") or e.get("events_site_url"),
                    summary=e.get("description_text") or e.get("description"), all_day=instance.get("all_day"),
                )
        if payload["page"]["current"] + 1 >= payload["page"]["total"]:
            break


def asu(fetch, base, today, days):
    """ASU Events' public JSON feed. Its map links are short links or campus-wide pins, so
    coordinates come only from ASU's facilities GIS (school-scoped VENUES)."""
    for item in json.loads(fetch(f"{base}/feed-json")).get("nodes", []):
        row = item.get("node") or {}
        place = row.get("locations") or ""
        if not place or (row.get("campus") or "").strip() == "Online event":
            continue
        try:
            # start_date is Arizona time; very_start_date carries a misleading "Z".
            start = datetime.strptime(row["start_date"], "%b %d %Y - %I:%M%p")
            end = datetime.strptime(row["end_date"], "%b %d %Y - %I:%M%p") if row.get("end_date") else None
        except (KeyError, ValueError):
            continue
        if not today <= start.date() < today + timedelta(days=days):
            continue
        yield dict(title=row.get("title"), place=place, coords=None, start=start, end=end, link=row.get("alias"),
                   summary=row.get("full_body") or row.get("body_summary"), image=row.get("image_url"),
                   all_day=row.get("sda_all_day") == "Yes")


def unm(fetch, base, today, days):
    """UNM's public Active Data calendar XML export. Its 0,0 coordinates mean "no point"."""
    last = today + timedelta(days=days - 1)
    root = ElementTree.fromstring(fetch(f"{base}/page/xml/?startdate={today:%m/%d/%Y}&enddate={last:%m/%d/%Y}"))
    if root.tag != "events":
        raise ValueError("Unrecognized UNM calendar")
    for row in root.iter("event"):
        if (row.findtext("private") != "N" or row.findtext("status") != "Approved"
                or (row.findtext("secondary-status") or "Active") != "Active"):
            continue
        try:
            start = datetime.fromisoformat(row.findtext("local-start-date-time") or "")
        except ValueError:
            continue
        if not today <= start.date() <= last:
            continue
        try:
            end = datetime.fromisoformat(row.findtext("local-end-date-time") or "")
        except ValueError:
            end = None
        all_day = row.findtext("all-day") == "Y"
        if end and not all_day and end - start > timedelta(days=1):
            end = None  # a series' last date, not this occurrence's end
        rooms = [loc for loc in row.iter("location") if loc.findtext("name")]
        place = ", ".join(loc.findtext("name") for loc in rooms) or row.findtext("adhoc-location") or ""
        coords = next(((loc.findtext("latitude"), loc.findtext("longitude")) for loc in rooms
                       if (loc.findtext("latitude") or "0").strip() not in ("", "0")
                       and (loc.findtext("longitude") or "0").strip() not in ("", "0")), None)
        yield dict(title=row.findtext("name"), place=place, coords=coords, start=start, end=end,
                   link=(row.findtext("url") or "").replace("http://", "https://", 1),
                   summary=row.findtext("description") or row.findtext("summary"), all_day=all_day)


TRANSIENT_HTTP = {408, 500, 502, 503, 504}


def manoa(fetch, base, today, days, limit=60):
    """UH Manoa's public campus calendar: month pages list events and each event's public iCal file
    gives its time, room and description. Capped so a refresh never sends more than ~60 requests."""
    def stamp(value):
        found = re.fullmatch(r"(\d{8})(?:T(\d{6})(Z?))?", (value or "").strip())
        if not found:
            return None
        if not found[2]:
            return datetime.strptime(found[1], "%Y%m%d").date()
        moment = datetime.strptime(found[1] + found[2], "%Y%m%d%H%M%S")
        return moment.replace(tzinfo=timezone.utc) if found[3] else moment

    last = today + timedelta(days=days)
    details_available = True
    for month in sorted({(today + timedelta(n)).strftime("%Y/%m") for n in range(days)}):
        scope = "manoa"
        try:
            raw = fetch(f"{base}/calendar/manoa/{month}")
        except (URLError, TimeoutError) as exc:
            if getattr(exc, "code", 500) not in TRANSIENT_HTTP:
                raise
            # The university also publishes a systemwide calendar. Only import rows
            # explicitly marked as Mānoa, even if another campus has a homonymous venue.
            logging.warning("UH Mānoa month unavailable, using UH systemwide listings")
            scope = "uh"
            raw = fetch(f"https://hawaii.edu/calendar/uh/{month}")
        page = BeautifulSoup(raw.decode("utf-8"), "html.parser")
        listing = page.select_one("#eventListDiv")
        if listing is None:
            raise ValueError("Unrecognized UH Manoa calendar")
        day = None
        for row in listing.select("table.eventList tr"):
            heading = row.select_one("td.daterow h3")
            if heading:
                day = datetime.strptime(f"{heading.get_text(strip=True)} {month[:4]}", "%A, %B %d %Y").date()
                continue
            cell = row.select_one("td.eventTitle")
            link = cell.select_one(f'a[href^="/calendar/{scope}/"]') if cell else None
            event_id = re.fullmatch(rf"/calendar/{scope}/{month}/[0-9]{{2}}/([0-9]+)\.html(?:\?e[td]_id=[0-9]+)?",
                                    link["href"]) if link else None
            if not day or not event_id or not today <= day < last:
                continue
            title, href = link.get_text(" ", strip=True), base + link["href"]
            link.extract()
            listed, on_campus = re.subn(r"^M[āa]noa Campus,\s*", "", cell.get_text(" ", strip=True))
            if scope == "uh" and not on_campus:
                continue
            if not link["href"].startswith(f"/calendar/{scope}/{day:%Y/%m/%d}/"):
                continue
            ical = None
            if details_available and limit > 0:
                limit -= 1
                try:
                    ical = fetch(f"{base}/site/scripts/calendar-ical.php?eid={event_id[1]}&edt={day:%Y%m%d}")
                except (URLError, TimeoutError) as exc:
                    if getattr(exc, "code", None) == 404:
                        continue  # withdrawn occurrence
                    if getattr(exc, "code", 500) not in TRANSIENT_HTTP:
                        raise
                    logging.warning("UH Mānoa iCal unavailable, using published month times and rooms")
                    details_available = False
            if ical is None:
                clock = row.find("td").get_text(strip=True)
                if not on_campus or not listed or not re.fullmatch(r"(?:0?[1-9]|1[0-2]):[0-5]\d[ap]m", clock, re.I):
                    continue
                when = datetime.strptime(clock, "%I:%M%p").time()
                yield dict(title=title, place=listed, coords=None, start=datetime.combine(day, when),
                           end=None, link=href, summary="", all_day=False)
                continue
            ical = re.sub(r"\r?\n[ \t]", "", ical.decode("utf-8", "replace"))

            def field(name):
                found = re.search(rf"^{name}(?:;[^:\r\n]*)?:(.*?)\r?$", ical, re.M)
                return found[1].replace("\\n", "\n").replace("\\,", ",").replace("\\;", ";") if found else ""

            if field("CLASS").upper() not in ("", "PUBLIC") or field("STATUS").upper() in ("CANCELED", "CANCELLED"):
                continue
            start, end = stamp(field("DTSTART")), stamp(field("DTEND"))
            if start is None:
                continue
            all_day = not isinstance(start, datetime)
            shown = start if all_day else (start.astimezone(ZoneInfo("Pacific/Honolulu")) if start.tzinfo else start).date()
            if shown != day:
                continue  # the iCal file must describe this listed occurrence
            yield dict(title=title, place=field("LOCATION") or listed, coords=None, start=start, end=end,
                       link=href, summary=field("DESCRIPTION"), all_day=all_day)


CUSTOM_FEEDS = {
    "uiowa": ("/", uiowa),
    "asu": ("/", asu),
    "unm": ("/", unm),
    "manoa": ("/calendar/manoa/", manoa),
    "princeton": ("/events/", princeton),
    "wayne": ("/", wayne),
    "wisconsin": ("/", wisconsin),
    "duke": ("/", duke),
    "ucla": ("/", ucla),
    "penn_museum": ("/calendar/", penn_museum),
}

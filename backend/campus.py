"""Public, in-person campus calendar adapters for US cities. No user credentials or geocoding."""

import hashlib
import json
import math
import re
import ssl
from datetime import datetime, time, timedelta, timezone
from html import unescape
from urllib.error import URLError
from urllib.parse import urlparse
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

import certifi
from icalendar import Calendar

ET = ZoneInfo("America/New_York")
DAYS = 14
TLS = ssl.create_default_context()
# Some local Python builds lack intermediate certificates that university servers rely on.
TLS.load_verify_locations(certifi.where())

# Each region is a metro area: its map center and how far from it (km) an event may be.
REGIONS = {
    "pittsburgh": {"name": "Pittsburgh", "state": "PA", "center": (40.4439, -79.9515), "radius": 3.5, "schools": ["Pitt", "CMU", "Carnegie Museum"]},
    "new-york": {"name": "New York", "state": "NY", "center": (40.7295, -73.9965), "radius": 12, "schools": ["NYU"]},
    "boston": {"name": "Boston", "state": "MA", "center": (42.3500, -71.0800), "radius": 10, "schools": ["MIT", "Northeastern"]},
    "bay-area": {"name": "San Francisco Bay Area", "state": "CA", "center": (37.6300, -122.2100), "radius": 60, "schools": ["Stanford", "Berkeley"]},
    "chicago": {"name": "Chicago", "state": "IL", "center": (41.7886, -87.5987), "radius": 15, "schools": ["UChicago"]},
    "los-angeles": {"name": "Los Angeles", "state": "CA", "center": (34.0224, -118.2851), "radius": 20, "schools": ["USC"]},
    "washington-dc": {"name": "Washington", "state": "DC", "center": (38.8997, -77.0486), "radius": 12, "schools": ["George Washington University"]},
    "austin": {"name": "Austin", "state": "TX", "center": (30.2849, -97.7341), "radius": 15, "schools": ["UT Austin"]},
    "houston": {"name": "Houston", "state": "TX", "center": (29.7174, -95.4018), "radius": 15, "schools": ["Rice"]},
    "providence": {"name": "Providence", "state": "RI", "center": (41.8268, -71.4025), "radius": 10, "schools": ["Brown"]},
    "ithaca": {"name": "Ithaca", "state": "NY", "center": (42.4534, -76.4735), "radius": 10, "schools": ["Cornell"]},
    "boulder": {"name": "Boulder", "state": "CO", "center": (40.0076, -105.2659), "radius": 12, "schools": ["CU Boulder"]},
    "miami": {"name": "Miami", "state": "FL", "center": (25.7562, -80.3755), "radius": 25, "schools": ["FIU"]},
}


def km(a, b):
    """Great-circle distance in kilometers."""
    lat1, lng1, lat2, lng2 = map(math.radians, (*a, *b))
    h = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lng2 - lng1) / 2) ** 2
    return 12742 * math.asin(math.sqrt(h))


# Pittsburgh building centroids from published Pitt Localist and CMU calendar coordinates.
VENUES = {
    "william pitt union": (40.443483, -79.954823),
    "cathedral of learning": (40.444422, -79.954810),
    "hillman library": (40.442603, -79.954156),
    "posvar hall": (40.441386, -79.954582),
    "sennott square": (40.441541, -79.956429),
    "highmark center for health": (40.441391, -79.941138),
    "hunt library": (40.441104, -79.943734),
    "cohon university center": (40.443354, -79.941927),
    "uc second floor": (40.443354, -79.941927),
    "cuc": (40.443354, -79.941927),
    "wean hall": (40.442722, -79.945740),
    "baker hall": (40.441308, -79.944281),
    "posner hall": (40.441040, -79.942295),
    "mellon institute": (40.446168, -79.951077),
    "roberts engineering hall": (40.442444, -79.947096),
    "carnegie museum of natural history": (40.443283, -79.950223),
}


def get(url):
    request = Request(
        url, headers={"User-Agent": "EduEat/1.0 (Pittsburgh campus calendar)"}
    )
    for attempt in range(2):
        try:
            with urlopen(request, timeout=16, context=TLS) as response:
                data = response.read(9_000_001)
            break
        except (URLError, TimeoutError) as error:
            if attempt or getattr(error, "code", 500) < 500:
                raise
    if len(data) > 9_000_000:
        raise ValueError("calendar too large")
    return data


def text(value):
    clean = re.sub(r"<[^>]*>|\(https?://[^\s)]*\)|https?://\S+", " ", str(value or ""))
    return " ".join(unescape(clean).split())


def url(value):
    value = str(value or "").strip().replace("\\,", ",")
    parsed = urlparse(value)
    return value if parsed.scheme in ("http", "https") and parsed.hostname else ""


def locate(place, coords, region="pittsburgh"):
    if re.search(
        r"sign in to download|location.*private|\b(?:UPJ|Johnstown|Bradford|Greensburg|Titusville)\b",
        place,
        re.IGNORECASE,
    ):
        return None
    if (not coords or not all(coords)) and region == "pittsburgh":
        coords = next(
            (
                p
                for key, p in VENUES.items()
                if re.search(r"\b" + re.escape(key) + r"\b", place.lower())
            ),
            None,
        )
    if coords and all(coords):
        lat, lng = map(float, coords)
        area = REGIONS[region]
        if region == "pittsburgh":
            inside = 40.428 < lat < 40.462 and -79.975 < lng < -79.920
        else:
            inside = km((lat, lng), area["center"]) <= area["radius"]
        if inside:
            return lat, lng
    return None


FOOD = r"(?:food|meals?|pizza|lunch|dinner|breakfast|bagels?|snacks?|cookies?|coffee|donuts?|doughnuts?|refreshments|sandwiches|ice cream|brunch|drinks|tacos|tea|pastries|hot chocolate|beverages)\b"


def food_label(description):
    """Admission and food are different. Keep ambiguous offers out of Free food."""
    s = description.lower().replace("–", "-").replace("’", "\x27")
    if re.search(
        r"\b(?:no|without|not|isn't|aren't)\s+(?:(?:free|complimentary)\s+)?"
        + FOOD
        + r"|\b(?:not free|for (?:purchase|sale)|free food (?:is )?not|not providing|not provide|no food|not included|purchase required|bring your own|while paying|with (?:paid |museum )?admission|buy one|free of|gluten[ -]free|dairy[ -]free)\b"
        r"|\b" + FOOD + r".{0,20}\b(?:not|won't|isn't|aren't)\b|\$[1-9]",
        s,
    ):
        return ""
    if re.search(
        r"\b(?:free|complimentary)\s+(?:(?:hot|light|fresh|boxed|continental)\s+)?"
        + FOOD
        + r"|\b"
        + FOOD
        + r"\s+(?:(?:will be|is|are|provided|served|available)\s+){1,3}(?:free|complimentary|at no cost|for free)\b",
        s,
    ):
        return "Free food"
    if re.search(
        r"\b"
        + FOOD
        + r"\s+(?:(?:will be|is|are|being)\s+)?(?:provided|included|served|available)\b"
        r"|\b(?:guests|attendees|students|participants) (?:will )?receive (?:a )?(?:delicious |holiday |hot )*"
        + FOOD
        + r"|\b(?:provid(?:e|ing)|serv(?:e|ing)|enjoy|join us for)\s+(?:a |some |light )?"
        + FOOD,
        s,
    ):
        return "Food provided"
    return ""


# What people come looking for. An event can carry several of these. Titles use the
# broad pattern. Descriptions only count for networking and career, and only with
# phrases that rarely mean anything else.
INTERESTS = (
    (
        "Networking",
        r"network|mixer|meet[- ](?:and|&)[- ]greet|meet ?up|happy hour|alumni|coffee chats?|reception|mingle",
        r"networking|network with|mixer|meet[- ](?:and|&)[- ]greet|happy hour|coffee chats?|mingle with",
    ),
    (
        "Career",
        r"career|recruit(?:ing|ers?|ment fair)?\b|info(?:rmation)? session|employer|internship|job fair|hiring|r[eé]sum[eé]|mock interview|industry night|startup|entrepreneur",
        r"career fair|career development|recruiters|employers|internships?\b|job opportunit|r[eé]sum[eé] review|hiring managers",
    ),
    (
        "Talks",
        r"lecture|seminar|talk\b|talks\b|colloqui|symposium|panel|workshop|conference|speaker|keynote|fireside|forum|book (?:launch|talk)|defense",
        None,
    ),
    ("Social", r"party|social|game night|board games?|picnic|celebrat|festival|trivia|karaoke|potluck|brunch|gathering|bond", None),
    ("Arts", r"music|concert|exhibit|film|screening|dance|theat(?:er|re)|performance|museum|gallery|recital|choir|orchestra|\bart\b|\barts\b", None),
    ("Wellness", r"yoga|meditat|wellness|well-being|fitness|mindful|run club|support group|self-care", None),
)


def interests(title, summary=""):
    found = []
    for label, in_title, in_summary in INTERESTS:
        if re.search(in_title, title, re.IGNORECASE) or (
            in_summary and re.search(in_summary, summary, re.IGNORECASE)
        ):
            found.append(label)
    return found


def kind(title):
    for label, pattern in (
        ("Social", r"game|social|gathering|coffee|party|picnic|mixer|breakfast"),
        (
            "Wellness",
            r"fitness|health|meditation|yoga|wellness|clinic\b|well-being|support group",
        ),
        (
            "Arts",
            r"music|concert|exhib|museum|art\b|film|dance|festival|chapel|wintertide|performance",
        ),
        (
            "Learning",
            r"seminar|lecture|learn|training|colloqui|research|ph\.?d|defense|study|talk|workshop|publishing|thesis|symposium",
        ),
    ):
        if re.search(pattern, title, re.IGNORECASE):
            return label
    return "Campus"


def local(value):
    if not isinstance(value, datetime):
        return datetime.combine(value, time.min, ET)
    return value.astimezone(ET) if value.tzinfo else value.replace(tzinfo=ET)


def event(
    campus,
    title,
    place,
    coords,
    start,
    end,
    link,
    summary="",
    image="",
    all_day=False,
    region="pittsburgh",
):
    title, place, link = text(title), text(place), url(link)
    point = locate(place, coords, region)
    if not (title and place and point and start and link):
        return
    start = local(start)
    if all_day:
        start = local(start.date())
    stop = local(end) if end else None
    if all_day and (not stop or stop <= start):
        stop = start + timedelta(days=1)
    if not all_day and stop and stop <= start:
        stop = None
    summary = text(str(summary).split("---\nEvent Details:")[0])
    key = f"{title.lower()}-{start.isoformat()}-{point[0]:.4f}-{point[1]:.4f}"
    food = food_label(title + ". " + summary)
    note = ""
    if food:
        for sentence in re.split(r"(?<=[.!?])\s+", summary):
            if food_label(sentence) == food:
                note = (
                    sentence
                    if len(sentence) <= 120
                    else sentence.split(",")[0][:110] + "…"
                )
                break
    return {
        "id": hashlib.sha256(key.encode()).hexdigest()[:16],
        "campus": campus,
        "title": title,
        "venue": place,
        "lat": point[0],
        "lng": point[1],
        "start": start.isoformat(),
        "end": stop.isoformat() if stop else None,
        "allDay": bool(all_day),
        "url": link,
        "image": url(image),
        "category": kind(title),
        "tags": interests(title, summary),
        "food": food,
        "foodNote": note,
        "summary": summary[:600],
    }


def localist(base, campus, region):
    """Any Localist calendar: the public JSON API, 14 days ahead, in-person only."""
    for page in range(1, 9):
        path = f"{base}/api/2/events?days={DAYS}&pp=100"
        payload = json.loads(get(path + (f"&page={page}" if page > 1 else "")))
        for entry in payload["events"]:
            e = entry["event"]
            if (
                e.get("private")
                or e.get("experience") == "virtual"
                or e.get("status") != "live"
            ):
                continue
            geo = e.get("geo") or {}
            place = ", ".join(
                filter(None, (e.get("location_name"), e.get("room_number")))
            )
            for item in e.get("event_instances", []):
                instance = item["event_instance"]
                if not instance.get("start") or instance.get("canceled"):
                    continue
                yield event(
                    campus,
                    e["title"],
                    place,
                    (geo.get("latitude"), geo.get("longitude")),
                    datetime.fromisoformat(instance["start"]),
                    datetime.fromisoformat(instance["end"])
                    if instance.get("end")
                    else None,
                    e.get("localist_url"),
                    e.get("description_text") or e.get("description"),
                    e.get("photo_url"),
                    instance.get("all_day"),
                    region,
                )
        if not payload.get("page", {}).get("next_page"):
            break


def pitt():
    return localist("https://calendar.pitt.edu", "Pitt", "pittsburgh")


def complete(data):
    """Some feeds stop mid-file. Keep every finished event and close the calendar."""
    if b"END:VCALENDAR" in data[-200:]:
        return data
    end = data.rfind(b"END:VEVENT")
    if end < 0:
        return data
    return data[: end + len(b"END:VEVENT")] + b"\r\nEND:VCALENDAR\r\n"


def calendar_events(source, campus, today, region="pittsburgh"):
    for e in Calendar.from_ical(complete(get(source))).walk("VEVENT"):
        if str(e.get("status", "")).upper() == "CANCELLED" or not e.get("DTSTART"):
            continue
        start = e.decoded("DTSTART")
        if local(start).date() >= today + timedelta(days=DAYS):
            continue
        end = e.decoded("DTEND") if e.get("DTEND") else None
        if local(end or start).date() < today:
            continue
        coords = e.decoded("GEO") if e.get("GEO") else None
        image = e.get("X-LIVEWHALE-IMAGE") or e.get("ATTACH")
        if isinstance(image, list):
            image = image[0]
        yield event(
            campus,
            e.get("summary"),
            e.get("location"),
            coords,
            start,
            end,
            e.get("URL"),
            e.get("description", ""),
            image,
            not isinstance(start, datetime),
            region,
        )


def museum():
    data = json.loads(
        get("https://carnegiemnh.org/wp-json/tribe/events/v1/events?per_page=50")
    )
    for e in data["events"]:
        if (
            e.get("status") != "publish"
            or e.get("virtual")
            or e.get("event_status") == "canceled"
        ):
            continue
        desc = text(e.get("description"))
        venue = e.get("venue") or {}
        if venue.get("venue") not in (
            "At the Museum",
            None,
            "Carnegie Museum of Natural History",
        ):
            continue
        if not venue and not re.search(
            r"Where:?\s+(?:Carnegie Museum of Natural History|Carnegie Music Hall|At the Museum)",
            desc,
            re.IGNORECASE,
        ):
            continue
        yield event(
            "Nearby",
            e["title"],
            "Carnegie Museum of Natural History",
            None,
            datetime.fromisoformat(e["utc_start_date"]).replace(tzinfo=timezone.utc),
            datetime.fromisoformat(e["utc_end_date"]).replace(tzinfo=timezone.utc),
            e["url"],
            desc,
            (e.get("image") or {}).get("url"),
            e.get("all_day"),
        )


def livewhale(base, campus, region):
    return lambda today: calendar_events(f"{base}/live/ical/events", campus, today, region)


def localist_source(base, campus, region):
    return lambda today: localist(base, campus, region)


# name: (home page, loader(today), region)
SOURCES = {
    "Pitt Calendar": ("https://calendar.pitt.edu/", lambda today: pitt(), "pittsburgh"),
    "CMU Events": (
        "https://events.cmu.edu/",
        lambda today: calendar_events(
            "https://events.cmu.edu/live/ical/events", "CMU", today
        ),
        "pittsburgh",
    ),
    "TartanConnect": (
        "https://tartanconnect.cmu.edu/",
        lambda today: calendar_events(
            "https://tartanconnect.cmu.edu/ical/tepper/ical_tepper.ics", "CMU", today
        ),
        "pittsburgh",
    ),
    "Pitt Experience": (
        "https://experience.pitt.edu/",
        lambda today: calendar_events(
            "https://experience.pitt.edu/ical/pitt/ical_pitt.ics", "Pitt", today
        ),
        "pittsburgh",
    ),
    "Carnegie Museum of Natural History": (
        "https://carnegiemnh.org/events/",
        lambda today: museum(),
        "pittsburgh",
    ),
}

# Other cities: university calendars on Localist or LiveWhale with public feeds.
for name, base, kind_, campus, region in (
    ("NYU Events", "https://events.nyu.edu", "livewhale", "NYU", "new-york"),
    ("MIT Events", "https://calendar.mit.edu", "localist", "MIT", "boston"),
    ("Northeastern Events", "https://calendar.northeastern.edu", "localist", "Northeastern", "boston"),
    ("Stanford Events", "https://events.stanford.edu", "localist", "Stanford", "bay-area"),
    ("Berkeley Events", "https://events.berkeley.edu", "livewhale", "Berkeley", "bay-area"),
    ("UChicago Events", "https://events.uchicago.edu", "livewhale", "UChicago", "chicago"),
    ("USC Events", "https://calendar.usc.edu", "localist", "USC", "los-angeles"),
    ("GW Events", "https://calendar.gwu.edu", "localist", "GW", "washington-dc"),
    ("UT Austin Events", "https://calendar.utexas.edu", "localist", "UT Austin", "austin"),
    ("Rice Events", "https://events.rice.edu", "livewhale", "Rice", "houston"),
    ("Brown Events", "https://events.brown.edu", "livewhale", "Brown", "providence"),
    ("Cornell Events", "https://events.cornell.edu", "localist", "Cornell", "ithaca"),
    ("CU Boulder Events", "https://calendar.colorado.edu", "localist", "CU Boulder", "boulder"),
    ("FIU Events", "https://calendar.fiu.edu", "localist", "FIU", "miami"),
):
    loader = (livewhale if kind_ == "livewhale" else localist_source)(base, campus, region)
    SOURCES[name] = (base + "/", loader, region)

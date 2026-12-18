"""Public, in-person campus calendar adapters for US cities. No user credentials or geocoding."""

import base64
import hashlib
import json
import math
import re
import ssl
import threading
from time import sleep
from datetime import datetime, time, timedelta, timezone
from html import unescape
from urllib.error import URLError
from urllib.parse import parse_qsl, urlparse
from urllib.request import HTTPRedirectHandler, HTTPSHandler, Request, build_opener
from zoneinfo import ZoneInfo

import certifi
from dateutil.rrule import rrulestr
from icalendar import Calendar

if __package__:
    from . import civic, community, nyc, programs, universities
    from .regions import DIRECTORY, FEEDS, REGIONS, zone
else:
    import civic
    import community
    import nyc
    import programs
    import universities
    from regions import DIRECTORY, FEEDS, REGIONS, zone

ET = ZoneInfo("America/New_York")
DAYS = 14
CITY_KM = 8
# Several schools share the same provider. Bound parallelism across hostnames.
LOCALIST_SLOTS = threading.BoundedSemaphore(3)
TRANSIENT_HTTP = universities.TRANSIENT_HTTP
TLS = ssl.create_default_context()
# Some local Python builds lack intermediate certificates that university servers rely on.
TLS.load_verify_locations(certifi.where())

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
    "the andy warhol museum": (40.4483755, -80.0024907),
    "carnegie museum of natural history": (40.443283, -79.950223),
}


class RestrictedCalendar(ValueError):
    """An authentication wall must never be followed or cached."""


PRIVATE_HOSTS = {"tartanconnect.cmu.edu", "experience.pitt.edu", "my.princeton.edu"}
AUTH_PATH = re.compile(r"(?:^|[/_.-])(?:sign[-_]?in|log[-_]?in|sso|saml2?|shibboleth|oauth2?|weblogin|web_login|cas)(?:$|[/_.-])", re.I)
PRIVATE_TEXT = re.compile(
    r"\b(?:private (?:event|meeting|session|gathering)|(?:invitation|invite|members?|internal)[ -]only|"
    r"by invitation|closed to the public|(?:access|attendance) (?:is )?restricted to|"
    r"must (?:be (?:a |an )?(?:current )?(?:\w+ )?(?:student|member)|log in|sign in)|"
    r"(?:log[ -]?in|sign[ -]?in) (?:with|using|to (?:see|view|access|download|register)|is required|required)|"
    r"(?:campus|university|andrew|net) ?(?:id|account) (?:is )?required|"
    r"(?:faculty|students?|staff) only)\b", re.I,
)


# Libraries and museums post their holiday hours as events ("Library Closed: Christmas Eve").
# The closure word has to end the phrase, so "Closing Reception", "Closed-Loop Control",
# "Library Closed Stacks" and "Closing Early Literacy Gaps" stay.
_ENDS = r"(?=\s+for\b|\s*[–—:!.(]|\s+-\s|\s*$)"
CLOSURE = re.compile(
    rf"^\W*closed{_ENDS}|\b(?:library|museum|branch|building|center|centre|office|gallery)s? "
    rf"(?:is |are |will be )?closed{_ENDS}|\bclos(?:ed|ing) early{_ENDS}|"
    rf"\b(?:holiday|christmas|thanksgiving|new year'?s?)(?: (?:eve|day))? (?:closing|closure){_ENDS}",
    re.I,
)


def restricted_link(parsed):
    host = (parsed.hostname or "").lower().rstrip(".")
    return (host in PRIVATE_HOSTS or AUTH_PATH.search(host) or AUTH_PATH.search(parsed.path)
            or any(AUTH_PATH.search(key) for key, _ in parse_qsl(parsed.query)))


class PublicRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if restricted_link(urlparse(newurl)):
            raise RestrictedCalendar("Private calendar redirect")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


# No cookie jar, browser profile, login handler or organization credentials.
urlopen = build_opener(PublicRedirect(), HTTPSHandler(context=TLS)).open


def get(url):
    if restricted_link(urlparse(url)):
        raise RestrictedCalendar("Restricted calendar")
    request = Request(
        url, headers={"User-Agent": "EduEat/1.1 (campus calendars; https://github.com/Jo85dingzhen/Edu-Eat)"}
    )
    for attempt in range(2):
        try:
            with urlopen(request, timeout=16) as response:
                data = response.read(9_000_001)
            break
        except (URLError, TimeoutError) as error:
            if attempt or getattr(error, "code", 500) not in TRANSIENT_HTTP:
                raise
            sleep(1)
    if len(data) > 9_000_000:
        raise ValueError("calendar too large")
    if data.lstrip().startswith(b"<") and re.search(
        rb"""<(?:input\b[^>]+type=["']password["']|title\b[^>]*>\s*(?:sign in|log ?in|authentication required)\b)""",
        data[:160000], re.I,
    ):
        raise RestrictedCalendar("Sign-in page")
    return data


# Public descriptions sometimes include a separate online meeting password,
# email address or phone number. Keep them on the organizer's page.
CONTACT = re.compile(
    r"[\w.+-]+@[\w.-]+\.\w+|"
    r"(?<!\d)(?:\+?1[-. ]?)?\(?\d{3}\)?[-. ]?\d{3}[-. ]\d{4}(?!\d)|"
    r"\b(?:passcode|password|meeting\s*(?:id|number)|webinar\s*id|dial.in code)\b.*",
    re.I,
)


def text(value):
    plain = unescape(str(value or ""))
    plain = re.sub(r"<[^>]*>|\(https?://[^\s)]*\)|(?:https?://|(?:[\w.-]+\.)?zoom\.us/)\S+", " ", plain, flags=re.I)
    return " ".join(CONTACT.sub(" ", plain).split()).strip(" ,;|")


def url(value):
    value = str(value or "").strip().replace("\\,", ",")
    try:
        parsed = urlparse(value)
        if not parsed.hostname or parsed.scheme not in ("http", "https") or parsed.username is not None:
            return ""
        if restricted_link(parsed) or "\\" in value or any(ord(char) < 32 for char in value):
            return ""
        if any(re.search("token|signature|secret|password|passcode|^pwd$|api.?key|access.?key|^auth$", key, re.I)
               for key, _ in parse_qsl(parsed.query)):
            return ""
        if re.search(r"(^|\.)(zoom\.us|meet\.google\.com|teams\.microsoft\.com)$", parsed.hostname):
            return ""
    except ValueError:
        return ""
    return value.replace("http://engineering.nyu.edu/", "https://engineering.nyu.edu/")


def words(value):
    return " ".join(re.sub(r"[^\w]+", " ", value.casefold()).split())


def vague(place, region, campus):
    """A pin for "University of Louisville" or "campus" is the whole campus, not a venue."""
    school = DIRECTORY.get(REGIONS.get(region, {}).get("campuses", {}).get(campus), {})
    names = {"campus", "main campus", "on campus", words(campus), words(school.get("city", "")),
             words(school.get("name", "")), words(school.get("name", "").split("-")[0]),
             *(words(a) for a in school.get("aliases", "").split("|"))}
    return words(place) in names - {""}


def locate(place, coords, region="pittsburgh", campus=""):
    if re.search(
        r"(?:log[ -]?in|sign[ -]?in|register|rsvp) to (?:download|access|see|view|reveal|receive)|"
        r"(?:location|address|venue).*(?:private|hidden|approval|shared (?:later|once)|(?:after|upon) (?:registration|rsvp))|"
        r"\b(?:private (?:location|address|residence)|approved guests|undisclosed location)\b|"
        r"^(?:virtual|online|zoom|webinar|TBD|TBA|TBC|to be announced|to be determined|undisclosed|unknown|N/A)\b",
        place,
        re.IGNORECASE,
    ):
        return None
    if region == "pittsburgh" and re.search(r"\b(?:UPJ|Johnstown|Bradford|Greensburg|Titusville)\b", place, re.I):
        return None
    if campus != "City" and vague(place, region, campus):
        return None
    if (not coords or not all(coords)) and region == "new-york":
        coords = nyc.locate(campus, place)
    if (not coords or not all(coords)) and region == "pittsburgh":
        coords = next(
            (
                p
                for key, p in VENUES.items()
                if re.search(r"\b" + re.escape(key) + r"\b", place.lower())
            ),
            None,
        )
    if not coords or not all(coords):
        coords = universities.venue(campus, place)
    if coords and all(coords):
        try:
            lat, lng = map(float, coords)
        except (ValueError, TypeError):
            return None
        if not (-90 <= lat <= 90 and -180 <= lng <= 180):
            return None
        area = REGIONS[region]
        if campus == "City":
            inside = any(km((lat, lng), DIRECTORY[uid]["center"]) <= CITY_KM for uid in area["campuses"].values())
        elif region == "pittsburgh":
            inside = 40.428 < lat < 40.462 and -79.975 < lng < -79.920
        else:
            inside = km((lat, lng), area["center"]) <= area["radius"]
        if inside:
            return lat, lng
    return None


FOOD = (r"(?:food|groceries|meals?|pizzas?|lunch|dinner|breakfast|bagels?|snacks?|cookies?|coffee|donuts?|doughnuts?"
        r"|refreshments|sandwiches|ice cream|brunch|drinks|tacos|tea|pastries|hot chocolate|beverages|boba|bubble tea"
        r"|burgers?|wings|bbq|barbecue|cupcakes?|cakes?|desserts?|treats|popcorn|candy|fruit|smoothies|sushi|dumplings"
        r"|ramen|noodles|soup|chili|pancakes|waffles|hot dogs|nachos|burritos|muffins|brownies|cider|cocoa|s'?mores"
        r"|chocolates?|matcha|lattes?|patt(?:y|ies)|food samples?)\b")
FOOD_MODIFIERS = r"(?:(?:hot|light|fresh|boxed|continental|vegetarian|holiday|community)\s+){0,2}"
# "Gluten-free" and similar describe the menu, not the price.
DIETARY_FREE = re.compile(r"\b(?:gluten|dairy|nut|peanut|tree nut|sugar|allergen|lactose|egg|soy|meat|alcohol)[ -]free\b")


def food_label(description, *, tagged=False):
    """Admission and food are different. Keep ambiguous offers out of Free food."""
    s = DIETARY_FREE.sub(" ", description.lower().replace("–", "-").replace("’", "\x27"))
    if re.search(
        r"\b(?:no|without|not|isn't|aren't)\s+(?:(?:free|complimentary)\s+)?"
        + FOOD_MODIFIERS
        + FOOD
        + r"|\b(?:not free|for (?:purchase|sale)|free food (?:is )?not|not providing|not provide|no food|not included|purchase required|bring your own|while paying|with (?:paid |museum )?admission|buy one|free of)\b"
        r"|\bwith (?:a |an |the |any |your )?(?:purchase|paid order|drink purchase|ticket purchase)\b"
        r"|\b(?:when|after) you (?:buy|order|purchase|spend)\b"
        r"|\b" + FOOD + r".{0,20}\b(?:not|won't|isn't|aren't)\b|\$[1-9]",
        s,
    ):
        return ""
    if tagged or re.search(
        r"\b(?:free|complimentary)\s+"
        + FOOD_MODIFIERS
        + FOOD
        + r"|\b"
        + FOOD
        + r"\s+(?:(?:will be|is|are|provided|served|available)\s+){1,3}(?:free|complimentary|at no (?:cost|charge)|for free)\b",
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


# What is on offer, in the order the map shows it. Keys are stable; the browser has the labels and icons.
FOOD_ITEMS = (
    ("pizza", r"pizzas?"),
    ("burgers", r"(?:ham|cheese|veggie )?burgers?|sliders"),
    ("tacos", r"tacos?|burritos?|quesadillas?|nachos|empanadas?"),
    ("sandwiches", r"sandwich(?:es)?|subs|hoagies?|wraps|paninis?"),
    ("bbq", r"bbq|barbecue|cookout|hot dogs?|brats?"),
    ("chicken", r"chicken|wings|tenders"),
    ("sushi", r"sushi|poke"),
    ("noodles", r"ramen|pho|noodles?|dumplings?|bao|soup|chili|curry|samosas?"),
    ("salad", r"salads?"),
    ("breakfast", r"breakfast|brunch|pancakes?|waffles?"),
    ("bagels", r"bagels?"),
    ("donuts", r"donuts?|doughnuts?"),
    ("pastries", r"pastr(?:y|ies)|croissants?|muffins?|scones?"),
    ("cookies", r"cookies?|brownies?"),
    ("desserts", r"cakes?|cupcakes?|desserts?|sweets|treats|pies?|s'?mores"),
    ("ice cream", r"ice[- ]cream|gelato|froyo|frozen yogurt|sundaes?"),
    ("candy", r"cand(?:y|ies)|(?<!hot )chocolates?"),
    ("popcorn", r"popcorn"),
    ("fruit", r"fruits?|smoothies?"),
    ("snacks", r"snacks?|chips"),
    ("boba", r"boba|bubble tea|milk tea"),
    ("samples", r"food samples?"),
    ("patties", r"patt(?:y|ies)"),
    ("matcha", r"matcha"),
    ("coffee", r"coffee|espresso|lattes?|tea"),
    ("cocoa", r"hot chocolate|cocoa"),
    ("cider", r"cider"),
    ("refreshments", r"refreshments"),
    ("drinks", r"drinks|beverages|sodas?|lemonade|juice"),
    ("meal", r"lunch|dinner|meals?|food|catered|catering|buffet|potluck|feast"),
)
DIETS = (
    ("Vegetarian", r"vegetarian|veggie options?"),
    ("Vegan", r"vegan"),
    ("Gluten-free", r"gluten[- ]free|\bgf\b options?"),
    ("Dairy-free", r"dairy[- ]free|lactose[- ]free"),
    ("Nut-free", r"(?:peanut|nut)[- ]free"),
    ("Halal", r"halal"),
    ("Kosher", r"kosher"),
)


def menu(title, summary, free_food=False):
    """Name the foods only where the listing offers food, never from unrelated sentences."""
    offers = [title] + [part for part in re.split(r"(?<=[.!?])\s+", summary) if food_label(part)]
    if free_food and len(offers) == 1:
        offers.append(summary)
    text = " ".join(offers).lower()
    foods = [key for key, pattern in FOOD_ITEMS if re.search(r"\b(?:" + pattern + r")\b", text)]
    if len(foods) > 1 and "meal" in foods:
        foods.remove("meal")
    everything = (title + " " + summary).lower()
    diets = [label for label, pattern in DIETS if re.search(r"\b(?:" + pattern + r")\b", everything)]
    return foods[:4], diets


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


def local(value, region="pittsburgh"):
    tz = zone(region)
    if not isinstance(value, datetime):
        return datetime.combine(value, time.min, tz)
    return value.astimezone(tz) if value.tzinfo else value.replace(tzinfo=tz)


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
    free_food=False,
    host="",
):
    """free_food: the organizer tagged the listing with a Free Food perk.
    host: a registered student organization's public name (Engage only), so people can find the club."""
    title, place, link = text(title), text(place), url(link)
    if re.search(r"\b(?:cancelled|canceled|postponed|sold out)\b", title, re.I) or CLOSURE.search(title):
        return
    point = locate(place, coords, region, campus)
    if not (title and place and point and start and link):
        return
    start = local(start, region)
    if all_day:
        start = local(start.date(), region)
    stop = local(end, region) if end else None
    if all_day and (not stop or stop <= start):
        stop = start + timedelta(days=1)
    if not all_day and stop and stop <= start:
        stop = None
    summary = text(str(summary).split("---\nEvent Details:")[0])
    if re.match(r"^(?:\W*)(?:(?:this )?(?:event|program|session) (?:has been |is ))?(?:cancel+ed|postponed|sold out)\b",
                summary, re.I):
        return
    if PRIVATE_TEXT.search(title + " " + summary):
        return
    if campus == "City":
        # Keep contact details out of copied descriptions. Link to the original signup page.
        summary = re.split(r"\b(?:for (?:more )?(?:info(?:rmation)?|details|questions)|contact|please email)\b", summary, maxsplit=1, flags=re.I)[0]
    # Keep saved IDs for existing timed events after switching to regional clocks.
    stamp = start.astimezone(ET) if not all_day else local(start.date())
    key = f"{title.lower()}-{stamp.isoformat()}-{point[0]:.4f}-{point[1]:.4f}"
    category = kind(title)
    if campus == "City" and category == "Campus":
        category = "City"
    food = food_label(title + ". " + summary, tagged=free_food)
    note = ""
    if food:
        for sentence in re.split(r"(?<=[.!?])\s+", summary):
            if food_label(sentence) == food:
                # A truncated lead-in like "Relax…" loses the actual offer.
                if len(sentence) <= 120:
                    note = sentence
                else:
                    clauses = re.split(r"[,;]|(?<=[!?])", sentence)
                    note = next((s.strip() for s in clauses if len(s) <= 120 and food_label(s) == food), "")
                break
        if free_food and not note:
            note = "The organizer lists free food as a perk."
    # A shop's name can mention a different item than the actual giveaway.
    offer_title = "" if link.startswith(nyc.FREE_NYC + "/") else title
    foods, diets = menu(offer_title, summary, free_food) if food else ([], [])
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
        "category": category,
        "tags": interests(title, summary),
        "food": food,
        "foodNote": note,
        "foods": foods,
        "diets": diets,
        "host": text(host)[:80],
        "summary": summary[:600],
    }


def localist(base, campus, region):
    """Any Localist calendar: the public JSON API, 14 days ahead, in-person only."""
    for page in range(1, 9):
        path = f"{base}/api/2/events?days={DAYS}&pp=100"
        with LOCALIST_SLOTS:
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
                    free_food=any(text(tag).casefold() == "free food" for tag in e.get("tags") or []),
                )
        if not payload.get("page", {}).get("next_page"):
            break


def pitt():
    for row in localist("https://calendar.pitt.edu", "Pitt", "pittsburgh"):
        # The 2026 calendar description says 2025. Pittwire and community.pitt.edu/2026CDAP
        # confirm the actual day, free meal and seating cutoff. Keep Localist cancellation checks.
        if (row and row["url"] == "https://calendar.pitt.edu/event/2026-christmas-day-at-pitt"
                and row["start"] == "2026-12-25T10:30:00-05:00" and row["end"] == "2026-12-25T14:30:00-05:00"
                and row["venue"] == "Litchfield Towers, The Eatery" and "Dec. 25, 2025" in row["summary"]
                and row["food"] == "Food provided"):
            note = "Free hot holiday meal for all guests. No registration required."
            row.update(url="https://www.pittwire.pitt.edu/features-articles/2026/12/10/christmas-day-community-meal-gifts",
                       food="Free food", foodNote=note, summary=note + " Enter at 3990 Fifth Ave. "
                       "Arrive before 1:30 pm for seating. Takeout only from 1:30 to 2:30 pm.")
        yield row


def complete(data):
    """Some feeds stop mid-file. Keep every finished event and close the calendar."""
    if b"END:VCALENDAR" in data[-200:]:
        return data
    end = data.rfind(b"END:VEVENT")
    if end < 0:
        return data
    return data[: end + len(b"END:VEVENT")] + b"\r\nEND:VCALENDAR\r\n"


def categories(e):
    values = e.get("categories") or []
    return " | ".join(v.to_ical().decode() for v in (values if isinstance(values, list) else [values]))


# Facilities calendars post building work (fire alarm tests, elevator outages) as events.
NOTICES = re.compile(r"\bdisruptions and outages\b", re.I)


def calendar_events(source, campus, today, region="pittsburgh", link=None, *, library=None):
    """link(e): the event page, for feeds that leave URL out (Communico)."""
    for e in Calendar.from_ical(complete(get(source))).walk("VEVENT"):
        if (str(e.get("status", "")).upper() in {"CANCELED", "CANCELLED"}
                or str(e.get("class", "PUBLIC")).upper() != "PUBLIC"
                or not e.get("DTSTART") or NOTICES.search(categories(e))):
            continue
        start = e.decoded("DTSTART")
        if local(start, region).date() >= today + timedelta(days=DAYS):
            continue
        end = e.decoded("DTEND") if e.get("DTEND") else None
        if local(end or start, region).date() < today:
            continue
        try:
            coords = e.decoded("GEO") if e.get("GEO") else None
        except (ValueError, TypeError):
            continue
        # Communico writes an all-day item as 00:00 to 23:59 local time.
        if (isinstance(start, datetime) and isinstance(end, datetime) and local(start, region).time() == time.min
                and local(end, region).time() >= time(23, 59) and local(end, region).date() == local(start, region).date()):
            start, end = local(start, region).date(), None
        image = e.get("X-LIVEWHALE-IMAGE") or e.get("ATTACH")
        if isinstance(image, list):
            image = image[0]
        # Communico writes "Branch - Room", or "Branch -" when no room is set.
        place = re.sub(r"\s+-\s*$", "", str(e.get("location") or ""))
        if library:
            site = library(place)
            if not site:
                continue
            place, coords = site
        yield event(
            campus,
            e.get("summary"),
            place,
            coords,
            start,
            end,
            # Sidearm writes "&amp;" into its links. iCal itself writes "&" as is.
            str(e.get("URL") or "").replace("&amp;", "&") or (link(e) if link else ""),
            e.get("description", ""),
            image,
            not isinstance(start, datetime),
            region,
            free_food=any(tag.strip().casefold() == "free food" for tag in re.split(r"[,|]", categories(e))),
        )


def sidearm(base, campus, today, region):
    """A Sidearm Sports athletics site: its all-sports iCal. An away game names another city's
    arena, which matches no campus venue, so only home games reach the map."""
    for row in calendar_events(base + "/calendar.ashx/calendar.ics?sport_id=0", campus, today, region):
        if row:
            # Links point at the admin host, which redirects to the public site.
            row["url"] = row["url"].replace("://admin.", "://", 1)
            yield row


def communico(host, ages, today, region):
    """A public library calendar on Communico: its iCal export, with each branch's GEO.
    The export leaves out event links and ignores "days", so calendar_events cuts the window."""
    query = {"feedType": "ical", "filters": {"location": ["all"], "ages": list(ages), "types": ["all"],
                                             "tags": [], "term": "", "days": DAYS}}
    feed = f"https://{host}/feeds?data=" + base64.b64encode(json.dumps(query).encode()).decode()
    return calendar_events(feed, "City", today, region,
                           link=lambda e: f"https://{host}/event/{e['UID']}" if e.get("UID") else "")


def listed(value):
    return value if isinstance(value, list) else [value] if value else []


def occurrences(e, start, first, last):
    """Start times of a Modern Events Calendar entry in [first, last): RRULE and RDATE dates
    minus EXDATE. MEC writes RRULE UNTIL as the local end time with a "Z" ("Read with Dogs!",
    15:30 to 16:30, ends UNTIL=20261229T163000Z), so UNTIL is read as local time here."""
    times = {start}
    if e.get("RRULE") and isinstance(start, datetime):
        rule = e["RRULE"].to_ical().decode()
        until = re.search(r"UNTIL=(\d{8})(?:T(\d{6}))?Z?", rule)
        rule = re.sub(r";?UNTIL=[^;]*", "", rule).lstrip(";")
        try:
            times = set(rrulestr(rule, dtstart=start).between(first, last, inc=True))
        except (ValueError, TypeError):
            pass
        if until:
            stop = datetime.strptime(until.group(1) + (until.group(2) or "235959"), "%Y%m%d%H%M%S")
            stop = stop.replace(tzinfo=start.tzinfo) if start.tzinfo else stop
            times = {t for t in times if t <= stop}
    for dates in listed(e.get("RDATE")):
        times.update(d.dt for d in dates.dts if isinstance(d.dt, type(start)))
    skipped = {d.dt.date() if isinstance(d.dt, datetime) else d.dt for dates in listed(e.get("EXDATE")) for d in dates.dts}
    days = lambda t: t.date() if isinstance(t, datetime) else t
    return sorted(t for t in times if days(t) not in skipped and first.date() <= days(t) < last.date())


# Missoula Public Library's downtown building: the schema.org Place geo on its home page,
# inside the city's parcel for 455 E Main St.
MISSOULA_LIBRARY = (46.869614191250534, -113.9895245729844)


def missoula_library(today):
    """Missoula Public Library's public Modern Events Calendar iCal, downtown programs only.
    A repeating program is one VEVENT with an RRULE, so each date in the window is listed."""
    first = local(today, "missoula")
    last = first + timedelta(days=DAYS)
    seen = set()
    for e in Calendar.from_ical(complete(get("https://www.missoulapubliclibrary.org/?mec-ical-feed=1"))).walk("VEVENT"):
        place = str(e.get("location") or "")
        if (not e.get("DTSTART") or str(e.get("status", "")).upper() in {"CANCELED", "CANCELLED"}
                or str(e.get("class", "PUBLIC")).upper() != "PUBLIC"
                or not re.search(r"\b455 E\.? Main\b|\bMissoula Public Library\b", place, re.I)
                or re.search(r"\b(?:due|deadline)\W*$", str(e.get("summary") or ""), re.I)):
            continue
        start = e.decoded("DTSTART")
        end = e.decoded("DTEND") if e.get("DTEND") else None
        # A series saved as a zero-length entry at midnight is a placeholder, not a program time.
        if isinstance(start, datetime) and end == start and start.time() == time.min:
            continue
        length = end - start if end else None
        if length and length > timedelta(days=3):
            continue  # reading challenges and other long runs
        for when in occurrences(e, start, first, last):
            if (e.get("summary"), when) in seen:
                continue
            seen.add((e.get("summary"), when))
            yield event("City", e.get("summary"), place, MISSOULA_LIBRARY, when, when + length if length else None,
                        e.get("URL"), e.get("description", ""), "", not isinstance(when, datetime), "missoula")


# The Edith B. Siegrist Vermillion Public Library, 18 Church St: the label point of its footprint
# in the City of Vermillion's building layer (Building_Footprints_View_Layer_Only, OBJECTID 1817).
VERMILLION_LIBRARY = {"Edith B Siegrist Vermillion Public Library": (42.778618, -96.930373)}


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
            "City",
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
}

def tribe(base, campus, today, region):
    """Public WordPress Events Calendar listings, including campus-specific building names."""
    last = today + timedelta(days=DAYS - 1)
    for page in range(1, 6):
        query = f"per_page=50&start_date={today}&end_date={last}%2023:59:59&page={page}"
        payload = json.loads(get(f"{base}/wp-json/tribe/events/v1/events?{query}"))
        for row in payload["events"]:
            if (row.get("status") != "publish" or row.get("virtual")
                    or row.get("event_status") in {"canceled", "cancelled", "postponed"}):
                continue
            venue = row.get("venue")
            if not isinstance(venue, dict):
                continue
            location = venue.get("venue") or venue.get("address")
            if not location or not row.get("utc_start_date"):
                continue
            point = (venue.get("geo_lat"), venue.get("geo_lng"))
            if not all(point) and region == "new-york":
                point = nyc.locate(campus, text(venue.get("address")))
            start = datetime.fromisoformat(row["utc_start_date"]).replace(tzinfo=timezone.utc)
            end = row.get("utc_end_date")
            end = datetime.fromisoformat(end).replace(tzinfo=timezone.utc) if end else None
            if row.get("all_day") and end:
                # Tribe reports an inclusive 23:59:59, unlike iCalendar's exclusive midnight.
                end = local(end, region)
                if end.time() != time.min:
                    end = end.date() + timedelta(days=1)
            image = row.get("image") or {}
            yield event(
                campus, row["title"], location, point, start, end, row.get("url"),
                row.get("description"), image.get("url") if isinstance(image, dict) else "",
                row.get("all_day"), region,
            )
        if page >= int(payload.get("total_pages") or 1):
            break


def trumba(slug, campus, region, branches=None, host="www.trumba.com"):
    """Trumba and its successor, 25Live Publisher (same JSON). Coordinates come only from the
    organizer's public location link; otherwise locate() tries the school's published buildings."""
    for row in json.loads(get(f"https://{host}/calendars/{slug}.json")):
        if row.get("canceled") or row.get("reservationFull") or row.get("locationType") == "Online":
            continue
        location = row.get("location") or ""
        point = re.search(r"[?&]q=(-?\d+\.\d+),(-?\d+\.\d+)", location)
        coords = point.groups() if point else None
        if branches:
            branch = re.search(r'https://www\.spl\.org(/hours-and-locations/[-a-z]+)', location)
            coords = branches.get(branch[1]) if branch else None
        if slug == "university-of-utah":
            coords = universities.venue(campus, text(location))
        if slug == "smithsonian-events":
            coords = civic.SMITHSONIAN.get(location)
            room = next((text(f["value"]) for f in row.get("customFields", []) if f["label"] == "Event Location"), "")
            if room:
                location += ", " + room
        if not row.get("startDateTime"):
            continue
        yield event(
            campus, row["title"], location, coords,
            datetime.fromisoformat(row["startDateTime"]),
            datetime.fromisoformat(row["endDateTime"]) if row.get("endDateTime") else None,
            row.get("permaLinkUrl"), row.get("description"), (row.get("eventImage") or {}).get("url"),
            row.get("allDay"), region,
        )


ENGAGE_IMAGES = "https://se-images.campuslabs.com/clink/images/"


def engage(base, campus, today, region):
    """Public Campus Labs Engage listings, the search behind each school's public events page.

    Unlike the iCal export, it carries the organizer's Free Food perk.
    """
    tz = zone(region)
    first, last = (datetime.combine(day, time.min, tz).astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
                   for day in (today, today + timedelta(days=DAYS)))
    query = (f"endsAfter={first}&startsBefore={last}&orderByField=startsOn&orderByDirection=ascending"
             "&status=Approved&take=100&query=")
    for skip in range(0, 500, 100):
        rows = json.loads(get(f"{base}/api/discovery/event/search?{query}&skip={skip}"))["value"]
        for row in rows:
            if (row.get("visibility") != "Public" or row.get("status") != "Approved"
                    or not re.fullmatch(r"\d+", str(row.get("id"))) or not row.get("startsOn")):
                continue
            start = datetime.fromisoformat(row["startsOn"])
            end = datetime.fromisoformat(row["endsOn"]) if row.get("endsOn") else None
            # Week-long drives and semester-long applications are not something to drop in on.
            if end and end - start > timedelta(days=3):
                continue
            image = row.get("imagePath") or ""
            yield event(
                campus, row.get("name"), row.get("location") or "", (row.get("latitude"), row.get("longitude")),
                start, end, f"{base}/event/{row['id']}", row.get("description"),
                ENGAGE_IMAGES + image + "?preset=med-w" if re.fullmatch(r"[\w-]+\.(?:png|jpe?g|gif|webp)", image, re.I) else "",
                region=region, free_food="Free Food" in (row.get("benefitNames") or []),
                host=row.get("organizationName") or "",
            )
        if len(rows) < 100:
            break


def engage_source(base, campus, region):
    def load(today):
        try:
            return list(engage(base, campus, today, region))
        except RestrictedCalendar:
            raise
        except (ValueError, KeyError, TypeError):
            # The search format changed. The public iCal export has no perks but still works.
            return list(calendar_events(base + "/events.ics", campus, today, region))

    return base + "/events", load, region


def columbia(today, medical):
    for title, place, coords, start, end, link, all_day in nyc.columbia(get, today, DAYS, medical):
        yield event("Columbia", title, place, coords, start, end, link, all_day=all_day, region="new-york")


def public_feed(host, provider, campus, region):
    base = "https://" + host
    if provider == "localist":
        return base + "/", lambda today: localist(base, campus, region), region
    if provider == "livewhale":
        return base + "/", lambda today: calendar_events(base + "/live/ical/events", campus, today, region), region
    # Campus Labs Engage, on its own domain ("clubs") or under campuslabs.com/engage.
    if provider == "clubs":
        return engage_source(base, campus, region)
    if provider == "engage":
        return engage_source(base + "/engage", campus, region)
    if provider == "tribe":
        return base + "/events/", lambda today: tribe(base, campus, today, region), region
    if provider == "law":
        return nyc.LAW, lambda today: columbia(today, False), region
    if provider in universities.CUSTOM_FEEDS:
        home, adapter = universities.CUSTOM_FEEDS[provider]

        def load(today):
            for row in adapter(get, base, today, DAYS):
                yield event(campus, region=region, **row)

        return base + home, load, region
    if provider.startswith("libcal:"):
        cid = provider.split(":")[1]
        feed = f"{base}/ical_subscribe.php?src=p&cid={cid}"

        def workshops(today):
            for row in calendar_events(feed, campus, today, region):
                if row and re.fullmatch(re.escape(base) + r"/(?:event/[0-9]+|calendar/[\w-]+/[\w-]+)", row["url"]):
                    yield row

        return base + "/calendar?cid=" + cid, workshops, region
    if provider == "utah":
        return base + "/", lambda today: trumba("university-of-utah", campus, region), region
    if provider.startswith("ics:"):
        # A public iCal file on the school's own site, such as "ics:/feed/events.ics".
        home = base + ("/upcoming/" if campus == "UCF" else "/events")
        return home, lambda today: calendar_events(base + provider[4:], campus, today, region), region
    if provider == "sidearm":
        return base + "/calendar", lambda today: sidearm(base, campus, today, region), region
    if provider.startswith(("trumba:", "25live:")):
        kind, slug = provider.split(":", 1)
        publisher = "www.trumba.com" if kind == "trumba" else "25livepub.collegenet.com"
        return base + "/", lambda today: trumba(slug, campus, region, host=publisher), region
    raise ValueError(provider)


SOURCE_CAMPUS = {
    "Pitt Calendar": "Pitt", "CMU Events": "CMU",
    "Columbia Irving Medical Center": "Columbia", "NYU Engage": "NYU",
}
for region_id, _, school, provider, host in FEEDS:
    name = {
        "law": "Columbia Law", "penn_museum": "Penn Museum", "ucla": "UCLA Community",
        "princeton": "Princeton University Concerts",
        "libcal:214": "Dartmouth Libraries", "libcal:17691": "Dartmouth Reproducible Research",
        "libcal:18342": "Dartmouth Writing Program",
    }.get(provider, school + (" Athletics" if provider == "sidearm" else " Events"))
    # A school can have an official calendar and separate student-organization listings.
    if provider in ("engage", "clubs") and any(
        f[2] == school and f[3] not in ("engage", "clubs", "sidearm") for f in FEEDS
    ):
        name = school + " Student Orgs"
    if name in SOURCES:
        raise ValueError(f"Duplicate calendar name: {name}")
    SOURCES[name] = public_feed(host, provider, school, region_id)
    SOURCE_CAMPUS[name] = school

SOURCES["Columbia Irving Medical Center"] = (nyc.MED, lambda today: columbia(today, True), "new-york")
SOURCES["Nasher Museum of Art"] = public_feed("nasher.duke.edu", "tribe", "Duke", "durham")
SOURCE_CAMPUS["Nasher Museum of Art"] = "Duke"
SOURCES["NYU Engage"] = engage_source("https://engage.nyu.edu", "NYU", "new-york")


def program_source(home, campus, adapter, region="new-york"):
    def load(today):
        for row in adapter(get, today, DAYS):
            yield event(campus, region=region, **row)
    return home, load, region


SOURCES["CMU Residential Education"] = program_source(programs.CMU_BREAK, "CMU", programs.cmu_break, "pittsburgh")
SOURCE_CAMPUS["CMU Residential Education"] = "CMU"


SOURCES["Barnard Center for Research on Women"] = program_source(nyc.BCRW, "Barnard", nyc.barnard)
SOURCES["The Museum at FIT"] = program_source(nyc.FIT, "FIT", nyc.exhibitions)
SOURCE_CAMPUS.update({"Barnard Center for Research on Women": "Barnard", "The Museum at FIT": "FIT"})


def library_source(metro, site, audiences):
    def load(today):
        for entry in civic.library(get, site, audiences, today, DAYS):
            yield event("City", region=metro, **entry)

    return f"https://{site}.bibliocommons.com/v2/events", load, metro


def libcal_source(region, host, cid, locate_room):
    base = f"https://{host}.libcal.com/"
    feed = base + f"ical_subscribe.php?src=p&cid={cid}"
    return base, lambda today: calendar_events(feed, "City", today, region, library=locate_room), region


CITY_SOURCES = {
    "Hillel JUC · Student dinners": program_source(programs.HILLEL, "City", programs.hillel, "pittsburgh"),
    "ISKCON Chicago": program_source(programs.CHICAGO, "City", programs.chicago, "chicago"),
    "ISKCON Dallas": program_source(programs.DALLAS, "City", programs.dallas, "dallas"),
    "ISKCON Minnesota": program_source(programs.MINNESOTA, "City", programs.minneapolis, "minneapolis"),
    "ISKCON Boston": program_source(programs.BOSTON, "City", programs.boston, "boston"),
    "ISKCON Berkeley": program_source(programs.BERKELEY, "City", programs.berkeley, "bay-area"),
    "Carnegie Library of Pittsburgh · Food events": (
        "https://www.carnegielibrary.org/events/",
        lambda today: (row for row in tribe("https://www.carnegielibrary.org", "City", today, "pittsburgh")
                       if row and row["food"]),
        "pittsburgh",
    ),
    "NYC for FREE · Food and drink": program_source(nyc.FREE_NYC, "City", nyc.popups),
    "ISKCON · 26 Second Avenue": program_source(nyc.KIRTAN, "City", nyc.saturday_program),
    "Howe Library": libcal_source("hanover", "thehowe", 16063, civic.howe_room),
    "Durham County Library": libcal_source("durham", "durhamcountylibrary", 14288, civic.durham_room),
    "Columbia Arts · Off Campus": program_source(nyc.ARTS, "City", nyc.arts),
    "Carnegie Museum of Natural History": (
        "https://carnegiemnh.org/events/",
        lambda today: museum(),
        "pittsburgh",
    ),
    "Pittsburgh Parks Conservancy": (
        "https://pittsburghparks.org/events/",
        lambda today: tribe("https://pittsburghparks.org", "City", today, "pittsburgh"),
        "pittsburgh",
    ),
    "The Andy Warhol Museum": (
        "https://www.warhol.org/calendar/month/",
        lambda today: tribe("https://www.warhol.org", "City", today, "pittsburgh"),
        "pittsburgh",
    ),
    "Seattle Public Library": (
        "https://www.spl.org/event-calendar",
        lambda today: trumba("kalendaro", "City", "seattle", civic.seattle_branches(get)),
        "seattle",
    ),
    "Smithsonian": (
        "https://www.si.edu/events",
        lambda today: trumba("smithsonian-events", "City", "washington-dc"),
        "washington-dc",
    ),
    "Austin Public Library": (
        "https://library.austintexas.gov/events",
        lambda today: (event("City", region="austin", **item) for item in civic.austin(get)),
        "austin",
    ),
    "San Francisco Public Library": (
        "https://sfpl.org/events",
        lambda today: (event("City", region="bay-area", **item) for item in civic.san_francisco(get)),
        "bay-area",
    ),
    "Whitney Museum of American Art": (
        "https://whitney.org/events",
        lambda today: (event("City", region="new-york", **item) for item in civic.whitney(get, today, DAYS)),
        "new-york",
    ),
    "The Broad": (
        "https://www.thebroad.org/events",
        lambda today: (event("City", region="los-angeles", **item) for item in civic.broad(get)),
        "los-angeles",
    ),
    "NYC Parks": (
        "https://www.nycgovparks.org/events",
        lambda today: (event("City", region="new-york", **item) for item in civic.nyc_parks(get)),
        "new-york",
    ),
    # Public libraries and nature centers near campuses that stay open over breaks.
    "Princeton Public Library": (
        "https://princetonlibrary.org/events/",
        lambda today: communico("princetonlibrary.libnet.info", ("Adults",), today, "princeton"),
        "princeton",
    ),
    "Alachua County Library District": (
        "https://attend.aclib.us/events",
        lambda today: communico("attend.aclib.us", ("Adults (19 and up)", "All Ages"), today, "gainesville"),
        "gainesville",
    ),
    "Missoula Public Library": (
        "https://www.missoulapubliclibrary.org/home/programs/program-calendar/",
        missoula_library,
        "missoula",
    ),
    "Montana Natural History Center": (
        "https://www.montananaturalist.org/events/",
        lambda today: tribe("https://www.montananaturalist.org", "City", today, "missoula"),
        "missoula",
    ),
    "Vermillion Public Library": (
        "https://vermillionpubliclibrary.org/programming/calendar/",
        lambda today: (event("City", region="vermillion", **item)
                       for item in civic.whofi(get, "vermillion-sd", VERMILLION_LIBRARY, today, DAYS)),
        "vermillion",
    ),
}
for metro, title, site, audiences in civic.LIBRARIES:
    CITY_SOURCES[title] = library_source(metro, site, audiences)


def luma_source(metro, slug):
    home = "https://luma.com/" + slug

    def load(today):
        for entry in community.luma(get, home):
            yield event("City", region=metro, **entry)

    return home, load, metro


for metro, slug in community.LUMA.items():
    CITY_SOURCES["Luma · " + REGIONS[metro]["name"]] = luma_source(metro, slug)
CITY_SOURCES["Luma · Pittsburgh Tech"] = luma_source("pittsburgh", "PGHTech")
SOURCES.update(CITY_SOURCES)
SOURCE_CAMPUS.update(dict.fromkeys(CITY_SOURCES, "City"))

"""New York campus venues and public arts, research and university calendars.

Reference points: NYU's /live/json/places, published calendar GEO values, and
NYC Planning GeoSearch for the street addresses printed by organizers. Match
only within the originating school's calendar. No live address lookups.
"""

import re
from datetime import datetime, timedelta
from urllib.parse import urljoin

from bs4 import BeautifulSoup

VENUES = {
    "NYU": {
        "80 washington square east": (40.729667, -73.996230),
        "627 broadway": (40.726270, -73.996675),
        "25 w 4th": (40.729201, -73.995361),
        "25 west 4th": (40.729201, -73.995361),
        "566 laguardia": (40.729796, -73.997749),
        "catholic center at nyu": (40.729910, -73.998322),
        "gcasl": (40.729873, -73.998243),
        "global center for academic and spiritual life": (40.729873, -73.998243),
        "kimmel": (40.729937, -73.997828),
        "bobst library": (40.729515, -73.997188),
        "pless hall": (40.729910, -73.995720),
        "paulson center": (40.726882, -73.997331),
        "370 jay": (40.693151, -73.987446),
        "education building": (40.729475, -73.995882),  # 35 West 4th
        "2 mtc": (40.693431, -73.986027),
        "2 metrotech": (40.693431, -73.986027),
        "5 metrotech": (40.694621, -73.985632),
        "6 metrotech": (40.694531, -73.986125),
        "6mtc": (40.694531, -73.986125),
        "institute for the study of the ancient world": (40.779973, -73.960235),
    },
    "Columbia": {
        # Dodge Fitness Center map pin at https://gocolumbialions.com/facilities
        "levien gymnasium": (40.809530, -73.961672),
        "percy uris natatorium": (40.809530, -73.961672),
        "jerome greene hall": (40.807001, -73.960276),
        "william and june warren hall": (40.806210, -73.961094),
        "low library": (40.808232, -73.961836),
        "international affairs building": (40.807485, -73.959701),
        "50 haven": (40.843392, -73.943248),
        "51 audubon": (40.840114, -73.938307),
        "104 haven": (40.844753, -73.942655),
        "allan rosenfield building": (40.842415, -73.943575),
        "hammer health sciences center": (40.842758, -73.942613),
        "herbert irving comprehensive cancer center": (40.839739, -73.939341),
        "william black medical research building": (40.841620, -73.941832),
        "622 w 168": (40.840700, -73.941630),
        "630 w 168": (40.840914, -73.941717),
        "560 w 168": (40.840482, -73.939212),
    },
    "Weill Cornell": {
        "1300 york": (40.764841, -73.954705),
        "520 e 70th": (40.764715, -73.953956),
    },
    "BMCC": {
        "fiterman hall": (40.713794, -74.011127),
        "245 greenwich": (40.713794, -74.011127),
        "bmcc gymnasium": (40.718857, -74.011849),
        "70 murray": (40.714375, -74.010857),
        "199 chambers": (40.718857, -74.011849),
        "251 fulton": (40.712633, -74.012273),
    },
    "Barnard": {
        "barnard hall": (40.808620, -73.964420),
        "diana center": (40.809154, -73.963943),
        "diana event oval": (40.809154, -73.963943),
    },
    "FIT": {
        "art and design gallery": (40.747283, -73.994751),
        "goodman center lobby": (40.747283, -73.994751),
        "bob fisch presentation hall": (40.747283, -73.994751),
        "the museum at fit": (40.746536, -73.996471),  # FIT visitor map
    },
    "City": {
        "el museo del barrio": (40.793115, -73.951396),
        "the met cloisters": (40.864819, -73.931805),
    },
}


def locate(campus, place):
    cleaned = re.sub(r"[^\w]+", " ", place.casefold()).strip()
    for name, point in VENUES.get(campus, {}).items():
        if f" {name} " in f" {cleaned} ":
            return point


LAW = "https://www.law.columbia.edu/events"
MED = "https://www.cuimc.columbia.edu/about-us/events"


def content(row, selector):
    node = row.select_one(selector)
    return node.get_text(" ", strip=True) if node else ""


def parse_dates(days, hours, medical):
    fmt = "%A, %B %d, %Y" if medical else "%b %d %Y"
    dates = [datetime.strptime(value, fmt).date() for value in days.split(" to ")]
    if "all day" in hours.lower():
        return dates[0], dates[-1] + timedelta(days=1), True
    clocks = re.findall(r"\d{1,2}:\d{2}\s*[ap]m", hours.lower().replace(".", ""))
    if not clocks:
        raise ValueError("Unknown Columbia time")

    def combine(day, clock):
        return datetime.combine(day, datetime.strptime(clock.replace(" ", ""), "%I:%M%p").time())

    start = combine(dates[0], clocks[0])
    end = combine(dates[-1], clocks[-1]) if len(clocks) > 1 else None
    return start, end, False


def columbia(get, today, days, medical):
    """Read only the public listings, stopping at the end of the requested period."""
    base = MED if medical else LAW
    for page in range(5):
        suffix = f"?page=0%2C0%2C{page}" if medical else f"?page={page}"
        doc = BeautifulSoup(get(base + (suffix if page else "")).decode("utf-8"), "html.parser")
        rows = doc.select(".node-event" if medical else "article.event--item")
        if not rows:
            if page or "no upcoming events" in doc.get_text(" ", strip=True).lower():
                break
            raise ValueError("Unrecognized Columbia calendar")
        parsed = 0
        for row in rows:
            if medical:
                link = row.select_one(".cb-list-events__title a[href]")
                date = content(row, ".cb-list-events__date")
                hours = content(row, ".cb-list-events__time")
                place = content(row, ".cb-list-events__location .field")
            else:
                link = row.select_one(".event__title a[href]")
                date = content(row, ".date-block")
                hours = content(row, ".event__time")
                place = content(row, ".event__location")
            if not link or not date:
                continue
            try:
                start, end, all_day = parse_dates(date, hours, medical)
            except ValueError:
                continue
            parsed += 1
            if (start if all_day else start.date()) >= today + timedelta(days=days):
                return
            title = link.get_text(" ", strip=True)
            if re.search(r"\b(cancelled|canceled|postponed)\b", title, re.I):
                continue
            yield title, place, None, start, end, urljoin(base, link["href"]), all_day
        if not parsed:
            raise ValueError("Unable to read Columbia dates")
        if not doc.select_one(".pager-next a, .pager__item--next a, a[rel=next]"):
            break


BCRW = "https://bcrw.barnard.edu/events/"
ARTS = "https://artsinitiative.columbia.edu/events/"
FIT = "https://www.fitnyc.edu/museum/exhibitions/index.php"
VISIT = "https://www.fitnyc.edu/museum/visit/index.php"


def listings(get, home, selector, date_selector, location_selector, date_format, today, days):
    doc = BeautifulSoup(get(home).decode("utf-8"), "html.parser")
    rows = doc.select(selector)
    parsed = 0
    for row in rows:
        link = row.select_one("h2 a[href], h3 a[href]")
        try:
            stamp = datetime.strptime(content(row, date_selector), date_format)
        except ValueError:
            continue
        if not link:
            continue
        parsed += 1
        if today <= stamp.date() < today + timedelta(days=days):
            yield row, dict(title=link.get_text(" ", strip=True), place=content(row, location_selector),
                            coords=None, start=stamp, end=None, link=urljoin(home, link["href"]))
    if not parsed and not re.search(r"no (?:upcoming )?events", doc.get_text(" ", strip=True), re.I):
        raise ValueError("Unrecognized public event listing")


def barnard(get, today, days):
    for _, item in listings(get, BCRW, ".e-loop-item.type-event", ".event-date",
                            "p.elementor-heading-title", "%B %d, %Y • %I:%M %p", today, days):
        yield item


def arts(get, today, days):
    for row, item in listings(get, ARTS, ".featured-event-listing", ".featured-event-listing__date",
                              ".featured-event-listing__location", "%B %d, %Y | %I:%M %p", today, days):
        if content(row, ".featured-event-listing__event-type").startswith("Off-Campus"):
            yield item


def exhibition_dates(label):
    first, last = re.split(r"\s+[-–—]\s+", label)
    end = datetime.strptime(last, "%B %d, %Y").date()
    if "," not in first:
        first += f", {end.year}"
    return datetime.strptime(first, "%B %d, %Y").date(), end


def exhibitions(get, today, days):
    """Use the museum's posted visiting hours, never a 24-hour multi-month event."""
    doc = BeautifulSoup(get(FIT).decode("utf-8"), "html.parser")
    visit = BeautifulSoup(get(VISIT).decode("utf-8"), "html.parser")
    hours = re.sub(r"\s+", "", content(visit, "main").lower()).replace("–", "-")
    if "wednesday-friday,noon-8pm" not in hours or "saturday-sunday,10am-5pm" not in hours:
        raise ValueError("Museum hours changed")
    closed = set()
    for note in visit.select("main .headline"):
        if "closed" in note.get_text().lower():
            dates = re.findall(r"\b\d{1,2}/\d{1,2}/\d{4}\b", note.get_text())
            if not dates or re.search(r"\b(until|through|from)\b", note.get_text(), re.I):
                raise ValueError("Check museum closure")
            closed.update(datetime.strptime(s, "%m/%d/%Y").date() for s in dates)
    parsed = 0
    for row in doc.select("main .excard-long__details"):
        try:
            first, last = exhibition_dates(content(row, ".date"))
        except ValueError:
            continue  # Includes alternate-language copies.
        parsed += 1
        link = row.select_one("a[href]")
        gallery = content(row, ".location")
        if not gallery or not re.search(r"gallery|lobby", gallery, re.I):
            continue
        for offset in range(days):
            day = today + timedelta(days=offset)
            if day < first or day > last or day in closed or day.weekday() < 2:
                continue
            if (day.month, day.day) in {(1, 1), (7, 4), (12, 25)} or (
                    day.month == 11 and day.weekday() == 3 and 22 <= day.day <= 28):
                continue
            opening, closing = (10, 17) if day.weekday() >= 5 else (12, 20)
            start = datetime(day.year, day.month, day.day, opening)
            yield dict(title=content(row, "h2"), place=f"The Museum at FIT, {gallery}",
                       coords=None, start=start, end=start.replace(hour=closing),
                       link=urljoin(FIT, link["href"]) if link else FIT,
                       summary="Exhibition during regular gallery hours. Check the museum for special closures.")
    if not parsed:
        raise ValueError("Unrecognized exhibition dates")

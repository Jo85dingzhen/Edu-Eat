"""NYC building coordinates and the two public Columbia calendars.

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
        "2 metrotech": (40.693431, -73.986027),
        "5 metrotech": (40.694621, -73.985632),
        "6 metrotech": (40.694531, -73.986125),
        "6mtc": (40.694531, -73.986125),
        "institute for the study of the ancient world": (40.779973, -73.960235),
    },
    "Columbia": {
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
        "70 murray": (40.714375, -74.010857),
        "199 chambers": (40.718857, -74.011849),
        "251 fulton": (40.712633, -74.012273),
    },
    "FIT": {"art and design gallery": (40.747283, -73.994751)},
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

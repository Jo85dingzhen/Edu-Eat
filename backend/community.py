"""Public community calendars and organizer links. Never fetch personal feeds or member pages."""

import json
import re
import threading
from datetime import datetime
from urllib.parse import urlparse

from bs4 import BeautifulSoup, SoupStrainer

# Public Luma Discover and organizer pages. One request each, with no account,
# API token, private subscription URL or follow-up requests for individual guests.
LUMA = {
    "pittsburgh": "pittsburgh",
    "new-york": "nyc",
    "boston": "boston",
    "bay-area": "sf",
    "los-angeles": "la",
    "san-diego": "sd",
    "seattle": "seattle",
    "chicago": "chicago",
    "cincinnati": "cincinnati",
    "philadelphia": "philadelphia",
    "atlanta": "atlanta",
    "austin": "austin",
    "dallas": "dallas",
    "denver": "denver",
    "salt-lake-city": "salt-lake-city",
    "detroit": "detroit",
    "houston": "houston",
    "miami": "miami",
    "minneapolis": "minneapolis",
    "raleigh": "raleigh",
    "washington-dc": "dc",
}
LUMA_SLOTS = threading.BoundedSemaphore(2)
STRUCTURED_DATA = SoupStrainer("script", type="application/ld+json")
# Direct, optional links only. These never trigger a browser embed, a scrape,
# a login request, or the creation of a map pin.
CHANNELS = {
    "Dartmouth": [("College events calendar", "https://home.dartmouth.edu/events")],
    "Pitt": [
        ("Chabad at Pitt · Student Shabbat meals", "https://www.chabadatpitt.org/shabbat"),
        ("Pitt Program Council", "https://ppc.pitt.edu/"),
        ("Instagram · @wedopittevents", "https://www.instagram.com/wedopittevents/"),
    ],
    "CMU": [
        ("Hillel JUC · Student Shabbat dinner", "https://hilleljuc.org/shabbat-holidays/shabbat-at-hillel/"),
        ("CMU Libraries", "https://www.library.cmu.edu/events"),
        ("Instagram · @lifeatcmu", "https://www.instagram.com/lifeatcmu/"),
        ("Instagram · @cmulibraries", "https://www.instagram.com/cmulibraries/"),
    ],
    "Columbia": [
        ("Arts Initiative", "https://artsinitiative.columbia.edu/events/"),
        ("School of the Arts", "https://arts.columbia.edu/events"),
    ],
    "Barnard": [("Barnard Library", "https://library.barnard.edu/events")],
    "The New School": [("Public programs", "https://events.newschool.edu/")],
    "NYU": [
        ("Instagram · @nyucabs", "https://www.instagram.com/nyucabs/"),
    ],
}


def luma_item(row):
    """Keep public event facts only. Hidden addresses also have approximate coordinates."""
    if not isinstance(row, dict) or row.get("@type") != "Event":
        return
    if row.get("eventStatus") != "https://schema.org/EventScheduled" or row.get("eventAttendanceMode") not in {
        "https://schema.org/OfflineEventAttendanceMode", "https://schema.org/MixedEventAttendanceMode"
    }:
        return
    link = row.get("url") or ""
    if not re.fullmatch(r"https://(?:luma\.com/[\w-]+|www\.eventbrite\.com/e/[\w-]+)", link):
        return
    location = row.get("location")
    if not isinstance(location, dict) or location.get("@type") != "Place":
        return
    address = location.get("address")
    geo = location.get("geo")
    if not isinstance(geo, dict) or not geo.get("latitude") or not geo.get("longitude"):
        return
    if isinstance(address, dict):
        # Public venues have a streetAddress (sometimes the venue's name).
        # A city name and geo alone are deliberately insufficient.
        venue = str(address.get("streetAddress") or "").strip()
        if (not venue or address.get("addressCountry") != "US"
                or venue.casefold() == str(address.get("addressLocality", "")).casefold()
                or venue == location.get("name") and re.fullmatch(r"[^,]+,\s*[A-Z]{2}", venue)):
            return
    elif (isinstance(address, str) and urlparse(link).hostname == "www.eventbrite.com"
          and re.fullmatch(r"\d+\s+.+,\s*[^,]+,\s*[A-Z]{2}\s+\d{5}(?:-\d{4})?", address)):
        # The Pittsburgh Tech calendar links to some public Eventbrite street addresses.
        venue = address
    else:
        return
    if re.search(r"\b(private|secret|hidden|undisclosed|register|approval|to be (?:shared|announced)|tba|tbd)\b", venue, re.I):
        return
    offers = row.get("offers") or []
    if isinstance(offers, dict):
        offers = [offers]
    if offers and not any(isinstance(offer, dict) and offer.get("availability") == "https://schema.org/InStock"
                          for offer in offers):
        return
    try:
        start, end = (datetime.fromisoformat(row[key]) for key in ("startDate", "endDate"))
        if not start.tzinfo or not end.tzinfo or end <= start:
            return
    except (KeyError, ValueError, TypeError):
        return
    return dict(title=row.get("name"), place=venue, coords=(geo["latitude"], geo["longitude"]),
                start=start, end=end, link=link)


def luma(fetch, home):
    """Only the Event list in public Schema.org metadata, never application state."""
    with LUMA_SLOTS:
        raw = fetch(home)
    page = BeautifulSoup(raw.decode("utf-8"), "html.parser", parse_only=STRUCTURED_DATA)
    for script in page.find_all("script"):
        data = json.loads(script.get_text())
        if not isinstance(data, dict) or data.get("@type") != "ItemList" or data.get("url") != home:
            continue
        for entry in data["itemListElement"]:
            item = luma_item(entry.get("item")) if isinstance(entry, dict) else None
            if item:
                yield item
        return
    raise ValueError("Public Luma event list unavailable")

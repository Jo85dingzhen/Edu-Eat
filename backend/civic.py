"""Public calendars for city venues near campuses. No personal or registration data."""

import json
import re
from email.utils import parsedate_to_datetime
from datetime import datetime, timedelta
from urllib.parse import urlencode
from xml.etree import ElementTree

from bs4 import BeautifulSoup

# NYC Parks' own open-data copy of its events calendar: the same listings as the site's RSS
# file, for the next 14 days, updated daily on NYC Open Data for programs to read.
PARKS = "https://data.cityofnewyork.us/resource/w3wp-dpdi.json?$limit=5000&$order=starttime"
# (area, public library, BiblioEvents site, audience filters published by the library)
# Keep general adult, young adult and college student programs in the campus view.
LIBRARIES = (
    ("boston", "Boston Public Library", "bpl",
     "57f66113863736755f79b0c7,57f66113863736755f79b0c6,57f66113863736755f79b0c8"),
    ("chicago", "Chicago Public Library", "chipublib", "53f250153860d10000000012"),
    ("bay-area", "Oakland Public Library", "oaklandlibrary", "60af9e2853a5bd4500c9a385"),
    ("bay-area", "San José Public Library", "sjpl", "5d52fbae4d791b3a003e92e3"),
    ("bay-area", "Santa Clara County Library District", "sccl", "5b28181c4727c7344c79667b"),
    ("lawrence", "Lawrence Public Library", "lawrence", "59a981a6d90abefd2aa86fc9"),
    ("minneapolis", "Hennepin County Library", "hclib", "56d5cf3d131f61c52b000012"),
    ("st-louis", "St. Louis Public Library", "slpl", "5769993d3ed177083d000014"),
    ("atlanta", "Fulton County Library System", "fulcolibrary", "5ea06e1c5ed4ba3a0057c7dc"),
    ("cincinnati", "Cincinnati & Hamilton County Public Library", "cincinnatilibrary", "5e3469c7536cf35b009452a1"),
    ("houston", "Harris County Public Library", "hcpl", "635065a75802a0892102d2e5"),
)


def items(raw):
    # These publishers serve plain RSS 2.0. Treat an HTML error page as a failure,
    # not a successful refresh with no events.
    if b"<!DOCTYPE" in raw.upper():
        raise ValueError("Unexpected calendar format")
    channel = ElementTree.fromstring(raw).find("channel")
    if channel is None:
        raise ValueError("Missing RSS channel")
    return channel.findall("item")


def nyc_parks(fetch):
    rows = json.loads(fetch(PARKS))
    if not isinstance(rows, list):
        raise ValueError("Unexpected NYC Parks data")
    for row in rows:
        coords = (row.get("coordinates") or "").split(",")
        if len(coords) != 2:
            continue
        try:
            start, end = (datetime.fromisoformat(row[k]) for k in ("starttime", "endtime"))
        except (KeyError, TypeError, ValueError):
            continue
        description = row.get("description") or ""
        if re.search(r"(?:event|program) has been cancel+ed", description, re.I):
            continue
        link = row.get("link")
        link = (link.get("url") if isinstance(link, dict) else link) or ""
        yield dict(
            title=row.get("title"), place=row.get("location") or row.get("parknames"), coords=coords,
            start=start, end=end, link=link.replace("http://www.nycgovparks.org/", "https://www.nycgovparks.org/"),
            summary=description,
        )


def library(fetch, site, audiences, today, days):
    """Read a bounded sample (up to four 25-item RSS pages) from each public calendar."""
    base = f"https://gateway.bibliocommons.com/v2/libraries/{site}/rss/events"
    seen = set()
    for page in range(1, 5):
        query = urlencode(dict(audiences=audiences, startDate=today, endDate=today + timedelta(days=days - 1), page=page))
        entries = items(fetch(f"{base}?{query}"))
        previous_count = len(seen)
        for row in entries:
            link = row.findtext("link")
            if not link or link in seen:
                continue
            seen.add(link)
            if (row.findtext("{*}is_cancelled") != "false" or row.findtext("{*}is_virtual") != "false"
                    or row.findtext("{*}registration_info/{*}is_full") == "true"):
                continue
            location = row.find("{*}location")
            if location is None or not location.findtext("{*}name"):
                continue
            coords = (location.findtext("{*}latitude"), location.findtext("{*}longitude"))
            if not all(coords):
                continue
            try:
                start = datetime.fromisoformat(row.findtext("{*}start_date_local") or "")
                end = datetime.fromisoformat(row.findtext("{*}end_date_local") or "")
            except ValueError:
                continue
            all_day = len(row.findtext("{*}start_date_local")) == 10
            if all_day:
                end += timedelta(days=1)
            branch = location.findtext("{*}name")
            street = " ".join((location.findtext("{*}" + k) or "").strip() for k in ("number", "street")).strip()
            yield dict(
                title=row.findtext("title"), place=", ".join(filter(None, (branch, street))),
                coords=coords, start=start, end=end, all_day=all_day, link=link,
                summary=row.findtext("description"),
            )
        if len(entries) < 25 or previous_count == len(seen):
            break


def seattle_branches(fetch):
    """Match Trumba location links to the Seattle Public Library's published map."""
    soup = BeautifulSoup(fetch("https://www.spl.org/hours-and-locations").decode("utf-8"), "html.parser")
    branches = {}
    for node in soup.select("[data-map-markerlat][data-map-markerlng]"):
        anchor = node.select_one('a[href^="/hours-and-locations/"]')
        if anchor:
            branches[anchor["href"]] = node["data-map-markerlat"], node["data-map-markerlng"]
    if not branches:
        raise ValueError("Seattle library locations unavailable")
    return branches

# District of Columbia GIS Museum/Zoo layer (54), matched to Smithsonian venue labels.
# https://maps2.dcgis.dc.gov/dcgis/rest/services/DCGIS_DATA/Cultural_and_Society_WebMercator/MapServer/54
SMITHSONIAN = {
    "American History Museum": (38.891250, -77.029993),
    "African American History and Culture Museum": (38.891014, -77.032717),
    "Asian Art Museum": (38.887961, -77.026446),
    "African Art Museum": (38.887962, -77.025509),
    "American Indian Museum DC": (38.888258, -77.016682),
    "Natural History Museum": (38.891268, -77.025978),
    "Hirshhorn Museum": (38.888414, -77.022963),
    "American Art Museum": (38.898188, -77.022974),
    "Portrait Gallery": (38.898188, -77.022974),
    "Postal Museum": (38.898186, -77.008182),
    "Anacostia Community Museum": (38.856581, -76.976845),
    "Air and Space Museum": (38.888140, -77.019822),
    "National Zoo": (38.930615, -77.054380),
}


def austin(fetch):
    locations = {}
    for row in json.loads(fetch("https://data.austintexas.gov/resource/tc36-hn4j.json")):
        coords = (row.get("latitude_longitude") or "").strip("()").split(",")
        if len(coords) == 2:
            locations[row["name"].split(" (")[0]] = coords
    if not locations:
        raise ValueError("Missing Austin library branches")
    for row in items(fetch("https://library.austintexas.gov/events-feed.xml")):
        place, _, summary = (row.findtext("description") or "").partition(" - ")
        if place not in locations:
            continue
        try:
            start = parsedate_to_datetime(row.findtext("pubDate") or "")
        except (TypeError, ValueError):
            continue
        link = (row.findtext("link") or "").replace("http://library.austintexas.gov/", "https://library.austintexas.gov/")
        yield dict(
            title=row.findtext("title"), place=place, coords=locations[place], start=start,
            end=None, link=link, summary=summary,
        )


def san_francisco(fetch):
    """Join adult program listings to the library's own branch map by taxonomy ID."""
    url = "https://sfpl.org/events?field_event_audience_target_id=25&items_per_page=50"
    for page in range(3):
        soup = BeautifulSoup(fetch(url + (f"&page={page}" if page else "")).decode("utf-8"), "html.parser")
        places = {
            "taxonomy-term-" + n["data-entity-id"]: (n["data-lat"], n["data-lng"])
            for n in soup.select(".geolocation-location[data-entity-id][data-lat][data-lng]")
        }
        if not places:
            raise ValueError("Missing San Francisco library locations")
        rows = soup.select("article.event")
        for row in rows:
            label = row.select_one('.event__title a[href^="/events/"]')
            times = row.select_one("time[datetime]")
            location = row.select_one('.event__location [id^="taxonomy-term-"]')
            if not label or not times or not location or location["id"] not in places:
                continue
            try:
                start, end = map(datetime.fromisoformat, times["datetime"].split("/"))
            except ValueError:
                continue
            name = location.get_text(" ", strip=True)
            yield dict(
                title=label.get_text(" ", strip=True), place=f"{name} Library", coords=places[location["id"]],
                start=start, end=end, link="https://sfpl.org" + label["href"],
            )
        if len(rows) < 50:
            break


def whofi(fetch, site, places, today, days):
    """A public WhoFi library calendar: the JSON its embedded calendar page reads.
    places maps a branch name to a point the library or its city publishes."""
    base = f"https://{site}.whofi.com"
    last = today + timedelta(days=days)
    rows = json.loads(fetch(f"{base}/calendar/fetch_calendar_events?locationid=&categoryid=&audienceid=&ageid="
                            f"&start={today}T00:00:00&end={last}T00:00:00"))
    if not isinstance(rows, list):
        raise ValueError("Unexpected WhoFi data")
    for row in rows:
        # "closure" rows are holiday hours. Online programs and other places have no point.
        if row.get("type") == "closure" or not row.get("id") or not row.get("start"):
            continue
        if (row.get("event_type") or "").strip().lower() not in ("in person", "in-person", "hybrid"):
            continue
        # event_status "1" is a cancelled program; status_message is usually empty.
        if str(row.get("event_status")) == "1" or re.search(r"cancel+ed|postponed", row.get("status_message") or "", re.I):
            continue
        # An off-site program keeps the library as location_name and names the real place in
        # location_address, which has no published point.
        branch = (row.get("location_name") or "").strip()
        if row.get("alternate_location") or branch not in places:
            continue
        try:
            start = datetime.fromisoformat(row["start"])
            end = datetime.fromisoformat(row["end"]) if row.get("end") else None
        except (TypeError, ValueError):
            continue
        if not today <= start.date() < last:
            continue
        yield dict(
            # "title" starts with the time ("6p | "); clean_title does not.
            title=row.get("clean_title") or row.get("title"),
            place=", ".join(filter(None, (branch, (row.get("room_name") or "").strip()))),
            coords=places[branch], start=start, end=end, all_day=bool(row.get("allDay")),
            link=f"{base}/calendar/event/{row['id']}", summary=row.get("desc") or "",
            image=row.get("event_image") or "",
        )


def whitney(fetch, today, days):
    """Only on-site tours and programs at the Whitney. Dates are local to Manhattan."""
    for page in range(1, 6):
        url = "https://whitney.org/events" + (f"?page={page}" if page > 1 else "")
        doc = BeautifulSoup(fetch(url).decode("utf-8"), "html.parser")
        rows = doc.select("turbo-frame.events-list li.list-item")
        if not rows and page == 1:
            raise ValueError("Unrecognized Whitney calendar")
        for row in rows:
            link = row.select_one('a[href^="/events/"]')
            info = row.select_one(".list-item__text")
            if not link or not info or not info.select_one("h3") or not info.select_one("p"):
                continue
            label = info.select_one("h3").get_text(" ", strip=True)
            if re.search(r"online|virtual|livestream|off.?site|sold out", row.get_text(" ", strip=True), re.I):
                continue
            stamp = info.select_one("p").get_text(" ", strip=True)
            match = re.fullmatch(r"(.+?, \w+ \d{1,2}, \d{4}) (\d{1,2}(?::\d\d)?)(?: ([ap]m))?(?:\s*[–-]\s*(\d{1,2}(?::\d\d)?) ([ap]m))?", stamp, re.I)
            if not match or not (match[3] or match[5]):
                continue

            def parse_clock(raw, ampm):
                fmt = "%I:%M" if ":" in raw else "%I"
                return datetime.strptime(f"{match[1]} {raw} {ampm}", f"%A, %B %d, %Y {fmt} %p")

            try:
                start = parse_clock(match[2], match[3] or match[5])
                end = parse_clock(match[4], match[5]) if match[4] else None
            except ValueError:
                continue
            if start.date() >= today + timedelta(days=days):
                return
            yield dict(
                title=label, place="Whitney Museum of American Art, 99 Gansevoort St", coords=(40.73963, -74.00894),
                start=start, end=end, link="https://whitney.org" + link["href"],
            )
        if not doc.select_one(f'a[href="/events?page={page+1}"]'):
            break


def broad(fetch):
    doc = BeautifulSoup(fetch("https://www.thebroad.org/events").decode("utf-8"), "html.parser")
    for item in doc.select('a.card-main[href^="/events/"]'):
        stamp, title = item.select_one(".card-main__date"), item.select_one(".card-main__heading")
        if not stamp or not title or re.search(r"online|virtual|off.?site|sold out", item.get_text(" ", strip=True), re.I):
            continue
        try:
            day, hours = stamp.get_text(" ", strip=True).split(" | ")
            start, end = (datetime.strptime(f"{day} {value}", "%A, %b %d, %Y %I:%M %p") for value in hours.split(" - "))
        except ValueError:
            continue
        yield dict(title=title.get_text(" ", strip=True), place="The Broad, 221 S Grand Ave",
                   coords=(34.05446, -118.2506), start=start, end=end, link="https://www.thebroad.org" + item["href"])


def howe_room(place):
    """Only rooms at 13 South St. Off-site events can share this calendar."""
    # https://thehowe.org/library-information/contact-us/ and the 13 South St map pin.
    if place in {"Mayer Room", "Murray Room", "Aldrich Room", "Main Floor New Books Area"}:
        return f"Howe Library, {place}", (43.6996601, -72.2869443)


def durham_room(place):
    """The library calendar also includes branches outside the Duke catchment."""
    # Durham County Library, 300 N. Roxboro St and 3605 Shannon Rd.
    branches = {
        "Main Library (300 N. Roxboro St)": (35.994913, -78.896529),
        "Southwest Regional Library (3605 Shannon Rd)": (35.958928, -78.954321),
    }
    if re.search(r"\b(?:online|virtual|zoom)\b", place, re.I):
        return
    for name, point in branches.items():
        if place == name or place.endswith(", " + name):
            return place, point

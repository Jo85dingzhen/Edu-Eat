"""Browser map and independent, stale-on-error public calendar cache."""

import logging
import threading
from contextlib import asynccontextmanager
from concurrent.futures import ThreadPoolExecutor
from urllib.error import URLError
from datetime import datetime, timedelta
from pathlib import Path

from fastapi import FastAPI, HTTPException, Response
from fastapi.staticfiles import StaticFiles

if __package__:
    from .assets import PUBLIC_FILES, WEB
    from .campus import CITY_KM, CITY_SOURCES, DAYS, ET, REGIONS, SOURCES, SOURCE_CAMPUS, TRANSIENT_HTTP, RestrictedCalendar, community, zone
else:
    from assets import PUBLIC_FILES, WEB
    from campus import CITY_KM, CITY_SOURCES, DAYS, ET, REGIONS, SOURCES, SOURCE_CAMPUS, TRANSIENT_HTTP, RestrictedCalendar, community, zone

log = logging.getLogger("uvicorn.error")
fetch_pool = ThreadPoolExecutor(max_workers=8, thread_name_prefix="calendar")


class CalendarCache:
    def __init__(self, sources):
        self.sources = sources
        self.lock = threading.Lock()
        self.state = {
            name: {
                "events": [],
                "updated": None,
                "attempted": None,
                "busy": False,
                "error": False,
            }
            for name in sources
        }

    def load(self, name, today):
        try:
            records = [
                dict(item, source=name) for item in self.sources[name][1](today) if item
            ]
        except Exception as error:
            # Avoid logging URLs or field values that could contain contact data. The HTTP
            # status alone shows whether a host refused, failed or moved the calendar.
            code = getattr(error, "code", None)
            log.error("Failed to update %s (%s%s)", name, type(error).__name__, f" {code}" if isinstance(code, int) else "")
            with self.lock:
                transient = isinstance(error, (URLError, TimeoutError)) and getattr(error, "code", 500) in TRANSIENT_HTTP
                restricted = isinstance(error, RestrictedCalendar) or getattr(error, "code", None) in {401, 403, 410}
                if restricted:
                    self.state[name].update(events=[], updated=None)
                self.state[name].update(busy=False, error=True, transient=transient, restricted=restricted)
        else:
            with self.lock:
                self.state[name].update(
                    events=records, updated=datetime.now(ET), busy=False, error=False, transient=False, restricted=False
                )

    def region(self, name):
        source = self.sources[name]
        return source[2] if len(source) > 2 else None

    def refresh(self, manual=False, region=None):
        now = datetime.now(ET)
        with self.lock:
            for name, state in self.state.items():
                if region and self.region(name) != region:
                    continue
                tz = zone(self.region(name))
                last = state["attempted"]
                delay = 60 if manual or state["error"] else 600
                if state["busy"] or (
                    last
                    and last.astimezone(tz).date() == now.astimezone(tz).date()
                    and (now - last).total_seconds() < delay
                ):
                    continue
                state.update(busy=True, attempted=now)
                fetch_pool.submit(self.load, name, now.astimezone(tz).date())

    def snapshot(self, now, region=None):
        tz = zone(region)
        now = now.astimezone(tz)
        today = now.date()
        last = today + timedelta(days=DAYS)
        events, reports, sessions, listings = {}, [], set(), set()
        with self.lock:
            # Engage's own interval is more precise than the synthetic daily,
            # all-day copies that appear in the main NYU calendar.
            engage = self.state.get("NYU Engage")
            original = set()
            if (region == "new-york" and engage and not engage["error"] and engage["updated"]
                    and now - engage["updated"] < timedelta(hours=24)):
                original = {e["url"] for e in engage["events"] if not e["allDay"]}
                # LiveWhale turns long Engage listings into a separate all-day
                # copy every day. Apply the same three-day limit as Engage.
                days = {}
                for item in self.state.get("NYU Events", {}).get("events", []):
                    if item["allDay"] and item["url"].startswith("https://engage.nyu.edu/event/"):
                        days.setdefault(item["url"], set()).add(item["start"][:10])
                original.update(link for link, dates in days.items() if len(dates) > 3)
            candidates = []
            for name, state in self.state.items():
                if region and self.region(name) != region:
                    continue
                updated = state["updated"]
                expired = not updated or now - updated > timedelta(hours=24)
                reports.append(
                    {
                        "name": name,
                        "campus": SOURCE_CAMPUS.get(name),
                        "url": self.sources[name][0],
                        "loading": state["busy"],
                        "updated": None if expired else updated.isoformat(),
                        "error": state["error"],
                    }
                )
                if expired:
                    continue
                for item in state["events"]:
                    if name == "NYU Events" and item["allDay"] and item["url"] in original:
                        continue
                    stop = datetime.fromisoformat(item["end"] or item["start"])
                    start = datetime.fromisoformat(item["start"]).astimezone(tz)
                    if stop <= now or start.date() >= last:
                        continue
                    # Student boards and campus calendars syndicate the same event with
                    # different venue wording or URLs. Pick the fresh, food-tagged listing
                    # before deduplicating by session, venue or stable map ID.
                    priority = (state["error"], item.get("food") != "Free food",
                                not item.get("food"), name != "NYU Engage", not item.get("host"))
                    candidates.append((priority, item, start.timestamp()))
        for _, item, timestamp in sorted(candidates, key=lambda candidate: candidate[0]):
            key = (item["campus"], item["url"], timestamp, item["title"].casefold())
            listing = (item["campus"], item["title"].casefold(), item["venue"].casefold(),
                       item["start"], item["end"])
            if key in sessions or listing in listings:
                continue
            sessions.add(key)
            listings.add(listing)
            events.setdefault(item["id"], item)
        return {
            "region": region,
            "timezone": str(tz),
            "events": sorted(events.values(), key=lambda e: e["start"]),
            "sources": reports,
            "today": today,
            "last": last - timedelta(days=1),
            "now": now.isoformat(),
        }


cache = CalendarCache(SOURCES)


def regions():
    """Covered cities and the schools whose calendars feed each one."""
    with_city = {entry[2] for entry in CITY_SOURCES.values()}
    return [
        dict(area, id=key, cityRadiusKm=CITY_KM if key in with_city else None,
             channels={label: community.CHANNELS[label] for label in area["schools"] if label in community.CHANNELS})
        for key, area in REGIONS.items()
    ]


@asynccontextmanager
async def lifespan(app):
    cache.refresh(region="pittsburgh")
    yield


app = FastAPI(title="EduEat Campus Map", lifespan=lifespan)


@app.get("/data/regions.json")
def region_list():
    return regions()


@app.get("/data/{region}.json")
def region_calendar(region: str, response: Response, refresh: bool = False):
    if region not in REGIONS:
        raise HTTPException(404)
    response.headers["Cache-Control"] = "no-store"
    cache.refresh(refresh, region)
    return cache.snapshot(datetime.now(ET), region)


@app.get("/api/calendar")
def calendar(response: Response, refresh: bool = False, region: str = "pittsburgh"):
    return region_calendar(region, response, refresh)


class PublicMap(StaticFiles):
    async def get_response(self, path, scope):
        if path != "." and Path(path).as_posix() not in PUBLIC_FILES:
            raise HTTPException(404)
        return await super().get_response(path, scope)


app.mount("/", PublicMap(directory=WEB, html=True), name="map")

if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="127.0.0.1", port=8787)

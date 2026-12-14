"""Browser map and independent, stale-on-error public calendar cache."""

import logging
import threading
from contextlib import asynccontextmanager
from datetime import datetime, timedelta
from pathlib import Path

from fastapi import FastAPI, HTTPException, Response
from fastapi.staticfiles import StaticFiles

if __package__:
    from .campus import DAYS, ET, REGIONS, SOURCES
else:
    from campus import DAYS, ET, REGIONS, SOURCES

log = logging.getLogger("uvicorn.error")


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
        except Exception:
            log.exception("Failed to update %s", name)
            with self.lock:
                self.state[name].update(busy=False, error=True)
        else:
            with self.lock:
                self.state[name].update(
                    events=records, updated=datetime.now(ET), busy=False, error=False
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
                last = state["attempted"]
                delay = 60 if manual or state["error"] else 600
                if state["busy"] or (
                    last
                    and last.date() == now.date()
                    and (now - last).total_seconds() < delay
                ):
                    continue
                state.update(busy=True, attempted=now)
                threading.Thread(
                    target=self.load, args=(name, now.date()), daemon=True
                ).start()

    def snapshot(self, now, region=None):
        today = now.date()
        last = today + timedelta(days=DAYS)
        events, reports = {}, []
        with self.lock:
            for name, state in self.state.items():
                if region and self.region(name) != region:
                    continue
                updated = state["updated"]
                expired = not updated or now - updated > timedelta(hours=24)
                reports.append(
                    {
                        "name": name,
                        "url": self.sources[name][0],
                        "loading": state["busy"],
                        "updated": None if expired else updated.isoformat(),
                        "error": state["error"],
                    }
                )
                if expired:
                    continue
                for item in state["events"]:
                    stop = datetime.fromisoformat(item["end"] or item["start"])
                    if (
                        stop <= now
                        or datetime.fromisoformat(item["start"]).date() >= last
                    ):
                        continue
                    events.setdefault(item["id"], item)
        return {
            "region": region,
            "events": sorted(events.values(), key=lambda e: e["start"]),
            "sources": reports,
            "today": today,
            "last": last - timedelta(days=1),
            "now": now.isoformat(),
        }


cache = CalendarCache(SOURCES)


def regions():
    """Covered cities and the schools whose calendars feed each one."""
    return [dict(area, id=key) for key, area in REGIONS.items()]


@asynccontextmanager
async def lifespan(app):
    cache.refresh(region="pittsburgh")
    yield


app = FastAPI(title="EduEat Pittsburgh", lifespan=lifespan)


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


app.mount(
    "/", StaticFiles(directory=Path(__file__).with_name("web"), html=True), name="map"
)

if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="127.0.0.1", port=8787)

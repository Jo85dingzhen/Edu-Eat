"""Build the static site for GitHub Pages: the web folder plus one JSON snapshot per city.

Usage: python backend/build_static.py OUT_DIR [--previous SITE_URL]

Writes data/regions.json and data/<region>.json. A source that fails keeps its
events from the previously published snapshot for up to 24 hours, the same
stale-on-error rule the local server uses.
"""

import argparse
import hashlib
import json
import shutil
import sys
from datetime import datetime, timedelta
from pathlib import Path

if __package__:
    from .campus import ET, SOURCES, get
    from .map_app import CalendarCache, regions
else:
    from campus import ET, SOURCES, get
    from map_app import CalendarCache, regions
from concurrent.futures import ThreadPoolExecutor

WEB = Path(__file__).with_name("web")


def restore(cache, site, now):
    """Reuse the last published events for every source that failed this run."""
    for region in {cache.region(n) for n, s in cache.state.items() if s["error"]}:
        try:
            old = json.loads(get(f"{site}/data/{region}.json"))
        except Exception as error:
            print(f"No previous snapshot for {region}: {error}", file=sys.stderr)
            continue
        restore_region(cache, old, now)


def restore_region(cache, old, now):
    stamps = {s["name"]: s.get("updated") for s in old.get("sources", [])}
    for name, state in cache.state.items():
        if not state["error"] or not stamps.get(name):
            continue
        updated = datetime.fromisoformat(stamps[name])
        if now - updated > timedelta(hours=24):
            continue
        state["events"] = [e for e in old["events"] if e.get("source") == name]
        state["updated"] = updated


def dump(path, value):
    path.write_text(json.dumps(value, default=str, ensure_ascii=False, separators=(",", ":")))


def stamp(out):
    """Version the page's own files so a new deploy is never mixed with cached old code."""
    page = out / "index.html"
    html = page.read_text()
    for name in ("app.js", "style.css"):
        digest = hashlib.sha256((out / name).read_bytes()).hexdigest()[:10]
        html = html.replace(f'"{name}"', f'"{name}?v={digest}"')
    page.write_text(html)


def build(out, previous=None):
    now = datetime.now(ET)
    cache = CalendarCache(SOURCES)
    with ThreadPoolExecutor(8) as pool:
        list(pool.map(lambda name: cache.load(name, now.date()), SOURCES))
    if previous:
        restore(cache, previous.rstrip("/"), now)
    out = Path(out)
    if out.exists():
        shutil.rmtree(out)
    shutil.copytree(WEB, out)
    (out / ".nojekyll").touch()
    stamp(out)
    (out / "data").mkdir()
    index = regions()
    total = 0
    for area in index:
        snapshot = cache.snapshot(now, area["id"])
        snapshot["static"] = True
        dump(out / "data" / f"{area['id']}.json", snapshot)
        area["count"] = len(snapshot["events"])
        total += area["count"]
        failed = [s["name"] for s in snapshot["sources"] if s["error"]]
        print(f"{area['id']}: {area['count']} events" + (f", failed: {failed}" if failed else ""))
    dump(out / "data" / "regions.json", index)
    return total


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("out")
    parser.add_argument("--previous", help="URL of the live site, to reuse data from failed sources")
    args = parser.parse_args()
    # Publishing an empty map is worse than keeping the last good deployment.
    sys.exit(0 if build(args.out, args.previous) else 1)

"""Build the static site for GitHub Pages: the web folder plus a calendar.json snapshot.

Usage: python backend/build_static.py OUT_DIR [--previous URL]

A source that fails keeps its events from the previously published snapshot
for up to 24 hours, the same stale-on-error rule the local server uses.
"""

import argparse
import json
import shutil
import sys
from datetime import datetime, timedelta
from pathlib import Path

if __package__:
    from .campus import ET, SOURCES, get
    from .map_app import CalendarCache
else:
    from campus import ET, SOURCES, get
    from map_app import CalendarCache

WEB = Path(__file__).with_name("web")


def restore(cache, previous, now):
    """Reuse the last published events for every source that failed this run."""
    try:
        old = json.loads(get(previous))
    except Exception as error:
        print(f"No previous snapshot: {error}", file=sys.stderr)
        return
    stamps = {s["name"]: s.get("updated") for s in old.get("sources", [])}
    for name, state in cache.state.items():
        if not state["error"] or not stamps.get(name):
            continue
        updated = datetime.fromisoformat(stamps[name])
        if now - updated > timedelta(hours=24):
            continue
        state["events"] = [e for e in old["events"] if e.get("source") == name]
        state["updated"] = updated


def build(out, previous=None):
    now = datetime.now(ET)
    cache = CalendarCache(SOURCES)
    for name in SOURCES:
        cache.load(name, now.date())
    if previous:
        restore(cache, previous, now)
    snapshot = cache.snapshot(now)
    snapshot["static"] = True
    out = Path(out)
    if out.exists():
        shutil.rmtree(out)
    shutil.copytree(WEB, out)
    (out / ".nojekyll").touch()
    (out / "calendar.json").write_text(
        json.dumps(snapshot, default=str, ensure_ascii=False, separators=(",", ":"))
    )
    failed = [s["name"] for s in snapshot["sources"] if s["error"]]
    print(f"{len(snapshot['events'])} events. Failed sources: {failed or 'none'}")
    return snapshot


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("out")
    parser.add_argument("--previous")
    args = parser.parse_args()
    result = build(args.out, args.previous)
    # Publishing an empty map is worse than keeping the last good deployment.
    sys.exit(0 if result["events"] else 1)

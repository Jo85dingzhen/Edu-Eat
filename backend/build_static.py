"""Build the static site for GitHub Pages: the web folder plus one JSON snapshot per city.

Usage: python backend/build_static.py OUT_DIR [--previous SITE_URL]

Writes data/regions.json and data/<region>.json. A source that fails keeps its
events from the previously published snapshot for up to 24 hours, the same
stale-on-error rule the local server uses.
"""

import argparse
import hashlib
import json
import os
import shutil
import sys
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path

if __package__:
    from .assets import PUBLIC_FILES, WEB
    from .campus import DIETS, ET, FOOD_ITEMS, PRIVATE_TEXT, SOURCES, SOURCE_CAMPUS, get, locate, text, url, zone
    from .map_app import CalendarCache, regions
else:
    from assets import PUBLIC_FILES, WEB
    from campus import DIETS, ET, FOOD_ITEMS, PRIVATE_TEXT, SOURCES, SOURCE_CAMPUS, get, locate, text, url, zone
    from map_app import CalendarCache, regions


def restore(cache, site, now):
    """Reuse the last published events for every source that failed this run."""
    failed = {cache.region(n) for n, s in cache.state.items() if s["error"] and not s.get("restricted")}

    def recover(region):
        try:
            old = json.loads(get(f"{site}/data/{region}.json"))
            if old.get("region") != region:
                raise ValueError("Wrong region")
            restore_region(cache, old, now)
        except Exception as error:
            print(f"No previous snapshot for {region} ({type(error).__name__})", file=sys.stderr)

    with ThreadPoolExecutor(4) as pool:
        list(pool.map(recover, failed))


def archived_event(item, name, region):
    """Recheck public fields and convert legacy Eastern-time snapshots for local display."""
    if not re.fullmatch(r"[a-f0-9]{16}", item["id"]):
        return None
    campus = SOURCE_CAMPUS.get(name, item["campus"])
    point = locate(item["venue"], (item["lat"], item["lng"]), region, campus)
    link = url(item["url"])
    if not point or not link:
        return None
    cleaned = {k: text(item.get(k)) for k in ("title", "venue", "category", "foodNote", "food", "summary")}
    if PRIVATE_TEXT.search(cleaned["title"] + " " + cleaned["summary"]):
        return None
    known = {key for key, _ in FOOD_ITEMS}
    cleaned["foods"] = [f for f in item.get("foods") or [] if f in known][:4]
    cleaned["diets"] = [d for d in item.get("diets") or [] if d in {label for label, _ in DIETS}]
    cleaned["host"] = text(item.get("host"))[:80]
    for key in ("start", "end"):
        if not item.get(key) and key == "end":
            cleaned[key] = None
            continue
        stamp = datetime.fromisoformat(item[key])
        if stamp.tzinfo is None:
            return None
        local = stamp.replace(tzinfo=zone(region)) if item["allDay"] else stamp.astimezone(zone(region))
        cleaned[key] = local.isoformat()
    return dict(cleaned, id=item["id"], campus=campus, source=name, lat=point[0], lng=point[1],
                tags=[text(t) for t in item.get("tags", [])], allDay=bool(item["allDay"]),
                url=link, image=url(item.get("image")))


def restore_region(cache, old, now):
    stamps = {s["name"]: s.get("updated") for s in old.get("sources", [])}
    for name, state in cache.state.items():
        if state.get("restricted") or not state["error"] or not stamps.get(name) or cache.region(name) != old.get("region"):
            continue
        try:
            updated = datetime.fromisoformat(stamps[name])
            if updated.tzinfo is None or not timedelta(0) <= now - updated <= timedelta(hours=24):
                continue
            copies = [
                archived_event(item, name, cache.region(name))
                for item in old["events"] if item.get("source") == name
            ]
        except (TypeError, ValueError, KeyError, AttributeError):
            continue
        state["events"] = [row for row in copies if row]
        state["updated"] = updated


def dump(path, value):
    path.write_text(json.dumps(value, default=str, ensure_ascii=False, separators=(",", ":")))


def stamp(out):
    """Version the page's own files so a new deploy is never mixed with cached old code."""
    page = out / "index.html"
    # app.js draws every icon from the sprite, so the sprite's version goes into app.js first.
    script = out / "app.js"
    sprite = hashlib.sha256((out / "icons.svg").read_bytes()).hexdigest()[:10]
    script.write_text(script.read_text().replace("icons.svg#", f"icons.svg?v={sprite}#"))
    html = page.read_text()
    for name in ("app.js", "style.css", "directory.js", "campuses.js"):
        digest = hashlib.sha256((out / name).read_bytes()).hexdigest()[:10]
        html = html.replace(f'"{name}"', f'"{name}?v={digest}"')
    page.write_text(html)


def copy_public(out):
    # Never recursively delete the supplied output path. A repeat build may only
    # replace a known site that contains no additional files or symlinks.
    if out.is_symlink() or out.resolve() == WEB.resolve():
        raise ValueError("Invalid build destination")
    if out.exists() and any(out.iterdir()):
        manifest = out / "data" / "regions.json"
        if not (out / ".nojekyll").is_file() or not manifest.is_file():
            raise ValueError("Use an empty directory or a previous EduEat build")
        previous = json.loads(manifest.read_text(encoding="utf-8"))
        calendars = {f"data/{area['id']}.json" for area in previous if re.fullmatch("[a-z0-9-]+", area["id"])}
        owned = set(PUBLIC_FILES) | calendars | {"data/regions.json", "data/health.json", ".nojekyll"}
        for entry in out.rglob("*"):
            if entry.is_symlink() or (not entry.is_dir() and entry.relative_to(out).as_posix() not in owned):
                raise ValueError("Build directory contains unrelated files")
        for name in calendars:
            (out / name).unlink(missing_ok=True)
    for name in PUBLIC_FILES:
        source, target = WEB / name, out / name
        if source.is_symlink() or not source.resolve().is_relative_to(WEB.resolve()):
            raise ValueError(f"Refusing linked asset: {name}")
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
    (out / ".nojekyll").touch()
    stamp(out)


def quality_report(index, cache, now):
    """Report partial failures and block broad outages before uploading to Pages."""
    failed = sorted(name for name, state in cache.state.items() if state["error"])
    count = len(cache.state)
    total = sum(a["count"] for a in index)
    ready = total > 0 and len(failed) * 5 <= count
    report = dict(built=now.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), regions=len(index), calendars=count,
                  failed=failed, events=total, ready=ready, revision=os.getenv("GITHUB_SHA"))
    if failed:
        print("::warning::Calendar failures: " + ", ".join(failed))
    if not ready:
        print("::error::Empty map or more than 20% of calendars failed. Keeping the previous deployment.")
    if summary := os.getenv("GITHUB_STEP_SUMMARY"):
        with open(summary, "a", encoding="utf-8") as out:
            print(f"### {total} sessions across {len(index)} cities", file=out)
            print(f"{count - len(failed)} of {count} calendars updated successfully.", file=out)
            if failed:
                print("\nFailed calendars: " + ", ".join(failed), file=out)
            for area in index:
                if area["id"] == "new-york":
                    print("\n**New York** · " + " · ".join(f"{k} {n}" for k, n in area["counts"].items()), file=out)
    return report


def build(out, previous=None):
    now = datetime.now(ET)
    cache = CalendarCache(SOURCES)
    def refresh(name):
        cache.load(name, now.astimezone(zone(cache.region(name))).date())

    with ThreadPoolExecutor(8) as pool:
        list(pool.map(refresh, SOURCES))
        # Give temporarily unavailable providers a second chance after the
        # first pass. Permanent errors and rate limits wait for the next build.
        retry = [name for name, status in cache.state.items() if status.get("transient")]
        if retry:
            list(pool.map(refresh, retry))
    now = datetime.now(ET)
    if previous:
        restore(cache, previous.rstrip("/"), now)
    out = Path(out)
    copy_public(out)
    (out / "data").mkdir(exist_ok=True)
    index = regions()
    total = 0
    for area in index:
        snapshot = cache.snapshot(now, area["id"])
        snapshot["static"] = True
        dump(out / "data" / f"{area['id']}.json", snapshot)
        area["count"] = len(snapshot["events"])
        area["counts"] = {school: sum(e["campus"] == school for e in snapshot["events"]) for school in area["schools"]}
        total += area["count"]
        failed = [s["name"] for s in snapshot["sources"] if s["error"]]
        print(f"{area['id']}: {area['count']} events" + (f", failed: {failed}" if failed else ""))
    dump(out / "data" / "regions.json", index)
    print(f"{len(index)} regions, {len(SOURCES)} calendars, {total} upcoming events")
    report = quality_report(index, cache, now)
    dump(out / "data" / "health.json", report)
    return total if report["ready"] else 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("out")
    parser.add_argument("--previous", help="URL of the live site, to reuse data from failed sources")
    args = parser.parse_args()
    # Publishing an empty map is worse than keeping the last good deployment.
    sys.exit(0 if build(args.out, args.previous) else 1)

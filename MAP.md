# EduEat · Pittsburgh

The map shows events with public locations around Pitt, CMU and the neighboring Carnegie complex. The browser displays a rolling 14-day window in Pittsburgh time. On a phone, tap **Map** or **List** for a larger view. Select a marker to see the event, switch between nearby sessions, open the organizer’s page or get walking directions.

## Live site

The map is published at <https://jo85dingzhen.github.io/Edu-Eat/> by `.github/workflows/pages.yml`. GitHub Actions runs `backend/build_static.py` on every push to `main` and about every 30 minutes. It copies `backend/web` and writes `calendar.json`, a snapshot of the public calendars. A calendar that fails keeps its last published events for up to 24 hours. The browser drops events that ended after the snapshot was built. GitHub pauses scheduled workflows in a repository with no activity for 60 days. Re-enable it from the Actions tab.

## Map key

| Pin | Meaning |
| --- | --- |
| Red-orange | **Free food**: the listing says the food is free |
| Amber | **Food provided**: food is mentioned, but the price is not |
| Dark green | **Other events**: no food mentioned |
| Number in a pin | How many events share that spot |
| Blue dot | Your location, after pressing the location button |

## Local start

On macOS, double-click **Open-EduEat.command**. It reuses the local server if it is already running. On first launch it can install the map dependencies into a virtual environment. The local URL is [127.0.0.1:8787](http://127.0.0.1:8787/).

For other systems, run these commands from the repository root with Python 3.11+ and an active virtual environment.

```sh
python -m pip install -r backend/map-requirements.txt
python backend/map_app.py
```

The map also runs at `/map/` under the original FastAPI app when its updated requirements are installed. The Flutter sample feed remains separate. The browser map needs a Python process and internet access. No database, sign-in, map token or mobile build is required.

## How the results work

- **Now** shows sessions with a reported interval covering the current time. All-day listings follow the calendar date and can have separate venue hours. Events without an end time drop off at the advertised start.
- **Free food** looks for explicit offers like “free pizza” or “complimentary refreshments.” **Food provided** includes those offers and statements like “lunch will be provided.” Paid offers and negative wording are filtered conservatively. Registration, audience restrictions and availability can vary. Verify the organizer’s listing.
- Food offers sort first, followed by other events in chronological order. Repeated all-day entries are grouped in the default list. Pick a date to see a specific session. Nearby pins combine at smaller zoom levels. Each popup uses the selected entry’s own location.
- Saved event IDs stay in this browser. Location is requested only when pressing the location button. The app loads map tiles from OpenStreetMap and images from calendar publishers. Walking directions open Google Maps.
- This is a regional feed. Private locations, unrecognized buildings, virtual-only events and out-of-area coordinates are skipped. No login or private feed is used.

## Data and updates

The server reads [Pitt Calendar](https://calendar.pitt.edu/), [CMU Events](https://events.cmu.edu/), [Pitt Experience](https://experience.pitt.edu/), [TartanConnect](https://tartanconnect.cmu.edu/) and [Carnegie Museum of Natural History](https://carnegiemnh.org/events/). Each adapter in `backend/campus.py` normalizes one public feed. New sources can be added to `SOURCES` along with local building aliases and a geographic boundary.

Locally, the browser checks the calendar API on load and once a minute while visible. The server fetches sources independently every ten minutes on demand. Refresh allows a recheck after one minute. Failed sources retain up to 24 hours of in-memory results, with a warning. Click the update time for individual feed status. The app removes expired events even during a feed outage.

The endpoint is `GET /api/calendar` (also served as `/calendar.json`, the same path the static site uses) or `GET /map/api/calendar` under the original server. Live tests can depend on school schedules. Run the offline checks with `python -m unittest discover -s backend/tests -v`.

## Credits

Map data © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright). The basemap is the [OpenFreeMap](https://openfreemap.org/) Positron style with small streets, shops and place labels removed, drawn with MapLibre GL JS through maplibre-gl-leaflet. Leaflet 1.9.4, MapLibre, Lucide icons, Inter and Manrope licenses ship beside the assets in `backend/web`. Event imagery and descriptions come from the linked listings.

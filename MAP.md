# EduEat · Pittsburgh

The map shows events with public locations around Pitt, CMU and the neighboring Carnegie complex. The browser displays a rolling 14-day window in Pittsburgh time. On a phone, tap **Map** or **List** for a larger view. Select a marker to see the event, switch between nearby sessions, open the organizer’s page or get walking directions.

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

The browser checks the local calendar API on load and once a minute while visible. The server fetches sources independently every ten minutes on demand. Refresh allows a recheck after one minute. Failed sources retain up to 24 hours of in-memory results, with a warning. Click the update time for individual feed status. The app removes expired events even during a feed outage.

The endpoint is `GET /api/calendar` or `GET /map/api/calendar` under the original server. Live tests can depend on school schedules. Run the offline checks with `python -m unittest discover -s backend/tests -v`.

## Credits

Map data © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright). The local prototype uses the standard tile service. Review the [tile usage policy](https://operations.osmfoundation.org/policies/tiles/) before running a public service at scale. Leaflet 1.9.4, Lucide icons, Inter and Manrope licenses ship beside the assets in `backend/web`. Event imagery and descriptions come from the linked listings.

# EduEat · Campus events map

The map shows free food and public, in-person campus events in 98 college towns and cities, covering all 50 states and DC, over a rolling 14-day window. Free food comes first, but club meetings, talks and campus life events are listed too. On a phone, tap **Map** or **List** for a larger view. Select a marker to see the event, switch between nearby sessions, open the organizer’s page or get walking directions.

## Getting started

On the first visit, a start screen asks where to look:

- **Use my location** picks the covered city you are in. The location stays in the browser and also shows walking distances on each event.
- **Search** accepts a city, school or address. Covered cities and schools match instantly. Anything else is looked up with OpenStreetMap Nominatim. If the place is outside coverage, the app names the closest covered city and its distance.
- **I’m looking for** (Free food, Networking, Career or Anything) sets the first filter.

The city button in the header reopens the picker. The choice is remembered, and links carry it as `?city=boston`.

## Cities

`FEEDS` in `backend/regions.py` lists every city, school and calendar: 98 cities in all 50 states and DC. Most schools publish an official calendar, and many also have student-organization listings on Campus Labs Engage, where clubs post meetings with free food. Public city calendars (libraries, museums, parks and Luma) are added in the larger cities, and in college towns whose only school calendar goes quiet over breaks.

To add a school, add a `(city, IPEDS id, label, provider, host)` row to `FEEDS`. These providers work without new code: `localist` (`/api/2/events`), `livewhale` (`/live/ical/events`), `engage` (`*.campuslabs.com`), `clubs` (Engage on the school's own domain), `tribe` (WordPress Events Calendar), `trumba:<calendar>`, `25live:<calendar>`, `ics:<path>` (any public iCal file on the host) and `sidearm` (an athletics site's all-sports iCal; away games name another city's arena, so only home games are mapped). Schools with their own systems have adapters in `backend/universities.py`. Only events whose listing has coordinates inside the radius are mapped. When a calendar names buildings without coordinates, the event is matched against that school's own building list: `backend/venues.json` (with `VENUES` in `backend/universities.py` and `backend/nyc.py`). Each `venues.json` entry is `"name": [lat, lng, source]`, and the source must be published by the school or its city: campus map data, the calendar's places, the school's own event listings, or the city's official building footprints. Coordinates are never geocoded. Names are matched as whole words, and the longest match wins, so `hanes art center` beats `hanes`. Add a longer guard name when a short name could mean two places. A venue that is just the school or city name is never pinned. Holiday closure notices ("Library Closed: Christmas Eve") are not events and are skipped.

## Filters

The chip row combines a food filter with one topic. Tap a chip again to turn it off.

- **Free food** and **Any food** read the listing text, as described below. Student-organization listings on Engage also count the organizer's own Free Food tag.
- **Networking**, **Career**, **Talks**, **Social**, **Arts** and **Wellness** come from keywords in the title. Networking and career also read a few strong phrases in the description, such as “networking” or “recruiters”. An event can have several topics.

## Live site

The map is published at <https://jo85dingzhen.github.io/Edu-Eat/> by `.github/workflows/pages.yml`. GitHub Actions runs `backend/build_static.py` on every push to `main` and about every 30 minutes. It copies `backend/web` and writes `data/regions.json` plus one snapshot per city, such as `data/boston.json`. A calendar that fails keeps its last published events for up to 24 hours. The browser drops events that have ended since the snapshot was built. GitHub can start scheduled runs hours late or skip them, so the browser keeps showing a snapshot for up to three days and marks it Delayed. An older snapshot shows as unavailable. If GitHub cannot find the uploaded site when deploying, the workflow waits a minute and deploys again. GitHub pauses scheduled workflows in a repository with no activity for 60 days. Re-enable it from the Actions tab.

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

The local server fetches a city’s calendars when that city is first opened. The map also runs at `/map/` under the original FastAPI app when its updated requirements are installed. The Flutter sample feed remains separate. The browser map needs a Python process and internet access. No database, sign-in, map token or mobile build is required.

## How the results work

- **Now** shows sessions with a reported interval covering the current time. All-day listings follow the calendar date and can have separate venue hours. Events without an end time drop off at the advertised start.
- **Free food** looks for explicit offers like “free pizza” or “complimentary refreshments,” or the organizer's Free Food tag on Engage. **Food provided** includes those offers and statements like “lunch will be provided.” Paid offers and negative wording are filtered conservatively. Registration, audience restrictions and availability can vary. Verify the organizer’s listing.
- **What's on offer.** When a listing names the food (pizza, tacos, boba, cookies and so on), the event shows that food's icon on the pin, the list and the event card. Dietary options the listing mentions (vegetarian, vegan, gluten-free, dairy-free, nut-free, halal, kosher) appear beside it. The allergy line names what a dish usually contains, such as wheat and milk in pizza. It is a reminder, not the organizer's ingredient list.
- **Clubs.** Engage listings show the student organization that hosts them, so a free lunch can lead to a club worth joining. Week-long drives and semester-long applications are left out.
- Food offers sort first, followed by other events in chronological order. Repeated all-day entries are grouped in the default list. Pick a date to see a specific session. Nearby pins combine at smaller zoom levels. Each popup uses the selected entry’s own location.
- Saved event IDs stay in this browser. Location is requested only when pressing the location button. The app loads map tiles from OpenStreetMap and images from calendar publishers. Walking directions open Google Maps.
- This is a regional feed. Private locations, unrecognized buildings, virtual-only events and out-of-area coordinates are skipped. No login or private feed is used.

## Data and updates

The server reads only public calendars that need no sign-in, such as [Pitt Calendar](https://calendar.pitt.edu/), [CMU Events](https://events.cmu.edu/) and the other schools in `FEEDS`. Sign-in pages, private listings and member-only links are skipped. Each adapter in `backend/campus.py` or `backend/universities.py` normalizes one kind of public feed. The **Public calendars** panel in the app lists every source for the selected city.

Locally, the browser checks the calendar API on load and once a minute while visible. The server fetches sources independently every ten minutes on demand. Refresh allows a recheck after one minute. Failed sources retain up to 24 hours of in-memory results, with a warning. Click the update time for individual feed status. The app removes expired events even during a feed outage.

Locally, `GET /data/regions.json` lists cities and `GET /data/<city>.json` returns one city, the same paths the static site uses. `GET /api/calendar?region=<city>` remains for the original server at `/map/api/calendar`. Live tests can depend on school schedules. Run the offline checks with `python -m unittest discover -s backend/tests -v`.

## Credits

Map data © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright). The basemap is the [OpenFreeMap](https://openfreemap.org/) Positron style, recolored so parks and woods are green, water is blue and campuses are pale yellow. Shops, transit and place labels are removed. Place search uses [Nominatim](https://nominatim.org/). The map is drawn with MapLibre GL JS through maplibre-gl-leaflet. Leaflet 1.9.4, MapLibre, Lucide icons, Inter and Manrope licenses ship beside the assets in `backend/web`. Event imagery and descriptions come from the linked listings.

# EduEat · Campus events map

The map shows free food and public, in-person campus events in 102 college towns and cities, covering all 50 states and DC, over a rolling 14-day window. Free food comes first, but club meetings, talks and campus life events are listed too. On a phone, tap **Map** or **List** for a larger view. Select a marker to see the event, switch between nearby sessions, open the organizer’s page or get walking directions.

## Getting started

On the first visit, a start screen asks where to look:

- **Use my location** picks the covered city you are in. The location stays in the browser and also shows walking distances on each event.
- **Search** accepts a city, school or address. Covered cities and schools match instantly. Anything else is looked up with OpenStreetMap Nominatim. If the place is outside coverage, the app names the closest covered city and its distance.
- **I’m looking for** (Free food, Networking, Career or Anything) sets the first filter.

The city button in the header reopens the picker. The choice is remembered, and links carry it as `?city=boston`.

## Cities

`FEEDS` in `backend/regions.py` lists every city, school and calendar: 102 cities in all 50 states and DC. Most schools publish an official calendar, and many also have student-organization listings on Campus Labs Engage, where clubs post meetings with free food. Public city calendars (libraries, museums, parks and Luma) are added in the larger cities, and in college towns whose only school calendar goes quiet over breaks.

To add a school, add a `(city, IPEDS id, label, provider, host)` row to `FEEDS`. These providers work without new code: `localist` (`/api/2/events`), `livewhale` (`/live/ical/events`), `engage` (`*.campuslabs.com`), `clubs` (Engage on the school's own domain), `tribe` (WordPress Events Calendar), `trumba:<calendar>`, `25live:<calendar>`, `ics:<path>` (any public iCal file on the host), `libcal:<id>` (a public campus LibCal subscription) and `sidearm` (an athletics site's all-sports iCal; away games name another city's arena, so only home games are mapped). Schools with their own systems have adapters in `backend/universities.py`. Only events whose listing has coordinates inside the radius are mapped. When a calendar names buildings without coordinates, the event is matched against that school's own building list: `backend/venues.json` (with `VENUES` in `backend/universities.py` and `backend/nyc.py`). Each `venues.json` entry is `"name": [lat, lng, source]`, and the source must be published by the school or its city: campus map data, the calendar's places, the school's own event listings, or the city's official building footprints. Coordinates are never geocoded. Names are matched as whole words, and the longest match wins, so `hanes art center` beats `hanes`. Add a longer guard name when a short name could mean two places. A venue that is just the school or city name is never pinned. Holiday closure notices ("Library Closed: Christmas Eve") are not events and are skipped.

## Filters

The chip row combines a food filter with one topic. Tap a chip again to turn it off.

- **Free food** and **Any food** read the listing text, as described below. Student-organization listings on Engage also count the organizer's own Free Food tag.
- **Networking**, **Career**, **Talks**, **Social**, **Arts** and **Wellness** come from keywords in the title. Networking and career also read a few strong phrases in the description, such as “networking” or “recruiters”. An event can have several topics.

## Live site

[GitHub Pages](https://jo85dingzhen.github.io/Edu-Eat/) serves the files built by `backend/build_static.py`. Pushes to `main` and manual runs rebuild immediately. [The workflow](.github/workflows/pages.yml) also requests a check at minutes 07, 22, 37 and 52. A scheduled check skips the build when [the published report](https://jo85dingzhen.github.io/Edu-Eat/data/health.json) matches the current revision and is under 25 minutes old. A missing or unreadable report triggers a build. The target is roughly two builds an hour. [GitHub can delay or skip scheduled runs](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule).

A temporary network failure gets a retry. If a public calendar stays unavailable, its previously published sessions can remain for up to 24 hours from the last successful fetch. A sign-in page or a 401, 403 or 410 response clears that feed from the new build. The browser removes ended sessions, marks the snapshot **Delayed** after 90 minutes and stops showing it after three days.

The Actions summary reports failed calendars and New York counts. A build with no sessions or more than 20% of its calendars failing stops before upload. The last deployment remains available. To recover after a service outage, run **Deploy map to GitHub Pages** from [Actions](https://github.com/Jo85dingzhen/Edu-Eat/actions/workflows/pages.yml), then check the report timestamp and failed calendar names.

### Durham and Hanover

[Duke Athletics](https://goduke.com/calendar), [the Nasher Museum of Art](https://nasher.duke.edu/events/) and [Dartmouth Athletics](https://dartmouthsports.com/calendar) each have a separate feed. Only games at recognized home venues appear. The [Durham County Library](https://durhamcountylibrary.libcal.com/) and [Howe Library](https://thehowe.libcal.com/) calendars use public iCal exports with a small list of verified rooms and branches. Their events appear under **City**. A failure in a university calendar leaves these independent sources available.

[Dartmouth’s central page](https://home.dartmouth.edu/events) refused automated requests. It remains a manual link. The map now reads independent [library](https://libcal.dartmouth.edu/calendar/library), [research](https://libcal.dartmouth.edu/calendar/reproducibleresearch) and [writing](https://libcal.dartmouth.edu/calendar/writing-program) calendars. These cover part of the college’s programming. No Dartmouth login is used.

### Honolulu

[UH Mānoa](https://www.hawaii.edu/calendar/manoa/) publishes a month index and individual calendar files. If the campus index times out, the importer checks the [system calendar](https://hawaii.edu/calendar/uh/) for explicitly labeled Mānoa sessions. If a detail request times out, the importer can still map a published room and local start time. It leaves the end time and description blank. Access restrictions never trigger this fallback. [Home games](https://hawaiiathletics.com/calendar) refresh separately.

### Student organizations and community meals

- The public events boards for Purdue, Vanderbilt, Kansas, Georgia, UAB, Oregon, Drexel, Tulane, UCF, Auburn and UNCW include organizer food tags. The map uses approved public listings and skips long-running applications and drives. School-specific venue names are checked against the [building table](backend/venues.json) when a listing has no coordinates.
- [Chicago](https://iskconchicago.com/sunday-feast/) and [Minneapolis](https://iskconminnesota.org/) list free vegetarian meals as part of Sunday programs. Their times indicate when activities start. [Dallas](https://www.iskcondallas.org/sunday) lists separate dinner hours and a paid restaurant. Only the free dinner is mapped. The importer checks the published terms and venue before listing each series.

### Pittsburgh, Boston and Berkeley

- [Carnegie Library of Pittsburgh](https://www.carnegielibrary.org/events/) contributes programs with food at branches within 8 km of a campus. [CMU Residential Education](https://www.cmu.edu/housing/residential-experience/winter-break-resources.html) lists winter break activities at Morewood Gardens. A mention of hot chocolate alone does not establish that it is free.
- [Pittwire](https://www.pittwire.pitt.edu/features-articles/2026/12/10/christmas-day-community-meal-gifts) and the [organizer](https://www.community.pitt.edu/2026CDAP) confirm the free 2026 Christmas meal. A correction applies only to the matching live Pitt calendar session with the old year in its description.
- [Hillel JUC](https://hilleljuc.org/shabbat-holidays/shabbat-at-hillel/) lists Friday Shabbat dinners for students. The spring 2027 window uses teaching weeks in the [Pitt](https://www.registrar.pitt.edu/sites/default/files/assets/PDF/2026-2027_Extended_Calendar.pdf) and [CMU](https://www.cmu.edu/hub/calendar/docs/2627-academic-calendar.pdf) calendars. Verify later terms before extending it. Pantries and meal assistance have separate links under **Public calendars**.
- [Boston’s service schedule](https://iskconboston.org/schedules/weekly) gives dinner times. The [meal policy](https://iskconboston.org/free-food) confirms the price. [Berkeley’s Sunday program](https://iskconberkeley.us/sunday-feast/) includes a vegetarian meal after the talk. Map times show when each program starts. Check the organizer before traveling on a holiday.
- [programs.py](backend/programs.py) rechecks weekly offers and times against public pages. Street markers use approximate US Census address positions. Morewood Gardens uses the [building location](https://mapcarta.com/25024990). Localist and iCalendar feeds nationwide can supply an explicit **Free Food** tag. Free admission alone does not qualify.

### New York

- [NYC for FREE](https://www.nycforfree.co/events) lists pop-ups. EduEat checks dated food and drink offers for explicit giveaways, street addresses, coordinates and pickup times. It skips purchase requirements and repost promotions. Check the original terms before going, especially for limited quantities.
- [ISKCON at 26 Second Avenue](https://krishnanyc.com/program/bhagavad-gita/) advertises a vegetarian meal after its Saturday program. The listed time is the start of the program. The **Public calendars** panel also links to [The Bowery Mission](https://www.bowery.org/get-help/) and [Free Food Harlem](https://www.freefoodharlem.org/) for people seeking meal assistance. These services are kept separate from campus events.

- [NYU Engage](https://engage.nyu.edu/events) and [NarwhalNation](https://narwhalnation.newschool.edu/events) expose public student events and organizer food tags. NYU's own club listing takes priority over a duplicate university calendar entry.
- [Columbia Athletics](https://gocolumbialions.com/calendar), [BMCC Athletics](https://bmccathletics.com/calendar) and the [Barnard Center for Research on Women](https://bcrw.barnard.edu/events/) contribute sessions with known venues. [Columbia Arts](https://artsinitiative.columbia.edu/events/) off-campus picks appear under **City**.
- [The Museum at FIT](https://www.fitnyc.edu/museum/exhibitions/index.php) uses the exhibition date range and [published gallery hours](https://www.fitnyc.edu/museum/visit/index.php). Check special closures with the museum. Free museum admission alone never earns a food label.
- The NYC-specific venue aliases and parsers live in [nyc.py](backend/nyc.py). They use organizer coordinates and [NYC Planning GeoSearch](https://geosearch.planninglabs.nyc/) lookups for published building addresses. The app skips unknown locations.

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

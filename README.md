# EduEat

**Find free food and in-person events on and around U.S. college campuses.**

[![Build and deploy](https://github.com/Jo85dingzhen/Edu-Eat/actions/workflows/pages.yml/badge.svg)](https://github.com/Jo85dingzhen/Edu-Eat/actions/workflows/pages.yml)
[![License MIT](https://img.shields.io/badge/license-MIT-125C49)](LICENSE)
[![Python 3.11 or newer](https://img.shields.io/badge/python-3.11%2B-125C49)](#local-development)

EduEat brings university calendars, student organization listings and city events together on one map. Compare what’s happening between classes, see which organizers explicitly offer free food and check the original listing before you head out. No account is required.

**[Open the live map](https://jo85dingzhen.github.io/Edu-Eat/)** · [Watch the 24-second tour](https://jo85dingzhen.github.io/Edu-Eat/edueat.mp4) · [Browse the source guide](MAP.md) · [Check feed health](https://jo85dingzhen.github.io/Edu-Eat/data/health.json)

[![Play the EduEat tour. Switch between Pitt and CMU, filter for free food in New York and save a matcha event on mobile.](docs/edueat-poster.jpg)](https://jo85dingzhen.github.io/Edu-Eat/edueat.mp4)

*The tour uses December 2026 listings. For current availability, open the live map. [Desktop preview](docs/new-york.png) · [Mobile preview](docs/new-york-mobile.png)*

## Explore the map

| Try it | What to look for |
| --- | --- |
| [Pittsburgh](https://jo85dingzhen.github.io/Edu-Eat/?city=pittsburgh) | Compare both campus outlines, then choose [Pitt](https://jo85dingzhen.github.io/Edu-Eat/?city=pittsburgh&campus=Pitt) or [CMU](https://jo85dingzhen.github.io/Edu-Eat/?city=pittsburgh&campus=CMU) to highlight one campus. Turn on **Include city events** to see nearby programs. |
| [New York City](https://jo85dingzhen.github.io/Edu-Eat/?city=new-york&food=free) | Start with **Free food**, narrow the results to a campus or choose **City** to explore community listings. |
| [West Lafayette](https://jo85dingzhen.github.io/Edu-Eat/?city=west-lafayette&food=free) · [Lawrence](https://jo85dingzhen.github.io/Edu-Eat/?city=lawrence&food=free) | Open a student organization’s event to see the host, venue and original announcement. |

Choose **Now**, **Today** or a date within the next 14 days. Tap a pin to check the local time, save the event or open walking directions. Bookmarks stay in your browser. You can search manually or opt in to **Use my location** to find nearby campuses.

### How food offers are classified

| Filter | Evidence in the public listing |
| --- | --- |
| **Free food** | An explicit offer such as “free pizza” or “complimentary refreshments,” or an organizer’s free food tag. Free admission alone does not qualify. |
| **Any food** | Includes free offers and listings that say food will be provided without specifying the cost. |

A public listing may still require registration or a student ID. Check the organizer’s page for eligibility, changes and availability. Confirm ingredients and allergens directly with the host.

## Coverage and reliability

As of December 2026, EduEat tracks **222 public calendars** covering **130 campuses in 102 cities and college towns** across all 50 states and Washington, DC. The [source registry](backend/regions.py) defines coverage. The searchable college directory also includes schools without an active calendar.

- **Public sources only.** Collectors skip sign-in pages, private venues, online-only events and locations they cannot place on the map.
- **Refresh status.** GitHub Actions targets a refresh roughly every 30 minutes. Scheduling delays and upstream outages can affect freshness. Select the timestamp on the map to inspect individual calendars.
- **Partial results.** After a temporary fetch failure, the site can reuse a calendar’s last successful results for up to 24 hours. Restricted sources are removed from the next build. Expired events are hidden.

See the [calendar guide](MAP.md) for supported sources, location matching and recovery rules.

## Architecture

| Component | Responsibility |
| --- | --- |
| [Collectors](backend/campus.py) and [university adapters](backend/universities.py) | Read public calendar feeds and extract sessions, food offers and venue details. |
| [Calendar service](backend/map_app.py) | Normalize local times, reconcile duplicates and serve regional data during development. |
| [Static build](backend/build_static.py) and [Pages workflow](.github/workflows/pages.yml) | Test the application, validate the snapshot and publish a JSON file per region to GitHub Pages. |
| [Web client](backend/web/) | Render the interactive map with Leaflet and MapLibre, filter listings and manage local bookmarks. |

## Local development

The map requires Python 3.11 or later and internet access. It runs without a database or API keys.

```sh
git clone https://github.com/Jo85dingzhen/Edu-Eat.git
cd Edu-Eat
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r backend/map-requirements.txt
python backend/map_app.py
```

Open [http://127.0.0.1:8787/](http://127.0.0.1:8787/). On Windows, use `.venv\Scripts\Activate.ps1` to activate the environment in PowerShell. On macOS, [Open-EduEat.command](Open-EduEat.command) also starts the map.

### Tests and static builds

Run the test suite with offline fixtures.

```sh
python -m unittest discover -s backend/tests
```

Build the Pages site in `_site/`. This step contacts all configured public calendars.

```sh
python backend/build_static.py _site
```

## Contributing

[Report a listing issue or suggest a source](https://github.com/Jo85dingzhen/Edu-Eat/issues/new) with the city, campus, public URL and expected result. Omit personal details, credentials and private invitations. For a new calendar adapter, include a minimal offline fixture and a regression test for date, venue and food classification.

The [original CampusFeeds mobile prototype](docs/campusfeeds.md) is archived separately.

## License and credits

EduEat’s original software and accompanying documentation are available under the [MIT License](LICENSE). Copyright © 2026 Joseph Zhang.

Third-party libraries, icons and fonts retain their own licenses. See the notices in [vendor](backend/web/vendor/) and [fonts](backend/web/fonts/). The software license does not cover the promotional media or third-party event descriptions, images and map data.

Map data © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright). Basemap by [OpenFreeMap](https://openfreemap.org/) and [OpenMapTiles](https://openmaptiles.org/). See [map credits](MAP.md#credits) for details.

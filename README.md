# EduEat

Find campus events with free food, see where they happen and check the original listing before you walk over.

**[Open the map](https://jo85dingzhen.github.io/Edu-Eat/)** · [Free food in NYC](https://jo85dingzhen.github.io/Edu-Eat/?city=new-york&food=free) · [Free food in Pittsburgh](https://jo85dingzhen.github.io/Edu-Eat/?city=pittsburgh&food=free) · [Pitt](https://jo85dingzhen.github.io/Edu-Eat/?city=pittsburgh&campus=Pitt) · [CMU](https://jo85dingzhen.github.io/Edu-Eat/?city=pittsburgh&campus=CMU) · [Refresh status](https://jo85dingzhen.github.io/Edu-Eat/data/health.json)

[![EduEat in New York with campus labels, a free food filter and events beside the map](docs/new-york.png)](https://jo85dingzhen.github.io/Edu-Eat/?city=new-york)

*New York, December 2026 · [Mobile view](docs/new-york-mobile.png) · Map by [OpenFreeMap](https://openfreemap.org/) and [OpenMapTiles](https://openmaptiles.org/) with [OpenStreetMap data](https://www.openstreetmap.org/copyright).*

## Try it between classes

1. Search for a school or choose **Use my location**. A city view highlights the campuses together. Select one to focus on its buildings and events.
2. Pick **Today** or **Now**. **Free food** requires an explicit offer or an organizer tag. **Any food** also includes listings where food is provided but the price is unclear.
3. Open a pin for the venue, walking directions and organizer link. Check registration and eligibility there. Bookmarks stay in your browser.

## Coverage

The map brings together **222 public calendars** for **130 schools** in **102 cities and college towns** across all 50 states and DC. It shows the next 14 days. The wider college directory also helps you find nearby listings or a school's own website. Some schools have no public events during breaks.

In [Pittsburgh](https://jo85dingzhen.github.io/Edu-Eat/?city=pittsburgh&food=free), choose Pitt or CMU to focus on campus. Turn on **Include city events** for nearby library programs and student dinners. Open **Public calendars** for pantry hours and community meals. [Boston](https://jo85dingzhen.github.io/Edu-Eat/?city=boston&food=free) and [Berkeley](https://jo85dingzhen.github.io/Edu-Eat/?city=bay-area&campus=Berkeley&nearby=1&food=free) also list weekly programs that include a free vegetarian meal.

In [New York](https://jo85dingzhen.github.io/Edu-Eat/?city=new-york), switch between NYU, Columbia, Barnard, The New School and seven other campuses. Choose **City** for nearby parks, museums, arts events and Luma listings. Select the update time to see which sources responded and when.

Student organizations publish food offers on [Purdue BoilerLink](https://boilerlink.purdue.edu/events), [KU’s events board](https://ku.campuslabs.com/engage/events) and other public campus calendars. Try [West Lafayette](https://jo85dingzhen.github.io/Edu-Eat/?city=west-lafayette&food=free), [Lawrence](https://jo85dingzhen.github.io/Edu-Eat/?city=lawrence&food=free) or [Chicago](https://jo85dingzhen.github.io/Edu-Eat/?city=chicago&food=free). Check the organizer’s page for eligibility, especially during school breaks.

[Duke and Durham](https://jo85dingzhen.github.io/Edu-Eat/?city=durham) and [Dartmouth and Hanover](https://jo85dingzhen.github.io/Edu-Eat/?city=hanover) combine campus calendars, home games and nearby library events. Their feeds refresh independently.

## How it works

| Stage | What happens |
| --- | --- |
| [Collect](backend/campus.py) | Python reads public calendars, iCal feeds and organizer listings without a login. |
| [Locate](backend/nyc.py) | Published coordinates and campus building names place sessions on the map. Private addresses, unknown venues and virtual-only listings are skipped. |
| [Reconcile](backend/map_app.py) | Local times, duplicate sessions and expired events are resolved before publishing. |
| [Publish](.github/workflows/pages.yml) | GitHub Actions runs tests and checks the snapshot before GitHub Pages serves one JSON file per city. |
| [Explore](backend/web/) | JavaScript, Leaflet and MapLibre render the map, filters and saved events. |

Updates target about 30 minutes. GitHub scheduling can run late. The map flags delayed or partial results. See [calendar sources and recovery](MAP.md) or the [latest builds](https://github.com/Jo85dingzhen/Edu-Eat/actions/workflows/pages.yml).

## Run locally

Use Python 3.11 or later. The map requires internet access and works without a database or API keys.

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r backend/map-requirements.txt
python backend/map_app.py
```

Visit [localhost:8787](http://127.0.0.1:8787/). On macOS you can also open **Open-EduEat.command**. On Windows, activate the environment with `.venv\Scripts\Activate.ps1` in PowerShell.

### Test and build

```sh
python -m unittest discover -s backend/tests
python backend/build_static.py _site
```

The tests use offline fixtures. The static build fetches all public feeds. To suggest a missing school or report an incorrect event, [open an issue](https://github.com/Jo85dingzhen/Edu-Eat/issues/new) with the city, campus and public organizer URL. Omit personal details and private invitations.

The original [CampusFeeds mobile prototype](docs/campusfeeds.md) is archived separately from the live map.

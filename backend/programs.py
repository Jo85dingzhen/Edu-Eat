"""Public food programs. Recheck organizer terms on each refresh, even for weekly events."""

import re
from datetime import date, datetime, time, timedelta

from bs4 import BeautifulSoup

CMU_BREAK = "https://www.cmu.edu/housing/residential-experience/winter-break-resources.html"
HILLEL = "https://hilleljuc.org/shabbat-holidays/shabbat-at-hillel/"
CHICAGO = "https://iskconchicago.com/sunday-feast/"
DALLAS = "https://www.iskcondallas.org/sunday"
MINNESOTA = "https://iskconminnesota.org/"
BERKELEY = "https://iskconberkeley.us/sunday-feast/"
BOSTON = "https://iskconboston.org/schedules/weekly"
BOSTON_MEALS = "https://iskconboston.org/free-food"
BOSTON_ADDRESS = "https://iskconboston.org/contact"

PAUSED = re.compile(
    r"\b(cancel+ed|postponed|sold out|on hiatus|no (?:program|dinner|meal|service|feast)|except|"
    r"suspended|closed|paused|not free|no longer|members only|temporarily|rescheduled|private event|invitation only)\b"
)


def confirmed(get, url, *terms):
    doc = BeautifulSoup(get(url).decode("utf-8"), "html.parser")
    if url == MINNESOTA:
        # Recurring donation cancellation terms are unrelated to the Sunday program.
        for form in doc.select("#paypal-donate-form"):
            form.decompose()
    listing = " ".join(doc.stripped_strings).casefold().replace("–", "-")
    listing = " ".join(listing.split())
    # A changed schedule is a withdrawal, not a network failure. Don't restore old pins.
    return not PAUSED.search(listing) and all(term in listing for term in terms)


def weekdays(today, days, weekday):
    for offset in range((weekday - today.weekday()) % 7, days, 7):
        yield today + timedelta(days=offset)


def weekly(today, days, weekday, start, end=None, **fields):
    for day in weekdays(today, days, weekday):
        yield dict(fields, start=datetime.combine(day, start), end=datetime.combine(day, end) if end else None)


# Public street addresses checked against the US Census address ranges. These are
# approximate street pins, not room locations. No runtime geocoding or user location.
def hillel(get, today, days):
    # Common teaching weeks per Pitt and CMU's 2026–27 academic calendars (see MAP.md).
    # Do not extrapolate across breaks, finals, or an unverified future semester.
    weeks = ((date(2027, 1, 11), date(2027, 3, 5)), (date(2027, 3, 15), date(2027, 4, 23)))
    dates = [day for day in weekdays(today, days, 4)
             if any(first <= day <= last for first, last in weeks)]
    if dates and confirmed(get, HILLEL, "every friday night during the school year",
                           "all shabbat meals are no fee for our students",
                           "shabbat dinner | 6:30 pm", "4607 forbes avenue"):
        for day in dates:
            yield dict(title="Student Shabbat dinner at Hillel JUC", place="Hillel JUC, 4607 Forbes Avenue",
                       coords=(40.444515, -79.948493), start=datetime.combine(day, time(18, 30)), end=None,
                       link=HILLEL, summary="Free dinner for students at the Friday Shabbat gathering. "
                       "Check with Hillel for this week’s program and registration.")


def berkeley(get, today, days):
    if confirmed(get, BERKELEY, "every sunday", "free vegetarian feast served to all attendees",
                 "4:30 pm - 8:30 pm", "2334 stuart st, berkeley"):
        yield from weekly(today, days, 6, time(16, 30), time(20, 30),
                          title="Sunday Feast and kirtan at ISKCON Berkeley",
                          place="ISKCON Berkeley, 2334 Stuart St", coords=(37.859262, -122.260965),
                          link=BERKELEY, summary="Free vegetarian meal for attendees after chanting and a spiritual talk. "
                          "The time shown is the start of the program. Donations are optional.")


def chicago(get, today, days):
    if confirmed(get, CHICAGO, "every sunday at 5:00 pm - 8:00 pm", "1716 w lunt ave. chicago",
                 "a sumptuous vegetarian feast", "everyone is invited to attend", "cost: free though donations"):
        yield from weekly(today, days, 6, time(17), time(20), title="Sunday Feast and kirtan at ISKCON Chicago",
                          place="ISKCON Chicago, 1716 W Lunt Ave", coords=(42.009064, -87.672657), link=CHICAGO,
                          summary="Free vegetarian meal with the Sunday program. Donations are optional. "
                          "The listed time is the program start.")


def dallas(get, today, days):
    if confirmed(get, DALLAS, "a free dinner served on sundays from 6:30pm - 8:30pm", "5430 gurley ave, dallas",
                 "vegetarian dinner", "either outside or upstairs in the community hall"):
        yield from weekly(today, days, 6, time(18, 30), time(20, 30), title="Sunday dinner at ISKCON Dallas",
                          place="ISKCON Dallas, 5430 Gurley Ave", coords=(32.793676, -96.750731), link=DALLAS,
                          summary="Free vegetarian dinner outside or upstairs in the community hall. "
                          "The restaurant is a separate paid option.")


def minneapolis(get, today, days):
    if confirmed(get, MINNESOTA, "free vegetarian feast", "open to everyone, every sunday",
                 "sun 4:00-7:30 pm", "4000 minnehaha ave, minneapolis"):
        yield from weekly(today, days, 6, time(16), time(19, 30), title="Sunday Feast and kirtan at ISKCON Minnesota",
                          place="ISKCON Minnesota, 4000 Minnehaha Ave", coords=(44.930479, -93.221329),
                          link=MINNESOTA, summary="Free vegetarian meal as part of the Sunday gathering. "
                          "The program starts with chanting and a class.")


def boston(get, today, days):
    # The weekly schedule gives serving times. Only the food page confirms the price.
    if (confirmed(get, BOSTON, "sunday feast program starts at 4:00 p.m.", "7:00 prasadam feast (dinner)",
                  "wednesday feast program starts at 6:15 p.m.", "7:45 - prasadam feast (dinner)")
            and confirmed(get, BOSTON_MEALS, "we distribute free food (prasadam) after temple services on sunday, "
                          "saturday and wednesday", "vegetarian meal")
            and confirmed(get, BOSTON_ADDRESS, "72 commonwealth ave. boston")):
        for weekday, start, dinner in ((6, time(16), "7 pm"), (2, time(18, 15), "7:45 pm")):
            yield from weekly(today, days, weekday, start, title="ISKCON Boston service and vegetarian dinner",
                              place="ISKCON Boston, 72 Commonwealth Ave", coords=(42.352527, -71.074800),
                              link=BOSTON, summary=f"Free vegetarian dinner at {dinner} after the temple service. "
                              "The time shown is the start of the service.")


def cmu_break(get, today, days):
    # The housing page omits the year and repeats an unrelated trip description
    # under Cookies and Crafts. Use only timed, on-site entries with matching weekdays.
    if today > date(2027, 1, 11) or today + timedelta(days=days) <= date(2026, 12, 16):
        return
    doc = BeautifulSoup(get(CMU_BREAK).decode("utf-8"), "html.parser")
    for card in doc.select(".boxes > div"):
        parts = list(card.stripped_strings)
        if len(parts) < 3 or parts[2] != "Morewood Gardens Lounge" or PAUSED.search(" ".join(parts).casefold()):
            continue
        title, when, place = parts[:3]
        match = re.fullmatch(r"(\w+), (Dec|Jan)\. (\d+), (\d+)(?::(\d{2}))? ([ap])\.m\.", when)
        if not match:
            continue
        weekday, month, day, hour, minute, ampm = match.groups()
        year, number = (2026, 12) if month == "Dec" else (2027, 1)
        if not 1 <= int(hour) <= 12:
            continue
        try:
            start = datetime(year, number, int(day), int(hour) % 12 + (12 if ampm == "p" else 0), int(minute or 0))
        except ValueError:
            continue
        if start.strftime("%A") != weekday or not today <= start.date() < today + timedelta(days=days):
            continue
        summary = "CMU Residential Education winter break activity. Check the housing page for sign-up details."
        if title == "Hot Chocolate and Junk Bingo" and any("Enjoy hot chocolate" in s for s in parts[3:]):
            summary = "Enjoy hot chocolate during bingo."
        elif title == "Soup Party!" and any("bowl or two of soup" in s for s in parts[3:]):
            summary = "Enjoy soup with other students during winter break."
        elif title != "Holiday Cookies and Crafts":
            continue
        yield dict(title=title, place=place, coords=(40.44554, -79.94309), start=start, end=None,
                   link=CMU_BREAK, summary=summary)

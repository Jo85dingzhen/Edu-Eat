"""Public calendar coverage. A metro, a campus (IPEDS UNITID) and a feed are distinct."""

import json
from pathlib import Path
from zoneinfo import ZoneInfo

DIRECTORY = {
    s["id"]: s
    for s in json.loads(Path(__file__).with_name("web").joinpath("schools.json").read_text(encoding="utf-8"))
}

# (metro, campus id, filter label, provider, public host)
# provider "ics:<path>" reads a public iCal file on the host; "sidearm" reads an athletics
# site's all-sports iCal, where only home games match a campus venue.
FEEDS = [
    ("new-york", 193900, "NYU", "livewhale", "events.nyu.edu"),
    ("new-york", 190150, "Columbia", "law", "www.law.columbia.edu"),
    ("new-york", 189097, "Barnard", "engage", "barnard.campuslabs.com"),
    ("new-york", 190594, "Hunter", "tribe", "www.hunter.cuny.edu"),
    ("new-york", 190549, "Brooklyn College", "tribe", "www.brooklyn.edu"),
    ("new-york", 190521, "BMCC", "tribe", "www.bmcc.cuny.edu"),
    ("new-york", 190424, "Weill Cornell", "localist", "events.weill.cornell.edu"),
    ("new-york", 193405, "Mount Sinai", "localist", "events.mountsinaihealth.org"),
    ("new-york", 191241, "Fordham", "localist", "calendar.fordham.edu"),
    ("new-york", 191126, "FIT", "tribe", "events.fitnyc.edu"),
    ("new-york", 193654, "The New School", "clubs", "narwhalnation.newschool.edu"),
    ("new-york", 190150, "Columbia", "sidearm", "gocolumbialions.com"),
    ("new-york", 190521, "BMCC", "sidearm", "bmccathletics.com"),
    ("boston", 166027, "Harvard", "livewhale", "events.college.harvard.edu"),
    ("boston", 166683, "MIT", "localist", "calendar.mit.edu"),
    ("boston", 167358, "Northeastern", "localist", "calendar.northeastern.edu"),
    ("bay-area", 243744, "Stanford", "localist", "events.stanford.edu"),
    ("bay-area", 110635, "Berkeley", "livewhale", "events.berkeley.edu"),
    ("bay-area", 110699, "UCSF", "localist", "calendar.ucsf.edu"),
    ("bay-area", 122931, "Santa Clara", "livewhale", "events.scu.edu"),
    ("san-diego", 110680, "UC San Diego", "localist", "calendar.ucsd.edu"),
    ("ann-arbor", 170976, "UMich", "clubs", "maizepages.umich.edu"),
    ("college-park", 163286, "UMD", "clubs", "terplink.umd.edu"),
    ("chicago", 144050, "UChicago", "livewhale", "events.uchicago.edu"),
    ("chicago", 144740, "DePaul", "localist", "events.depaul.edu"),
    ("los-angeles", 110662, "UCLA", "ucla", "community.ucla.edu"),
    ("los-angeles", 123961, "USC", "localist", "calendar.usc.edu"),
    ("washington-dc", 131496, "Georgetown", "livewhale", "events.georgetown.edu"),
    ("washington-dc", 131469, "GW", "localist", "calendar.gwu.edu"),
    ("austin", 228778, "UT Austin", "localist", "calendar.utexas.edu"),
    ("houston", 225511, "UH", "engage", "uh.campuslabs.com"),
    ("houston", 227757, "Rice", "livewhale", "events.rice.edu"),
    ("providence", 217156, "Brown", "livewhale", "events.brown.edu"),
    ("ithaca", 190415, "Cornell", "localist", "events.cornell.edu"),
    ("boulder", 126614, "CU Boulder", "localist", "calendar.colorado.edu"),
    ("miami", 133951, "FIU", "localist", "calendar.fiu.edu"),
    ("miami", 135717, "Miami Dade", "localist", "calendar.mdc.edu"),
    ("miami", 135726, "U Miami", "localist", "events.miami.edu"),
    ("albany", 196060, "UAlbany", "engage", "albany.campuslabs.com"),
    ("albany", 196060, "UAlbany", "localist", "events.albany.edu"),
    ("buffalo", 196088, "UB", "engage", "buffalo.campuslabs.com"),
    ("geneseo", 196167, "SUNY Geneseo", "localist", "events.geneseo.edu"),
    ("rochester", 195030, "URochester", "localist", "events.rochester.edu"),
    ("syracuse", 196413, "Syracuse", "localist", "events.syracuse.edu"),
    ("old-westbury", 194091, "New York Tech", "livewhale", "events.nyit.edu"),
    ("hanover", 182670, "Dartmouth", "libcal:214", "libcal.dartmouth.edu"),
    ("hanover", 182670, "Dartmouth", "libcal:17691", "libcal.dartmouth.edu"),
    ("hanover", 182670, "Dartmouth", "libcal:18342", "libcal.dartmouth.edu"),
    ("hanover", 182670, "Dartmouth", "sidearm", "dartmouthsports.com"),
    ("new-haven", 130794, "Yale", "localist", "events.yale.edu"),
    ("storrs", 129020, "UConn", "livewhale", "events.uconn.edu"),
    ("newark-de", 130943, "UDel", "localist", "events.udel.edu"),
    ("tallahassee", 134097, "FSU", "localist", "calendar.fsu.edu"),
    ("athens-ga", 139959, "UGA", "localist", "calendar.uga.edu"),
    ("bloomington", 151351, "IU Bloomington", "livewhale", "events.iu.edu"),
    ("west-lafayette", 243780, "Purdue", "localist", "events.purdue.edu"),
    ("lawrence", 155317, "KU", "localist", "calendar.ku.edu"),
    ("manhattan-ks", 155399, "K-State", "localist", "events.k-state.edu"),
    ("baton-rouge", 159391, "LSU", "localist", "calendar.lsu.edu"),
    ("houghton", 171128, "Michigan Tech", "localist", "events.mtu.edu"),
    ("rolla", 178411, "Missouri S&T", "localist", "calendar.mst.edu"),
    ("raleigh", 199193, "NC State", "localist", "calendar.ncsu.edu"),
    ("winston-salem", 199847, "Wake Forest", "localist", "events.wfu.edu"),
    ("eugene", 209551, "Oregon", "localist", "calendar.uoregon.edu"),
    ("kingston-ri", 217484, "URI", "localist", "events.uri.edu"),
    ("knoxville", 221759, "UT Knoxville", "localist", "calendar.utk.edu"),
    ("nashville", 221999, "Vanderbilt", "livewhale", "events.vanderbilt.edu"),
    ("college-station", 228723, "Texas A&M", "livewhale", "calendar.tamu.edu"),
    ("fort-worth", 228875, "TCU", "localist", "calendar.tcu.edu"),
    ("dallas", 228787, "UT Dallas", "localist", "calendar.utdallas.edu"),
    ("dallas", 228635, "UT Southwestern", "localist", "events.utsouthwestern.edu"),
    ("seattle", 236948, "UW Seattle", "trumba:sea_campus", "www.washington.edu/calendar"),
    ("minneapolis", 174066, "UMN", "livewhale", "events.tc.umn.edu"),
    ("st-louis", 179867, "WashU", "localist", "happenings.wustl.edu"),
    ("charlottesville", 234076, "UVA", "engage", "virginia.campuslabs.com"),
    ("philadelphia", 215062, "Penn", "penn_museum", "www.penn.museum"),
    ("princeton", 186131, "Princeton", "princeton", "concerts.princeton.edu"),
    ("princeton", 186131, "Princeton", "ics:/feed/events.ics", "www.princeton.edu"),
    ("durham", 198419, "Duke", "duke", "calendar.duke.edu"),
    ("durham", 198419, "Duke", "sidearm", "goduke.com"),
    ("chapel-hill", 199120, "UNC", "clubs", "heellife.unc.edu"),
    ("atlanta", 139755, "Georgia Tech", "engage", "gatech.campuslabs.com"),
    ("cincinnati", 201885, "Cincinnati", "clubs", "campuslink.uc.edu"),
    ("south-bend", 152080, "Notre Dame", "engage", "nd.campuslabs.com"),
    ("gainesville", 134130, "UF", "engage", "ufl.campuslabs.com"),
    ("gainesville", 134130, "UF", "livewhale", "calendar.ufl.edu"),
    ("madison", 240444, "UW–Madison", "wisconsin", "today.wisc.edu"),
    ("morgantown", 238032, "WVU", "localist", "cal.wvu.edu"),
    ("birmingham", 100663, "UAB", "localist", "calendar.uab.edu"),
    ("tuscaloosa", 100751, "Alabama", "localist", "calendar.ua.edu"),
    ("riverside", 110671, "UC Riverside", "localist", "events.ucr.edu"),
    ("corvallis", 209542, "Oregon State", "localist", "events.oregonstate.edu"),
    ("reno", 182290, "UNR", "localist", "events.unr.edu"),
    ("athens-oh", 204857, "Ohio University", "localist", "calendar.ohio.edu"),
    ("boise", 142115, "Boise State", "localist", "events.boisestate.edu"),
    ("denver", 127060, "Denver", "livewhale", "calendar.du.edu"),
    ("salt-lake-city", 230764, "Utah", "utah", "events.utah.edu"),
    ("detroit", 172644, "Wayne State", "wayne", "events.wayne.edu"),
    # Student-organization listings (Campus Labs Engage) carry the organizer's Free Food perk.
    ("fairbanks", 102614, "UAF", "25live:public-event-calendar-fairbanks", "www.uaf.edu/calendars"),
    ("anchorage", 102553, "UAA", "25live:uaa-student", "www.uaa.alaska.edu/calendars"),
    ("fayetteville-ar", 106397, "Arkansas", "localist", "calendars.uark.edu"),
    ("iowa-city", 153658, "Iowa", "uiowa", "events.uiowa.edu"),
    ("iowa-city", 153658, "Iowa", "engage", "uiowa.campuslabs.com"),
    ("lexington", 157085, "Kentucky", "engage", "uky.campuslabs.com"),
    ("louisville", 157289, "UofL", "localist", "localist.louisville.edu"),
    ("louisville", 157289, "UofL", "engage", "louisville.campuslabs.com"),
    ("orono", 161253, "UMaine", "tribe", "umaine.edu/calendar"),
    ("portland-me", 161554, "Southern Maine", "tribe", "usm.maine.edu/calendar-of-events"),
    ("oxford-ms", 176017, "Ole Miss", "localist", "eventcalendar.olemiss.edu"),
    ("starkville", 176080, "Mississippi State", "engage", "msstate.campuslabs.com"),
    ("hattiesburg", 176372, "Southern Miss", "localist", "calendar.usm.edu"),
    ("hattiesburg", 176372, "Southern Miss", "sidearm", "southernmiss.com"),
    ("bozeman", 180461, "Montana State", "engage", "montanastate.campuslabs.com"),
    ("missoula", 180489, "Montana", "engage", "umt.campuslabs.com"),
    ("missoula", 180489, "Montana", "sidearm", "gogriz.com"),
    ("omaha", 181394, "UNO", "localist", "events.unomaha.edu"),
    ("omaha", 181394, "UNO", "engage", "unomaha.campuslabs.com"),
    ("omaha", 181002, "Creighton", "clubs", "cuinvolved.creighton.edu"),
    ("lincoln", 181464, "UNL", "engage", "unl.campuslabs.com"),
    ("grand-forks", 200280, "UND", "localist", "calendar.und.edu"),
    ("norman", 207500, "OU", "livewhale", "calendar.ou.edu"),
    ("stillwater", 207388, "Oklahoma State", "localist", "events.okstate.edu"),
    ("edmond", 206941, "UCO", "livewhale", "calendar.uco.edu"),
    ("charleston-sc", 217819, "CofC", "localist", "calendar.charleston.edu"),
    ("charleston-sc", 217819, "CofC", "engage", "cofc.campuslabs.com"),
    ("clemson", 217882, "Clemson", "livewhale", "events.clemson.edu"),
    ("clemson", 217882, "Clemson", "engage", "clemson.campuslabs.com"),
    ("columbia-sc", 218663, "South Carolina", "engage", "sc.campuslabs.com"),
    ("vermillion", 219471, "USD", "25live:USDPublicCalendar", "calendar.usd.edu"),
    ("vermillion", 219471, "USD", "sidearm", "goyotes.com"),
    ("burlington", 231174, "UVM", "localist", "events.uvm.edu"),
    ("burlington", 230852, "Champlain", "tribe", "www.champlain.edu"),
    ("laramie", 240727, "Wyoming", "trumba:engage-uw", "www.uwyo.edu/uw/calendar"),
    ("tempe", 104151, "ASU", "asu", "asuevents.asu.edu"),
    ("flagstaff", 105330, "NAU", "engage", "nau.campuslabs.com"),
    ("albuquerque", 187985, "UNM", "unm", "unmevents.unm.edu"),
    ("las-cruces", 188030, "NMSU", "clubs", "crimsonconnection.nmsu.edu"),
    ("honolulu", 141574, "UH Mānoa", "manoa", "www.hawaii.edu"),
    ("honolulu", 141574, "UH Mānoa", "sidearm", "hawaiiathletics.com"),
    ("chicago", 146719, "Loyola Chicago", "localist", "events.luc.edu"),
    ("dallas", 228246, "SMU", "sidearm", "smumustangs.com"),
    ("philadelphia", 212054, "Drexel", "clubs", "dragonlink.drexel.edu"),
    ("west-lafayette", 243780, "Purdue", "clubs", "boilerlink.purdue.edu"),
    ("nashville", 221999, "Vanderbilt", "clubs", "anchorlink.vanderbilt.edu"),
    ("lawrence", 155317, "KU", "engage", "ku.campuslabs.com"),
    ("athens-ga", 139959, "UGA", "engage", "uga.campuslabs.com"),
    ("birmingham", 100663, "UAB", "engage", "uab.campuslabs.com"),
    ("eugene", 209551, "Oregon", "engage", "uoregon.campuslabs.com"),
    ("new-orleans", 160755, "Tulane", "engage", "tulane.campuslabs.com"),
    ("orlando", 132903, "UCF", "engage", "ucf.campuslabs.com"),
    ("orlando", 132903, "UCF", "ics:/upcoming/feed.ics", "events.ucf.edu"),
    ("auburn", 100858, "Auburn", "engage", "auburn.campuslabs.com"),
    ("auburn", 100858, "Auburn", "localist", "calendar.auburn.edu"),
    ("wilmington-nc", 199218, "UNCW", "engage", "uncw.campuslabs.com"),
]

# Cities with several campuses or a larger catchment than the 10 km default.
METROS = {
    "pittsburgh": ("Pittsburgh", (40.4439, -79.9515), 3.5),
    "new-york": ("New York", (40.7400, -73.9850), 18),
    "boston": ("Boston", (42.3500, -71.0800), 10),
    "bay-area": ("San Francisco Bay Area", (37.6300, -122.2100), 60),
    "chicago": ("Chicago", (41.891, -87.634), 17),
    "los-angeles": ("Los Angeles", (34.0224, -118.2851), 20),
    "washington-dc": ("Washington", (38.8997, -77.0486), 12),
    "austin": ("Austin", (30.2849, -97.7341), 15),
    "houston": ("Houston", (29.7174, -95.4018), 15),
    "boulder": ("Boulder", (40.0076, -105.2659), 12),
    "san-diego": ("San Diego", (32.87775, -117.23587), 20),
    "south-bend": ("South Bend", (41.70306, -86.23896), 10),
    "miami": ("Miami", (25.7562, -80.3755), 25),
    "dallas": ("Dallas", (32.9847, -96.7472), 26),
    "buffalo": ("Buffalo", (42.9650, -78.8150), 18),
    # IPEDS lists these campuses under their own post offices.
    "oxford-ms": ("Oxford", (34.36553, -89.53743), 10),
    "starkville": ("Starkville", (33.45485, -88.79014), 10),
    # ASU's Tempe and Downtown Phoenix campuses share one calendar.
    "tempe": ("Tempe", (33.41772, -111.93438), 14),
}


def timezone_name(key, state):
    if state in {"CA", "OR", "WA", "NV"}:
        return "America/Los_Angeles"
    if state in {"CO", "UT", "ID", "MT", "NM", "WY"}:
        return "America/Denver"
    if state in {"IL", "KS", "LA", "MO", "TX", "AR", "WI", "MN", "IA", "AL", "MS", "OK", "ND", "NE", "SD"} or key == "nashville":
        return "America/Chicago"
    return {"AZ": "America/Phoenix", "AK": "America/Anchorage", "HI": "Pacific/Honolulu"}.get(state, "America/New_York")


REGIONS = {}


def register(key, uid, label):
    school = DIRECTORY[uid]
    name, center, radius = METROS.get(key, (school["city"], school["center"], 10))
    if key not in REGIONS:
        REGIONS[key] = {
            "name": name, "state": school["state"], "center": center, "radius": radius,
            "timezone": timezone_name(key, school["state"]), "campuses": {}, "schools": [],
        }
    area = REGIONS[key]
    area["campuses"][label] = uid
    area["schools"] = list(area["campuses"])


register("pittsburgh", 215293, "Pitt")
register("pittsburgh", 211440, "CMU")
for metro, unit, campus, _, _ in FEEDS:
    register(metro, unit, campus)


def zone(region):
    return ZoneInfo(REGIONS[region or "pittsburgh"]["timezone"])

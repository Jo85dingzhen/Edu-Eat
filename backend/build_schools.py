"""Regenerate the small public directory and campus outlines, independently of calendar refreshes.

Run python backend/build_schools.py. Only the two JSON files belong in the site.
Inputs are NCES IPEDS 2025 HD and IC, and Census TIGERweb Colleges and Universities.
"""

import csv
import io
import json
import math
import re
import ssl
from collections import defaultdict
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import Request, urlopen
from zipfile import ZipFile

import certifi

WEB = Path(__file__).with_name("web")
IPEDS = "https://nces.ed.gov/ipeds/complete-data-files/"
TIGER = (
    "https://tigerweb.geo.census.gov/arcgis/rest/services/TIGERweb/"
    "tigerWMS_PhysicalFeatures/MapServer/21/query?"
    "where=1%3D1&outFields=*&outSR=4326&geometryPrecision=5&f=geojson"
)
# The geographic file uses older or shorter names for some schools. Match by
# name AND proximity, never by the nearest point alone (e.g. Pitt / CMU).
LANDMARK_NAMES = {
    104151: ["Arizona State University Tempe"],
    110422: ["California Polytechnic State University"],
    110583: ["California State University Long Bch"],
    110635: ["University of California"],
    110644: ["University of California"],
    110653: ["Univ of Califorina Irvine"],
    110662: ["University of California"],
    110680: ["University of California"],
    126614: ["University of Colorado"],
    126818: ["Colorado State University"],
    130794: ["Yale University Medical Campus", "Yale University Athletic Field"],
    139959: ["University of Georgia Health Sciences Campus"],
    141574: ["University of Hawai'i"],
    145637: ["University of Illinois"],
    151111: ["Indiana University-Purdue University Indianapolis"],
    151351: ["Indiana University"],
    159391: ["Louisiana State University"],
    163286: ["University of Maryland"],
    170976: ["University of Michigan"],
    174066: ["University of Minnesota"],
    178396: ["University of Missouri"],
    179566: ["Missouri State University"],
    181464: ["University of Nebraska"],
    186380: ["Rutgers University"],
    190150: ["Columbia University"],
    190424: ["Weill Cornell Medical College"],
    190512: ["City University of New York Baruch College"],
    190549: ["Brooklyn College"],
    190567: ["City College of New York"],
    190594: ["Hunter College"],
    193405: ["Mount Sinai School of Medicine"],
    193900: ["Polytechnic Institute of New York University"],
    194091: ["New York Institute of Technology Old Westbury"],
    194578: ["Pratt Insititute"],  # Spelling in TIGERweb.
    196060: ["State University of New York at Albany"],
    196088: ["State University of New York at Buffalo"],
    196167: ["State University of New York at Geneseo"],
    199120: ["University of North Carolina Chapel Hill"],
    199139: ["University of North Carolina Charlotte"],
    199193: ["North Carolina State University"],
    203517: ["Kent State University"],
    207500: ["University of Oklahoma"],
    215293: ["University of Pittsburgh"],
    218663: ["University of South Carolina"],
    221759: ["University of Tennessee"],
    227368: ["University of Texas Pan American"],
    228459: ["Texas State University San Marcos"],
    228723: ["Texas A & M University"],
    228769: ["University of Texas Arlington"],
    228778: ["University of Texas"],
    228787: ["University of Texas Dallas"],
    228796: ["University of Texas el Paso"],
    229027: ["University of Texas San Antonio"],
    236948: ["University of Washington"],
    240444: ["University of Wisconsin"],
}
ALIASES = {
    104151: "ASU|ASU Tempe",
    110635: "UC Berkeley|Cal",
    110653: "UCI|UC Irvine",
    110662: "UCLA",
    110680: "UCSD|UC San Diego",
    110699: "UCSF|UC San Francisco",
    126614: "CU Boulder",
    131469: "GWU",
    139755: "Georgia Tech|GT",
    144050: "UChicago",
    145637: "UIUC|U of I",
    163286: "UMD|UMD College Park",
    166027: "Harvard",
    166683: "MIT",
    167358: "NEU",
    170976: "UMich",
    174066: "UMN|UMN Twin Cities",
    179867: "WashU|WUSTL",
    190150: "Columbia",
    190521: "BMCC",
    193900: "NYU|NYU Tandon",
    199120: "UNC|UNC Chapel Hill",
    211440: "CMU|Carnegie Mellon",
    215062: "UPenn|Penn",
    215293: "Pitt|UPitt",
    228723: "TAMU|Texas A&M",
    228778: "UT Austin|UTexas",
    234076: "UVA",
    236948: "UW Seattle|UDub",
    240444: "UW Madison",
}


def download(url):
    ctx = ssl.create_default_context()
    ctx.load_verify_locations(certifi.where())
    with urlopen(Request(url, headers={"User-Agent": "EduEat directory builder"}), timeout=90, context=ctx) as f:
        return f.read()


def read_ipeds(kind):
    with ZipFile(io.BytesIO(download(f"{IPEDS}{kind}2025.zip"))) as archive:
        with archive.open(f"{kind.lower()}2025.csv") as f:
            yield from csv.DictReader(io.TextIOWrapper(f, encoding="utf-8-sig"))


def directory(hd, ic):
    # Directory locations are reference points, not event venues. Keep only
    # open degree-granting institutions with a physical presence and coordinates.
    physical = {r["UNITID"] for r in ic if r["DISTNCED"] == "2"}
    for r in hd:
        if (r["UNITID"] not in physical or r["ACT"] not in {"A", "N", "R"}
                or r["OPENPUBL"] != "1" or r["DEGGRANT"] != "1" or int(r["FIPS"]) > 56
                or r["SECTOR"] not in {"1", "2", "3", "4", "5", "6"}
                or not r["LATITUDE"] or not r["LONGITUD"]):
            continue
        point = [round(float(r["LATITUDE"]), 5), round(float(r["LONGITUD"]), 5)]
        if not (18 < point[0] < 72 and -180 < point[1] < -65):
            continue
        uid = int(r["UNITID"])
        name = r["INSTNM"].strip()
        aliases = re.split(r"[,;|]", ALIASES.get(uid, "") + "|" + r["IALIAS"])
        aliases = dict.fromkeys(a.strip() for a in aliases if a.strip() and a.strip() != name)
        host = urlsplit("//" + re.sub(r"^https?://", "", r["WEBADDR"].strip())).hostname or ""
        yield {
            "id": uid, "name": name, "city": r["CITY"].strip(), "state": r["STABBR"],
            "zip": r["ZIP"][:5], "center": point, "size": max(int(r["INSTSIZE"]), 0),
            "aliases": "|".join(aliases),
            "host": host if re.fullmatch(r"[a-z0-9.-]+\.[a-z]{2,}", host) else "",
        }


def normalized(s):
    forms = {"univ": "university", "colg": "college", "schl": "school", "cmps": "campus"}
    return " ".join(forms.get(t, t) for t in re.findall("[a-z0-9]+", s.lower()) if t != "the")


def outlines(schools, features):
    index = defaultdict(list)
    for school in schools:
        names = [school["name"].removesuffix("-Main Campus"), *LANDMARK_NAMES.get(school["id"], [])]
        for name in names:
            index[normalized(name)].append(school)

    areas = defaultdict(list)
    for feature in features:
        p, geometry = feature["properties"], feature["geometry"]
        if p["MTFCC"] != "K2540" or not p["NAME"] or geometry["type"] != "Polygon":
            continue
        lat, lng = float(p["CENTLAT"]), float(p["CENTLON"])
        candidates = []
        for school in index[normalized(p["NAME"])]:
            y, x = school["center"]
            distance = 111.2 * math.hypot(lat - y, (lng - x) * math.cos(math.radians(y)))
            if distance < (5 if school["id"] in LANDMARK_NAMES else 3):
                candidates.append((distance, school["id"]))
        if candidates:
            uid = min(candidates)[1]
            areas[uid].append(geometry["coordinates"])
    return areas


def build():
    schools = sorted(directory(read_ipeds("HD"), read_ipeds("IC")), key=lambda r: r["id"])
    features = json.loads(download(TIGER))["features"]
    areas = outlines(schools, features)
    if (len({s["state"] for s in schools}) != 51 or len(schools) < 3500
            or len(areas) < 1000 or not areas[215293] or not areas[211440]):
        raise ValueError("Unexpected directory or boundary coverage. Check the sources before replacing the index.")

    def compact(v):
        return json.dumps(v, ensure_ascii=False, separators=(",", ":"))

    # Stable ordering, one school per line for reviewable updates.
    (WEB / "schools.json").write_text("[\n" + ",\n".join(map(compact, schools)) + "\n]\n", encoding="utf-8")
    rows = [f'"{key}":{compact(polygons)}' for key, polygons in sorted(areas.items())]
    (WEB / "areas.json").write_text("{\n" + ",\n".join(rows) + "\n}\n", encoding="utf-8")
    print(f"{len(schools)} colleges, {len(areas)} with mapped areas, {sum(map(len, areas.values()))} polygons")


if __name__ == "__main__":
    build()

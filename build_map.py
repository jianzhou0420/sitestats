"""Turn Natural Earth's country boundaries into the map file the page draws.

    python -I build_map.py path/to/ne_10m_admin_0_countries_chn.geojson

Input:  a Natural Earth "admin 0 countries" GeoJSON file at the 10m scale (public
        domain; github.com/nvkelso/natural-earth-vector, folder geojson/). Natural
        Earth publishes one edition per point of view; static/world.json in this
        repository is built from `ne_10m_admin_0_countries_chn.geojson`, the
        edition that draws boundaries as China does. The source file (13 MB) is
        not kept in the repository.
Output: static/world.json
          width, height   size of the drawing
          countries       [{code, name, d}]  a shape per place, as SVG path data
          points          {code: [x, y]}  places too small for a shape, drawn as a dot when they have visitors
          merged          {code: code}  places whose visitors are counted into another place's shape
          names           {code: name}  how a shape that others are merged into is called

Shapes are projected with the Equal Earth projection and simplified to what a
1000 px wide drawing can show.
"""

import json
import math
import sys
from pathlib import Path

TARGET = Path(__file__).resolve().parent / "static" / "world.json"

WIDTH = 1000
SKIP = {"AQ"}  # Antarctica: no visitors, and it takes a fifth of the height
TOLERANCE = 0.3  # px a simplified outline may stray from the real one
MIN_AREA = 0.6  # px²; an island or a hole smaller than this is left out ...
SPECK = 0.7  # ... except for the places in KEEP_SMALL, whose small islands out at sea stay as dots of this radius (px)
OFFSHORE = 4.0  # px; a small island closer than this to its place's own outline is an islet of the coast, not kept
POINT_BELOW = 1.2  # px²; a place whose largest piece is smaller gets a point instead of a shape

# Google Analytics reports these codes on their own; in this edition of the data
# they are part of the place they map to, so their visitors are counted there.
MERGED = {"TW": "CN", "HK": "CN", "MO": "CN"}
NAMES = {"CN": "China"}
# Features the source lists without a code that belong to a place under the same point of view.
PART_OF = {"Scarborough Reef": "CN"}
KEEP_SMALL = {"CN"}

A1, A2, A3, A4 = 1.340264, -0.081106, 0.000893, 0.003796
ROOT3 = math.sqrt(3)


def equal_earth(lon: float, lat: float) -> tuple[float, float]:
    theta = math.asin(ROOT3 / 2 * math.sin(math.radians(lat)))
    t2 = theta * theta
    t6 = t2 * t2 * t2
    x = 2 * ROOT3 * math.radians(lon) * math.cos(theta) / (3 * (9 * A4 * t6 * t2 + 7 * A3 * t6 + 3 * A2 * t2 + A1))
    y = theta * (A1 + A2 * t2 + t6 * (A3 + A4 * t2))
    return x, y


X_MAX = equal_earth(180, 0)[0]
Y_TOP = equal_earth(0, 84)[1]
Y_BOTTOM = equal_earth(0, -58)[1]
SCALE = WIDTH / (2 * X_MAX)
HEIGHT = round((Y_TOP - Y_BOTTOM) * SCALE)


def to_page(lon: float, lat: float) -> tuple[float, float]:
    x, y = equal_earth(lon, lat)
    return (x + X_MAX) * SCALE, (Y_TOP - y) * SCALE


def area(ring: list) -> float:
    """Area of a closed ring of page points, px²."""
    return abs(sum(x1 * y2 - x2 * y1 for (x1, y1), (x2, y2) in zip(ring, ring[1:]))) / 2


def simplify(ring: list) -> list:
    """Douglas-Peucker: the ring with every point dropped that lies within TOLERANCE of the line between its neighbours kept."""
    keep = [False] * len(ring)
    keep[0] = keep[-1] = True
    stack = [(0, len(ring) - 1)]
    while stack:
        first, last = stack.pop()
        (x1, y1), (x2, y2) = ring[first], ring[last]
        dx, dy = x2 - x1, y2 - y1
        length = math.hypot(dx, dy)
        far, at = 0.0, None
        for i in range(first + 1, last):
            x, y = ring[i]
            off = abs(dy * (x - x1) - dx * (y - y1)) / length if length else math.hypot(x - x1, y - y1)
            if off > far:
                far, at = off, i
        if at is not None and far > TOLERANCE:
            keep[at] = True
            stack += [(first, at), (at, last)]
    return [point for point, kept in zip(ring, keep) if kept]


def path(ring: list) -> str:
    steps, last = [], None
    for x, y in ring[:-1]:
        point = (round(x, 1), round(y, 1))
        if point != last:
            steps.append(f"{point[0]:g} {point[1]:g}")
            last = point
    return "M" + "L".join(steps) + "Z" if len(steps) >= 3 else ""


def offshore(x: float, y: float, outline: list) -> float:
    """Distance from a point to an outline, px."""
    nearest = math.inf
    for (x1, y1), (x2, y2) in zip(outline, outline[1:]):
        dx, dy = x2 - x1, y2 - y1
        along = max(0.0, min(1.0, ((x - x1) * dx + (y - y1) * dy) / (dx * dx + dy * dy))) if dx or dy else 0.0
        nearest = min(nearest, math.hypot(x - x1 - along * dx, y - y1 - along * dy))
    return nearest


def speck(x: float, y: float) -> str:
    """A dot of radius SPECK, as path data."""
    return f"M{x - SPECK:.1f} {y:.1f}a{SPECK} {SPECK} 0 1 0 {2 * SPECK} 0a{SPECK} {SPECK} 0 1 0 {-2 * SPECK} 0Z"


def main() -> None:
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    features = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))["features"]
    shapes: dict[str, dict] = {}  # code -> {"name", "d": [path pieces], "largest": px², "label": (x, y), "specks": [(x, y)]}
    for feature in features:
        props = feature["properties"]
        code = props.get("ISO_A2_EH") or "-99"
        if code == "-99":
            code = props.get("ISO_A2") or "-99"
        code = PART_OF.get(props["ADMIN"], code)
        own = code not in MERGED  # a merged place is drawn as part of the place it is counted into
        code = MERGED.get(code, code)
        if code == "-99" or code in SKIP:
            continue
        shape = shapes.setdefault(code, {"name": NAMES.get(code, props["NAME"]), "d": [], "outlines": [], "largest": 0.0,
                                         "label": None, "specks": []})
        if own and props["ADMIN"] not in PART_OF and (shape["label"] is None or props["TYPE"] in ("Sovereign country", "Country")):
            shape["label"] = to_page(props["LABEL_X"], props["LABEL_Y"])
            shape["name"] = NAMES.get(code, props["NAME"])
        geometry = feature["geometry"]
        for rings in ([geometry["coordinates"]] if geometry["type"] == "Polygon" else geometry["coordinates"]):
            outer = [to_page(lon, lat) for lon, lat in rings[0]]
            size = area(outer)
            shape["largest"] = max(shape["largest"], size)
            if size < MIN_AREA:
                if code in KEEP_SMALL:
                    x, y = sum(p[0] for p in outer) / len(outer), sum(p[1] for p in outer) / len(outer)
                    if all(math.hypot(x - sx, y - sy) > 2 * SPECK for sx, sy in shape["specks"]):
                        shape["specks"].append((x, y))
                continue
            outline = simplify(outer)
            shape["outlines"].append(outline)
            shape["d"].append(path(outline))
            for hole in rings[1:]:
                points = [to_page(lon, lat) for lon, lat in hole]
                if area(points) >= MIN_AREA:
                    shape["d"].append(path(simplify(points)))

    countries, points = [], {}
    for code, shape in sorted(shapes.items()):
        if shape["largest"] < POINT_BELOW:
            if shape["label"]:
                points[code] = [round(shape["label"][0], 1), round(shape["label"][1], 1)]
            continue
        specks = [speck(x, y) for x, y in shape["specks"] if min(offshore(x, y, outline) for outline in shape["outlines"]) > OFFSHORE]
        countries.append({"code": code, "name": shape["name"], "d": "".join(shape["d"] + specks)})
    TARGET.write_text(json.dumps({"width": WIDTH, "height": HEIGHT, "countries": countries, "points": points,
                                  "merged": MERGED, "names": NAMES}, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"{TARGET.name}: {len(countries)} shapes, {len(points)} points, {WIDTH}x{HEIGHT}, {TARGET.stat().st_size // 1024} KB")
    for code in sorted(KEEP_SMALL & shapes.keys()):
        kept = sum(1 for c in countries if c["code"] == code for _ in range(c["d"].count(f"a{SPECK} ")) ) // 2
        print(f"  {code}: {len(shapes[code]['d'])} outlines, {kept} small islands out at sea kept as dots")


if __name__ == "__main__":
    main()

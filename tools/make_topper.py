#!/usr/bin/env python3
"""
Make a print-ready heart name topper for an order.

    python3 tools/make_topper.py "Nana"
    python3 tools/make_topper.py "Elizabeth" --out orders/2026-12-elizabeth

What it does, in order:
  1. Sizes the name: as wide as the validated designs (106 mm), but shrunk if it
     would hit the heart outline (short, tall names such as "Jo").
  2. Measures the thinnest letter stroke and compares it with the validated
     Nana / Marge designs.
  3. Finds loose pieces (the dot of an i or j) and joins each one to the
     letter below it with a short bridge, so nothing falls off.
  4. Checks the finished part is ONE solid piece, then exports it mirrored for
     public-face-down printing (do NOT mirror again in Flashforge).
  5. Writes a readable preview PNG and a report with weight and filament cost.

Needs: openscad, python packages trimesh, shapely, numpy, matplotlib, networkx,
and the Lobster font installed (fonts/Lobster-Regular.ttf).
"""
import argparse
import math
import os
import re
import subprocess
import sys
import tempfile

import numpy as np
import trimesh
from shapely.geometry import Polygon, MultiPolygon, LineString
from shapely.ops import unary_union
from shapely import affinity

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCAD = os.path.join(ROOT, "templates", "heart-single-name", "heart_name_topper_template.scad")

# ---- validation rules ------------------------------------------------------
# Validated reference designs (shipped in reference/heart-single-name).
# Marge / Nana are NOT yet test-printed: see README status table.
VALIDATED_NAMES = ["Nana", "Marge"]
GAP_MIN_MM = 1.5          # minimum clearance between name and heart outline
HARD_MIN_STROKE_MM = 1.2  # weakest link (narrowest neck that could snap a piece off)
BRIDGE_W_MM = 2.5
BASELINE_DROP_MAX = 15.0  # mm a short name (and its bar) may sit lower to stay big  # below this: refuse (3 lines of a 0.4 mm nozzle)
FILAMENT_GBP_PER_KG = 14.0
PLA_DENSITY = 1.24        # g/cm3
FILL_FACTOR = 0.92        # 3.2 mm part, 4 walls, 5 top/bottom: almost solid


def read_params():
    src = open(SCAD).read()

    def num(name):
        return float(re.search(r"^%s\s*=\s*([-\d.]+)" % name, src, re.M).group(1))

    return {k: num(k) for k in ["K", "RIM", "THICK", "NAME_W", "BASELINE"]}


class Raw(str):
    """An OpenSCAD expression passed through unquoted (e.g. a list)."""


def run_scad(out, name, **defs):
    args = ["openscad", "-q", "-o", out, "-D", 'NAME="%s"' % name.replace('"', '\\"')]
    for k, v in defs.items():
        if isinstance(v, Raw):
            v = str(v)
        elif isinstance(v, str):
            v = '"%s"' % v
        elif isinstance(v, bool):
            v = "true" if v else "false"
        args += ["-D", "%s=%s" % (k, v)]
    args.append(SCAD)
    r = subprocess.run(args, capture_output=True, text=True)
    if r.returncode != 0 or not os.path.exists(out):
        sys.exit("OpenSCAD failed:\n" + r.stderr)
    for line in r.stderr.splitlines():
        if "font" in line.lower() and "warn" in line.lower():
            sys.exit("Font problem (is Lobster installed?):\n" + line)


def stl_outline(path, thick):
    """Mid-height cross-section of an extruded part, in true X/Y coordinates."""
    m = trimesh.load(path)
    sec = m.section(plane_origin=[0, 0, thick / 2], plane_normal=[0, 0, 1])
    planar, _ = sec.to_2D(to_2D=np.eye(4))
    geom = unary_union([Polygon(p.exterior.coords, [h.coords for h in p.interiors])
                        for p in planar.polygons_full])
    return m, geom


def heart_poly(k):
    t = np.radians(np.arange(0, 360, 0.5))
    x = 16 * np.sin(t) ** 3
    y = 13 * np.cos(t) - 5 * np.cos(2 * t) - 2 * np.cos(3 * t) - np.cos(4 * t)
    return Polygon(np.c_[k * x, k * y])


def parts(geom):
    return list(geom.geoms) if isinstance(geom, MultiPolygon) else [geom]


def thinnest_stroke(geom):
    """Weakest link of the finished outline: the narrowest neck that, if it
    snapped, would free a piece. Found by eroding until the outline splits.
    Thin strokes inside closed loops (bowl of an 'a') are not counted, because
    the loop holds them from both sides."""
    base = len(parts(geom))
    lo, hi = 0.0, 3.0
    for _ in range(18):
        r = (lo + hi) / 2
        g = geom.buffer(-r, join_style=2)
        if g.is_empty or len(parts(g)) != base:
            hi = r
        else:
            lo = r
    return 2 * lo


def fit_name(name, P, tmp):
    """Return (name_width_mm, clearance_mm, baseline_mm).

    Names are as wide as the reference designs (106 mm) on the standard
    baseline. A short, tall name that would hit the dip at the top of the heart
    may be moved lower (with its bar), within BASELINE_DROP_MAX, so it can stay
    big; the lowest drop that gives the biggest name wins."""
    raw = os.path.join(tmp, "name_raw.stl")
    run_scad(raw, name, PART="name", NAME_W=0)
    _, g0 = stl_outline(raw, P["THICK"])
    minx, _, maxx, _ = g0.bounds
    w0 = maxx - minx
    inner = heart_poly(P["K"]).buffer(-P["RIM"])

    def placed(width, base):
        s = width / w0
        g = affinity.scale(g0, s, s, origin=(0, P["BASELINE"]))
        return affinity.translate(g, 0, base - P["BASELINE"])

    def clearance(g):
        if not inner.contains(g):
            return -g.difference(inner).area
        return inner.exterior.distance(g)

    best = None
    drop = 0.0
    while drop <= BASELINE_DROP_MAX + 1e-9:
        base = P["BASELINE"] - drop
        width = P["NAME_W"]
        while width > 30 and clearance(placed(width, base)) < GAP_MIN_MM:
            width -= 0.5
        if best is None or width > best[0] + 2.0:   # only drop for a real gain
            best = (width, clearance(placed(width, base)), base)
        drop += 1.5
    return best


def find_bridges(topper):
    """Join every loose piece to the main body with a vertical bridge."""
    ps = sorted(parts(topper), key=lambda p: -p.area)
    main, loose = ps[0], ps[1:]
    bridges = []
    width = BRIDGE_W_MM
    for p in loose:
        cx = p.centroid.x
        miny = p.bounds[1]
        ray = LineString([(cx, miny + 0.5), (cx, miny - 40)])
        hit = ray.intersection(main)
        if hit.is_empty:  # nothing below: try straight up instead
            maxy = p.bounds[3]
            ray = LineString([(cx, maxy - 0.5), (cx, maxy + 40)])
            hit = ray.intersection(main)
            if hit.is_empty:
                sys.exit("Loose piece at x=%.1f y=%.1f could not be joined." % (cx, miny))
            y_hit = min(c[1] for c in _coords(hit))
            bridges.append([round(cx, 2), round(maxy - 0.8, 2), round(y_hit + 0.8, 2), width])
        else:
            y_hit = max(c[1] for c in _coords(hit))
            bridges.append([round(cx, 2), round(y_hit - 0.8, 2), round(miny + 0.8, 2), width])
    return bridges


def _coords(g):
    if hasattr(g, "geoms"):
        return [c for gg in g.geoms for c in gg.coords]
    return list(g.coords)


def build_flat(name, P, tmp):
    """Fit, bridge and measure one name. Returns
    (name_width, clearance, bridges, weakest_link_mm, outline, bridges_expr, baseline)."""
    width, gap, base = fit_name(name, P, tmp)
    flat = os.path.join(tmp, "flat.stl")
    run_scad(flat, name, NAME_W=width, BASELINE=base, MIRROR=False)
    _, topper = stl_outline(flat, P["THICK"])
    bridges = find_bridges(topper) if len(parts(topper)) > 1 else []
    bstr = Raw("[" + ",".join("[%s]" % ",".join(str(v) for v in b) for b in bridges) + "]")
    if bridges:
        run_scad(flat, name, NAME_W=width, BASELINE=base, MIRROR=False, BRIDGES=bstr)
        _, topper = stl_outline(flat, P["THICK"])
    return width, gap, bridges, thinnest_stroke(topper), topper, bstr, base


def preview(geom, bridges, path, title):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(5, 6.5))
    for p in parts(geom):
        x, y = p.exterior.xy
        ax.fill(x, y, color="#222")
        for h in p.interiors:
            hx, hy = h.xy
            ax.fill(hx, hy, color="white")
    for b in bridges:
        ax.add_patch(plt.Rectangle((b[0] - b[3] / 2, b[1]), b[3], b[2] - b[1], color="#d33"))
    ax.set_aspect("equal")
    ax.axis("off")
    ax.set_title(title, fontsize=9)
    fig.tight_layout()
    fig.savefig(path, dpi=110)
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("name")
    ap.add_argument("--out", help="output folder (default orders/<name>)")
    a = ap.parse_args()

    name = a.name.strip()
    slug = re.sub(r"[^A-Za-z0-9]+", "_", name).strip("_")
    out = a.out or os.path.join(ROOT, "orders", slug)
    os.makedirs(out, exist_ok=True)
    P = read_params()

    with tempfile.TemporaryDirectory() as tmp:
        # weakest-link baseline from the reference designs
        ref_strokes = {}
        for ref in VALIDATED_NAMES:
            ref_strokes[ref] = build_flat(ref, P, tmp)[3]
        ref_min = min(ref_strokes.values())

        width, gap, bridges, stroke, topper, bstr, base = build_flat(name, P, tmp)
        if stroke < HARD_MIN_STROKE_MM:
            sys.exit("REFUSED: weakest link %.2f mm is below %.1f mm. Name too long for this design."
                     % (stroke, HARD_MIN_STROKE_MM))

        final = os.path.join(out, "%s_Heart_Topper_FACE_DOWN.stl" % slug)
        run_scad(final, name, NAME_W=width, BASELINE=base, MIRROR=True, BRIDGES=bstr)
        mesh = trimesh.load(final)

    n_bodies = len(mesh.split(only_watertight=False))
    ok_single = n_bodies == 1 and mesh.is_watertight
    grams = mesh.volume / 1000 * PLA_DENSITY * FILL_FACTOR
    cost = grams / 1000 * FILAMENT_GBP_PER_KG

    if not ok_single:
        status = "FAIL - not one solid piece (%d pieces). Do not print." % n_bodies
    elif stroke >= ref_min * 0.97:
        status = "OK - weakest link no thinner than the reference designs"
    else:
        status = ("CAUTION - weakest link %.2f mm is thinner than the reference designs (%.2f mm). "
                  "Test print before selling this size." % (stroke, ref_min))

    preview(topper, bridges, os.path.join(out, "%s_preview.png" % slug),
            "%s  (preview reads correctly; STL is mirrored for face-down printing)\n"
            "red = added dot bridge" % name if bridges else
            "%s  (preview reads correctly; STL is mirrored for face-down printing)" % name)

    ext = mesh.extents
    report = [
        "Order: %s" % name,
        "Status: %s" % status,
        "",
        "STL: %s_Heart_Topper_FACE_DOWN.stl  (public face DOWN, already mirrored: do NOT flip in Flashforge)" % slug,
        "Size: %.1f x %.1f x %.1f mm" % tuple(ext),
        "Name width: %.1f mm  (standard 106 mm%s)" % (width, "" if width >= P["NAME_W"] else ", reduced to fit heart"),
        "Name baseline: %.1f mm  (standard %.1f mm%s)" % (
            base, P["BASELINE"], "" if base == P["BASELINE"] else ", lowered so a short name stays big"),
        "Clearance name to heart outline: %.1f mm" % gap,
        "Weakest link: %.2f mm  (reference designs: %s)" % (
            stroke, ", ".join("%s %.2f mm" % kv for kv in ref_strokes.items())),
        "Dot bridges added: %d" % len(bridges),
        "Solid pieces: %d  Watertight: %s" % (n_bodies, mesh.is_watertight),
        "Estimated filament: %.0f g  ~ GBP %.2f at GBP %.0f/kg" % (grams, cost, FILAMENT_GBP_PER_KG),
    ]
    open(os.path.join(out, "report.txt"), "w").write("\n".join(report) + "\n")
    print("\n".join(report))
    print("\nWritten to", os.path.relpath(out, ROOT))
    sys.exit(0 if ok_single else 1)


if __name__ == "__main__":
    main()

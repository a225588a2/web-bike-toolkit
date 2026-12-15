# -*- coding: utf-8 -*-
"""
GPX ingestion and preprocessing pipeline for web-bike-toolkit routes.
Pure Python standard library (deterministic, byte-identical output).
Reads apps/routes/data/routes_data.json and apps/routes/gpx/<id>.gpx,
then generates:
  - apps/routes/generated/<id>.stats.json
  - apps/routes/generated/<id>.geo.js
  - apps/routes/generated/<id>.light.gpx
"""
import json
import math
import os
import statistics
import sys
import xml.etree.ElementTree as ET

sys.dont_write_bytecode = True

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
ROUTES_DIR = os.path.join(REPO_ROOT, "apps", "routes")
DATA_FILE = os.path.join(ROUTES_DIR, "data", "routes_data.json")
GPX_DIR = os.path.join(ROUTES_DIR, "gpx")
GEN_DIR = os.path.join(ROUTES_DIR, "generated")

EARTH_RADIUS_M = 6371000.0

GRADE_BINS = [
    ("flat", 0.0, 1.0, "平路 <1%", "#64748b"),
    ("easy", 1.0, 3.0, "緩坡 1–3%", "#34d399"),
    ("mod", 3.0, 6.0, "中緩坡 3–6%", "#facc15"),
    ("steep", 6.0, 9.0, "陡坡 6–9%", "#fb923c"),
    ("hard", 9.0, 12.0, "硬坡 9–12%", "#f87171"),
    ("extreme", 12.0, 999.0, "極陡 12%+", "#c084fc"),
]


def haversine_m(lat1, lon1, lat2, lon2):
    p1 = math.radians(lat1)
    p2 = math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2.0) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2.0) ** 2
    return 2.0 * EARTH_RADIUS_M * math.asin(min(1.0, math.sqrt(a)))


def parse_gpx(gpx_path):
    tree = ET.parse(gpx_path)
    root = tree.getroot()
    pts = []
    for elem in root.iter():
        tag = elem.tag.split("}")[-1]
        if tag in ("trkpt", "rtept"):
            lat = float(elem.attrib["lat"])
            lon = float(elem.attrib["lon"])
            ele = 0.0
            for child in elem:
                if child.tag.split("}")[-1] == "ele" and child.text:
                    ele = float(child.text.strip())
                    break
            pts.append((lat, lon, ele))
    if len(pts) < 2:
        raise ValueError(f"GPX has fewer than 2 points: {gpx_path}")
    return pts


def clean_points(raw_pts):
    # Drop duplicates (< 1m from previous kept point)
    dedup = [raw_pts[0]]
    for pt in raw_pts[1:]:
        if haversine_m(dedup[-1][0], dedup[-1][1], pt[0], pt[1]) >= 1.0:
            dedup.append(pt)
    if len(dedup) < 2:
        return dedup

    # Drop isolated GPS spikes (point far from both neighbors while neighbors are close)
    cleaned = [dedup[0]]
    for i in range(1, len(dedup) - 1):
        prev_pt = cleaned[-1]
        cur_pt = dedup[i]
        next_pt = dedup[i + 1]
        d_prev = haversine_m(prev_pt[0], prev_pt[1], cur_pt[0], cur_pt[1])
        d_next = haversine_m(cur_pt[0], cur_pt[1], next_pt[0], next_pt[1])
        d_span = haversine_m(prev_pt[0], prev_pt[1], next_pt[0], next_pt[1])
        if d_prev > 200.0 and d_next > 200.0 and d_span < 50.0:
            continue
        cleaned.append(cur_pt)
    cleaned.append(dedup[-1])
    return cleaned


def resample_uniform(pts, step_m=10.0):
    cum = [0.0]
    for i in range(1, len(pts)):
        d = haversine_m(pts[i - 1][0], pts[i - 1][1], pts[i][0], pts[i][1])
        cum.append(cum[-1] + d)
    total_m = cum[-1]
    if total_m <= 0:
        return [(pts[0][0], pts[0][1], pts[0][2], 0.0)]

    n_steps = max(2, int(round(total_m / step_m)))
    actual_step = total_m / n_steps
    out = []
    idx = 0
    for k in range(n_steps + 1):
        target_d = min(total_m, k * actual_step)
        while idx < len(cum) - 2 and cum[idx + 1] < target_d:
            idx += 1
        d0, d1 = cum[idx], cum[idx + 1]
        t = (target_d - d0) / (d1 - d0) if d1 > d0 else 0.0
        t = max(0.0, min(1.0, t))
        lat = pts[idx][0] + t * (pts[idx + 1][0] - pts[idx][0])
        lon = pts[idx][1] + t * (pts[idx + 1][1] - pts[idx][1])
        ele = pts[idx][2] + t * (pts[idx + 1][2] - pts[idx][2])
        out.append((lat, lon, ele, target_d))
    return out


def smooth_elevation(eles, median_win=5, gauss_sigma=4.5):
    n = len(eles)
    half_m = median_win // 2
    med = []
    for i in range(n):
        lo = max(0, i - half_m)
        hi = min(n, i + half_m + 1)
        med.append(statistics.median(eles[lo:hi]))

    radius = int(math.ceil(gauss_sigma * 3))
    weights = [math.exp(-0.5 * (dx / gauss_sigma) ** 2) for dx in range(-radius, radius + 1)]
    smoothed = []
    for i in range(n):
        w_sum = 0.0
        v_sum = 0.0
        for k, dx in enumerate(range(-radius, radius + 1)):
            j = i + dx
            if 0 <= j < n:
                w = weights[k]
                w_sum += w
                v_sum += w * med[j]
        smoothed.append(v_sum / w_sum)
    return smoothed


def hysteresis_ascent_descent(eles, threshold_m=5.0):
    if not eles:
        return 0.0, 0.0
    ref = eles[0]
    ascent = 0.0
    descent = 0.0
    for e in eles[1:]:
        diff = e - ref
        if diff >= threshold_m:
            ascent += diff
            ref = e
        elif diff <= -threshold_m:
            descent += -diff
            ref = e
    return ascent, descent


def compute_window_grades(dists_m, eles, window_m=150.0):
    half_w = window_m / 2.0
    n = len(dists_m)
    grades = []
    lo = 0
    hi = 0
    for i in range(n):
        d = dists_m[i]
        while lo < i and dists_m[lo] < d - half_w:
            lo += 1
        while hi < n - 1 and dists_m[hi + 1] <= d + half_w:
            hi += 1
        span = dists_m[hi] - dists_m[lo]
        if span < 20.0:
            grades.append(0.0)
        else:
            grades.append(((eles[hi] - eles[lo]) / span) * 100.0)
    return grades


def grade_to_bin(grade_pct):
    abs_g = abs(grade_pct)
    for key, lo, hi, _, _ in GRADE_BINS:
        if lo <= abs_g < hi:
            return key
    return "extreme"


def point_line_dist_m(px, py, ax, ay, bx, by):
    dx = bx - ax
    dy = by - ay
    if dx == 0.0 and dy == 0.0:
        return math.hypot(px - ax, py - ay)
    t = ((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy)
    t = max(0.0, min(1.0, t))
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy))


def rdp_indices(xy_pts, tol_m):
    n = len(xy_pts)
    if n <= 2:
        return list(range(n))
    keep = [False] * n
    keep[0] = True
    keep[-1] = True
    stack = [(0, n - 1)]
    while stack:
        s, e = stack.pop()
        if e - s <= 1:
            continue
        ax, ay = xy_pts[s]
        bx, by = xy_pts[e]
        max_d = -1.0
        max_i = -1
        for i in range(s + 1, e):
            d = point_line_dist_m(xy_pts[i][0], xy_pts[i][1], ax, ay, bx, by)
            if d > max_d:
                max_d = d
                max_i = i
        if max_d > tol_m and max_i != -1:
            keep[max_i] = True
            stack.append((s, max_i))
            stack.append((max_i, e))
    return [i for i, k in enumerate(keep) if k]


def latlon_to_mercator_px(lat, lon, zoom):
    scale = 256.0 * (2 ** zoom)
    x = ((lon + 180.0) / 360.0) * scale
    lat_rad = math.radians(max(-85.0511, min(85.0511, lat)))
    y = (1.0 - math.log(math.tan(lat_rad) + (1.0 / math.cos(lat_rad))) / math.pi) / 2.0 * scale
    return x, y


def build_thumb_svg(lats, lons, xy_pts, width=280.0, height=150.0, pad=18.0):
    draw_w = width - 2 * pad
    draw_h = height - 2 * pad

    # Choose highest integer zoom where a 256px tile displays at >= 140px (s >= 0.55), keeping tile count <= ~6
    chosen_z = 8
    for z in range(15, 7, -1):
        mpts_z = [latlon_to_mercator_px(la, lo, z) for la, lo in zip(lats, lons)]
        xs_z = [p[0] for p in mpts_z]
        ys_z = [p[1] for p in mpts_z]
        sx_span = max(1.0, max(xs_z) - min(xs_z))
        sy_span = max(1.0, max(ys_z) - min(ys_z))
        s = min(draw_w / sx_span, draw_h / sy_span)
        if s >= 0.55:
            chosen_z = z
            break

    mpts = [latlon_to_mercator_px(la, lo, chosen_z) for la, lo in zip(lats, lons)]
    mxs = [p[0] for p in mpts]
    mys = [p[1] for p in mpts]
    min_x, max_x = min(mxs), max(mxs)
    min_y, max_y = min(mys), max(mys)
    cx = (min_x + max_x) / 2.0
    cy = (min_y + max_y) / 2.0
    span_x = max(1.0, max_x - min_x)
    span_y = max(1.0, max_y - min_y)
    scale = min(1.25, min(draw_w / span_x, draw_h / span_y))

    # World mercator bounds visible inside [0..width, 0..height]
    vx0 = cx - (width / 2.0) / scale
    vx1 = cx + (width / 2.0) / scale
    vy0 = cy - (height / 2.0) / scale
    vy1 = cy + (height / 2.0) / scale

    max_tile = (2 ** chosen_z) - 1
    tx_min = max(0, int(math.floor(vx0 / 256.0)))
    tx_max = min(max_tile, int(math.floor(vx1 / 256.0)))
    ty_min = max(0, int(math.floor(vy0 / 256.0)))
    ty_max = min(max_tile, int(math.floor(vy1 / 256.0)))

    tile_w_pct = round((256.0 * scale / width) * 100.0, 3)
    tile_h_pct = round((256.0 * scale / height) * 100.0, 3)
    tiles = []
    for tx in range(tx_min, tx_max + 1):
        for ty in range(ty_min, ty_max + 1):
            tiles.append({
                "x": tx,
                "y": ty,
                "leftPct": round(((tx * 256.0 - vx0) * scale / width) * 100.0, 3),
                "topPct": round(((ty * 256.0 - vy0) * scale / height) * 100.0, 3),
                "wPct": tile_w_pct,
                "hPct": tile_h_pct,
            })

    # Simplify route in meters, then project exact same Web Mercator coordinates to SVG
    xs_m = [p[0] for p in xy_pts]
    ys_m = [p[1] for p in xy_pts]
    tol = max(max(max(xs_m) - min(xs_m), max(ys_m) - min(ys_m)) / 600.0, 15.0)
    idxs = rdp_indices(xy_pts, tol)
    if len(idxs) > 280:
        step = max(1, len(idxs) // 250)
        idxs = idxs[::step] + ([idxs[-1]] if idxs[-1] != idxs[::step][-1] else [])

    def to_svg(m_pt):
        sx = round((m_pt[0] - vx0) * scale, 1)
        sy = round((m_pt[1] - vy0) * scale, 1)
        return sx, sy

    coords = [to_svg(mpts[i]) for i in idxs]
    d_parts = [f"M{coords[0][0]},{coords[0][1]}"] + [f"L{x},{y}" for x, y in coords[1:]]
    return {
        "d": " ".join(d_parts),
        "start": list(coords[0]),
        "end": list(coords[-1]),
        "viewBox": f"0 0 {int(width)} {int(height)}",
        "width": int(width),
        "height": int(height),
        "zoom": chosen_z,
        "tiles": tiles,
    }


def build_profile_data(dists_m, eles_smooth, grades, target_points=120):
    n = len(dists_m)
    step = max(1, n // target_points)
    sample_idxs = list(range(0, n, step))
    if sample_idxs[-1] != n - 1:
        sample_idxs.append(n - 1)

    dist_km = [round(dists_m[i] / 1000.0, 3) for i in sample_idxs]
    ele_m = [round(eles_smooth[i], 1) for i in sample_idxs]
    grade_pct = [round(abs(grades[i]), 1) for i in sample_idxs]

    # Merge contiguous direction-agnostic grade bins (< 200m merged into neighbor)
    raw_segs = []
    for k in range(len(sample_idxs) - 1):
        g_mid = abs((grades[sample_idxs[k]] + grades[sample_idxs[k + 1]]) / 2.0)
        b = grade_to_bin(g_mid)
        d0, d1 = dist_km[k], dist_km[k + 1]
        if raw_segs and raw_segs[-1]["bin"] == b:
            raw_segs[-1]["toIdx"] = k + 1
            raw_segs[-1]["toKm"] = d1
        else:
            raw_segs.append({"fromIdx": k, "toIdx": k + 1, "fromKm": d0, "toKm": d1, "bin": b, "sumG": g_mid * (d1 - d0), "lenKm": d1 - d0})

    # Absorb segments shorter than 0.2 km, then coalesce adjacent matching bins
    merged = []
    for seg in raw_segs:
        seg_len = seg["toKm"] - seg["fromKm"]
        if merged and seg_len < 0.2:
            merged[-1]["toIdx"] = seg["toIdx"]
            merged[-1]["toKm"] = seg["toKm"]
        else:
            merged.append(seg)
    if len(merged) >= 2 and (merged[0]["toKm"] - merged[0]["fromKm"]) < 0.2:
        merged[1]["fromIdx"] = merged[0]["fromIdx"]
        merged[1]["fromKm"] = merged[0]["fromKm"]
        merged.pop(0)

    coalesced = []
    for seg in merged:
        if coalesced and coalesced[-1]["bin"] == seg["bin"]:
            coalesced[-1]["toIdx"] = seg["toIdx"]
            coalesced[-1]["toKm"] = seg["toKm"]
        else:
            coalesced.append(seg)

    bins_out = [{"fromIdx": s["fromIdx"], "toIdx": s["toIdx"], "bin": s["bin"]} for s in coalesced]
    return {"distKm": dist_km, "eleM": ele_m, "gradePct": grade_pct, "bins": bins_out}


def write_light_gpx(out_path, route_meta, pts_clean):
    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<gpx version="1.1" creator="web-bike-toolkit" xmlns="http://www.topografix.com/GPX/1/1">',
        "  <metadata>",
        f"    <name>{route_meta['name']}</name>",
        f"    <desc>Source: {route_meta.get('source', 'Public Cycling Route')} | License: {route_meta.get('license', 'ODbL')}</desc>",
        "  </metadata>",
        "  <trk>",
        f"    <name>{route_meta['name']}</name>",
        "    <trkseg>",
    ]
    for lat, lon, ele in pts_clean:
        lines.append(f'      <trkpt lat="{lat:.6f}" lon="{lon:.6f}"><ele>{ele:.1f}</ele></trkpt>')
    lines.extend(["    </trkseg>", "  </trk>", "</gpx>", ""])
    with open(out_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))


def ingest_route(route_meta):
    rid = route_meta["id"]
    gpx_file = os.path.join(GPX_DIR, f"{rid}.gpx")
    if not os.path.exists(gpx_file):
        raise FileNotFoundError(f"Missing GPX file for {rid}: {gpx_file}")

    raw_pts = parse_gpx(gpx_file)
    cleaned = clean_points(raw_pts)
    resampled = resample_uniform(cleaned, step_m=10.0)

    lats = [p[0] for p in resampled]
    lons = [p[1] for p in resampled]
    eles_raw = [p[2] for p in resampled]
    dists_m = [p[3] for p in resampled]

    eles_smooth = smooth_elevation(eles_raw, median_win=5, gauss_sigma=4.5)
    ascent_m, descent_m = hysteresis_ascent_descent(eles_smooth, threshold_m=5.0)
    grades = compute_window_grades(dists_m, eles_smooth, window_m=150.0)

    lat0 = (min(lats) + max(lats)) / 2.0
    lon0 = (min(lons) + max(lons)) / 2.0
    cos_lat = math.cos(math.radians(lat0))
    xy_pts = [((lon - lon0) * cos_lat * 111320.0, (lat - lat0) * 110540.0) for lat, lon in zip(lats, lons)]

    total_km = dists_m[-1] / 1000.0
    manual_km = route_meta.get("distanceKm")
    if manual_km and manual_km > 0:
        diff_ratio = abs(total_km - manual_km) / manual_km
        if diff_ratio > 0.25:
            print(f"[WARN] {rid}: GPX distance ({total_km:.2f} km) differs >25% from routes_data.json ({manual_km} km)")

    net_ele_m = eles_smooth[-1] - eles_smooth[0]
    avg_grade = abs((net_ele_m / dists_m[-1]) * 100.0) if dists_m[-1] > 0 else 0.0
    max_grade = max((abs(g) for g in grades), default=0.0)

    thumb = build_thumb_svg(lats, lons, xy_pts)
    profile = build_profile_data(dists_m, eles_smooth, grades, target_points=120)

    # Simplify full geometry for interactive Leaflet map (4m tolerance)
    geo_idxs = rdp_indices(xy_pts, tol_m=4.0)
    geo_coords = [
        [round(lats[i], 6), round(lons[i], 6), round(dists_m[i] / 1000.0, 3), round(eles_smooth[i], 1)]
        for i in geo_idxs
    ]
    # Replace clean GPX elevation with smoothed elevation on cleaned points
    cleaned_cum = [0.0]
    for i in range(1, len(cleaned)):
        cleaned_cum.append(cleaned_cum[-1] + haversine_m(cleaned[i - 1][0], cleaned[i - 1][1], cleaned[i][0], cleaned[i][1]))
    cleaned_smooth = []
    for (lat, lon, _), d in zip(cleaned, cleaned_cum):
        idx_10m = min(len(eles_smooth) - 1, max(0, int(round(d / 10.0))))
        cleaned_smooth.append((lat, lon, eles_smooth[idx_10m]))

    bbox = [round(min(lons), 6), round(min(lats), 6), round(max(lons), 6), round(max(lats), 6)]
    stats_out = {
        "id": rid,
        "distanceKm": round(total_km, 2),
        "ascentM": int(round(ascent_m)),
        "descentM": int(round(descent_m)),
        "minEleM": int(round(min(eles_smooth))),
        "maxEleM": int(round(max(eles_smooth))),
        "avgGradePct": round(avg_grade, 1),
        "maxGradePct": round(max(0.0, max_grade), 1),
        "bbox": bbox,
        "start": [round(lats[0], 6), round(lons[0], 6)],
        "end": [round(lats[-1], 6), round(lons[-1], 6)],
        "thumb": thumb,
        "profile": profile,
        "geoUrl": f"generated/{rid}.geo.js",
        "gpxUrl": f"generated/{rid}.light.gpx",
    }

    os.makedirs(GEN_DIR, exist_ok=True)
    stats_path = os.path.join(GEN_DIR, f"{rid}.stats.json")
    with open(stats_path, "w", encoding="utf-8") as f:
        json.dump(stats_out, f, ensure_ascii=False, indent=2, sort_keys=True)

    geo_path = os.path.join(GEN_DIR, f"{rid}.geo.js")
    geo_payload = {"id": rid, "bbox": bbox, "start": stats_out["start"], "end": stats_out["end"], "points": geo_coords}
    with open(geo_path, "w", encoding="utf-8") as f:
        f.write("window.__WBT_GEO = window.__WBT_GEO || {};\n")
        f.write(f"window.__WBT_GEO[{json.dumps(rid)}] = ")
        json.dump(geo_payload, f, ensure_ascii=False, separators=(",", ":"), sort_keys=True)
        f.write(";\n")

    light_gpx_path = os.path.join(GEN_DIR, f"{rid}.light.gpx")
    write_light_gpx(light_gpx_path, route_meta, cleaned_smooth)

    print(
        f"INGESTED {rid}: {stats_out['distanceKm']} km | +{stats_out['ascentM']}m / -{stats_out['descentM']}m | "
        f"Ele {stats_out['minEleM']}~{stats_out['maxEleM']}m | MaxGrade {stats_out['maxGradePct']}% | "
        f"GeoPts {len(geo_coords)}"
    )
    return stats_out


def main():
    with open(DATA_FILE, "r", encoding="utf-8") as f:
        routes = json.load(f)
    for route in routes:
        ingest_route(route)


if __name__ == "__main__":
    main()

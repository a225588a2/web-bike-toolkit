# -*- coding: utf-8 -*-
"""
Unified static builder for web-bike-toolkit.
Assembles shared shell (theme.css + nav.html) with all tool modules into repo root
for direct GitHub Pages deployment from main branch:
  - index.html (Portal)
  - folding-guide/index.html (uses apps/folding-guide/src + data + folding-guide/images)
  - gear-calc/index.html (uses apps/gear-calc/index.html + assets/vendor/chart.umd.min.js)
  - fitting/index.html, fitting/principles.html, fitting/geometry.html
"""
import os
import sys

sys.dont_write_bytecode = True

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
os.chdir(REPO_ROOT)

sys.path.insert(0, os.path.join(REPO_ROOT, "apps", "folding-guide"))
from build_data_helper import build_app as load_folding_data  # noqa: E402


NAV_KEYS = [
    "__NAV_PORTAL__",
    "__NAV_FOLDING__",
    "__NAV_GEAR__",
    "__NAV_FIT_CALC__",
    "__NAV_FIT_PRINCIPLES__",
    "__NAV_FIT_GEOMETRY__",
    "__NAV_MAINT__",
    "__NAV_ROUTES__",
]


def read_text(rel_path):
    full_path = os.path.join(REPO_ROOT, rel_path)
    with open(full_path, "r", encoding="utf-8") as f:
        return f.read()


def write_text(rel_path, content):
    full_path = os.path.join(REPO_ROOT, rel_path)
    os.makedirs(os.path.dirname(full_path), exist_ok=True)
    with open(full_path, "w", encoding="utf-8") as f:
        f.write(content)
    size_kb = os.path.getsize(full_path) / 1024.0
    print(f"BUILT: {rel_path} ({size_kb:.2f} KB)")


def render_shell(html, root_rel, active_nav_key, theme_css, nav_tpl):
    nav_html = nav_tpl.replace("__ROOT__", root_rel)
    is_fit_group = active_nav_key in ("__NAV_FIT_CALC__", "__NAV_FIT_PRINCIPLES__", "__NAV_FIT_GEOMETRY__")
    nav_html = nav_html.replace("__NAV_FIT_GROUP__", "group-active" if is_fit_group else "")
    for k in NAV_KEYS:
        nav_html = nav_html.replace(k, "active" if k == active_nav_key else "")
    html = html.replace("/* __WBT_THEME_CSS__ */", theme_css)
    html = html.replace("<!-- __WBT_NAV__ -->", nav_html)
    return html


def build_portal(theme_css, nav_tpl):
    rec_sites = read_text("shared/recommended_sites.json").strip()
    html = read_text("apps/portal/index.html")
    html = html.replace("__RECOMMENDED_SITES__", rec_sites)
    html = render_shell(html, ".", "__NAV_PORTAL__", theme_css, nav_tpl)
    write_text("index.html", html)


def build_folding_guide(theme_css, nav_tpl):
    data, json_data_str, shops_json_str = load_folding_data()
    assert len(data) == 109, f"Expected 109 series, got {len(data)}"

    camp_counts = {
        "__CAMP_ALL__": str(len(data)),
        "__CAMP_CLASSIC__": str(sum(1 for d in data if d["campCode"] == "classic")),
        "__CAMP_BOUTIQUE__": str(sum(1 for d in data if d["campCode"] == "boutique")),
        "__CAMP_MAINSTREAM__": str(sum(1 for d in data if d["campCode"] == "mainstream")),
        "__CAMP_FULLSIZE__": str(sum(1 for d in data if d["campCode"] == "fullsize")),
        "__CAMP_TAIWAN__": str(sum(1 for d in data if d["campCode"] == "taiwan")),
        "__CAMP_CUSTOM__": str(sum(1 for d in data if d["campCode"] == "custom")),
        "__CAMP_EBIKE__": str(sum(1 for d in data if d.get("isEbike") or d["campCode"] == "ebike")),
    }

    html = read_text("apps/folding-guide/src/template_base.html")
    html = html.replace("/* __STYLES_CORE_CSS__ */", read_text("apps/folding-guide/src/styles_core.css"))
    html = html.replace("/* __STYLES_WIDGETS_CSS__ */", read_text("apps/folding-guide/src/styles_widgets.css"))
    html = html.replace("/* __APP_CORE_JS__ */", read_text("apps/folding-guide/src/app_core.js"))
    html = html.replace("/* __APP_CHARTS_JS__ */", read_text("apps/folding-guide/src/app_charts.js"))
    html = html.replace("/* __APP_WIDGETS_JS__ */", read_text("apps/folding-guide/src/app_widgets.js"))
    html = html.replace("__SERIES_DATA__", json_data_str)
    html = html.replace("__SHOPS_DATA__", shops_json_str)
    for placeholder, val in camp_counts.items():
        html = html.replace(placeholder, val)

    html = render_shell(html, "..", "__NAV_FOLDING__", theme_css, nav_tpl)
    write_text("folding-guide/index.html", html)


def build_gear_calc(theme_css, nav_tpl):
    html = read_text("apps/gear-calc/index.html")
    html = render_shell(html, "..", "__NAV_GEAR__", theme_css, nav_tpl)
    write_text("gear-calc/index.html", html)


def build_fitting(theme_css, nav_tpl):
    pages = [
        ("apps/fitting/index.html", "fitting/index.html", "__NAV_FIT_CALC__"),
        ("apps/fitting/principles.html", "fitting/principles.html", "__NAV_FIT_PRINCIPLES__"),
        ("apps/fitting/geometry.html", "fitting/geometry.html", "__NAV_FIT_GEOMETRY__"),
    ]
    for src, dst, nav_key in pages:
        html = read_text(src)
        html = render_shell(html, "..", nav_key, theme_css, nav_tpl)
        write_text(dst, html)


def build_maintenance(theme_css, nav_tpl):
    html = read_text("apps/maintenance/index.html")
    html = render_shell(html, "..", "__NAV_MAINT__", theme_css, nav_tpl)
    write_text("maintenance/index.html", html)


def build_routes(theme_css, nav_tpl):
    import json
    import shutil

    routes_raw = read_text("apps/routes/data/routes_data.json")
    routes_data = json.loads(routes_raw)
    basemaps_raw = read_text("apps/routes/data/basemaps.json")
    basemaps_data = json.loads(basemaps_raw)
    basemaps_json_str = json.dumps(basemaps_data, ensure_ascii=False)

    gen_src_dir = os.path.join(REPO_ROOT, "apps", "routes", "generated")
    gen_dst_dir = os.path.join(REPO_ROOT, "routes", "generated")
    os.makedirs(gen_dst_dir, exist_ok=True)

    merged_routes = []
    detail_tpl = read_text("apps/routes/detail.html")

    for r in routes_data:
        rid = r["id"]
        stats_path = os.path.join(gen_src_dir, f"{rid}.stats.json")
        if os.path.exists(stats_path):
            with open(stats_path, "r", encoding="utf-8") as sf:
                stats = json.load(sf)
            manual_km = r.get("distanceKm")
            if manual_km and stats.get("distanceKm"):
                if abs(manual_km - stats["distanceKm"]) / max(0.1, stats["distanceKm"]) > 0.10:
                    raise ValueError(
                        f"Route {rid} distanceKm mismatch >10%: meta={manual_km}, gpx={stats['distanceKm']}"
                    )
            r_merged = dict(r)
            r_merged.update(stats)
        else:
            r_merged = dict(r)

        merged_routes.append(r_merged)

        # Copy generated geo.js & light.gpx to published routes/generated/
        for ext in (".geo.js", ".light.gpx"):
            src_asset = os.path.join(gen_src_dir, f"{rid}{ext}")
            dst_asset = os.path.join(gen_dst_dir, f"{rid}{ext}")
            if os.path.exists(src_asset):
                shutil.copy2(src_asset, dst_asset)

        # Build dedicated route detail page routes/<id>/index.html
        r_json_str = json.dumps(r_merged, ensure_ascii=False)
        d_html = detail_tpl.replace("__ROUTE_NAME__", r_merged["name"])
        d_html = d_html.replace("__ROUTE_GEO_URL__", r_merged.get("geoUrl", f"generated/{rid}.geo.js"))
        d_html = d_html.replace("__ROUTE_JSON__", r_json_str)
        d_html = d_html.replace("__BASEMAPS_JSON__", basemaps_json_str)
        d_html = render_shell(d_html, "../..", "__NAV_ROUTES__", theme_css, nav_tpl)
        write_text(f"routes/{rid}/index.html", d_html)

    routes_json_str = json.dumps(merged_routes, ensure_ascii=False)
    rec_sites = read_text("shared/recommended_sites.json").strip()
    html = read_text("apps/routes/index.html")
    html = html.replace("__ROUTES_DATA__", routes_json_str)
    html = html.replace("__BASEMAPS_JSON__", basemaps_json_str)
    html = html.replace("__RECOMMENDED_SITES__", rec_sites)
    html = render_shell(html, "..", "__NAV_ROUTES__", theme_css, nav_tpl)
    write_text("routes/index.html", html)


def main():
    print("=== BUILDING WEB-BIKE-TOOLKIT ===")
    theme_css = read_text("shared/theme.css")
    nav_tpl = read_text("shared/nav.html")

    build_portal(theme_css, nav_tpl)
    build_folding_guide(theme_css, nav_tpl)
    build_gear_calc(theme_css, nav_tpl)
    build_fitting(theme_css, nav_tpl)
    build_maintenance(theme_css, nav_tpl)
    build_routes(theme_css, nav_tpl)
    print("=== BUILD COMPLETE ===")


if __name__ == "__main__":
    main()

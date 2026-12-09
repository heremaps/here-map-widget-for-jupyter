###############################################################################
#
# Copyright (c) 2026 HERE Europe B.V.
#
# SPDX-License-Identifier: MIT
# License-Filename: LICENSE
#
###############################################################################

"""Makes the pictures of the documentation, ``docs/images/*.jpg``, from real maps.

Each panel of a picture is a ``Map`` exported with ``to_html()``, opened in headless Chromium and screenshotted. The
panels of a picture are then laid out on a page with their labels, and that page is screenshotted as the picture.

    python scripts/docs_images.py            # every picture
    python scripts/docs_images.py basemaps   # only these
    python scripts/docs_images.py --list

It needs the ``dev`` extra (Playwright, with ``playwright install chromium``) and an API key, found the same way as
by ``Credentials``. The ``here_map_content``, ``camera_heading_tilt`` and ``index`` pictures read HERE Map Content:
they also need the ``hmc`` extra and platform credentials (``here.access.key.id``, ``here.access.key.secret``).
The ``migration_*`` pictures draw the same example with folium, Plotly and ipyleaflet (the ``migration`` extra), and
``migration_3_0_0`` with the 1.x widget, in a Python given by ``OLD_WIDGET_PYTHON``.
"""

import asyncio
import base64
import csv
import functools
import http.server
import json
import os
import random
import re
import subprocess
import sys
import tempfile
import textwrap
import threading
from collections.abc import Callable
from dataclasses import dataclass
from functools import cache
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = ROOT / "examples"
IMAGES = ROOT / "docs" / "images"
# The screenshots are 784 px wide: a picture is as wide as its panels side by side, up to 1600 px.
PANEL_WIDTH, MAX_WIDTH = 800, 1600

sys.path.insert(0, str(EXAMPLES / "here_map_content"))

from here_map_widget import (
    Circle,
    DrawControl,
    Heatmap,
    Map,
    MarkerCluster,
    Polygon,
    Polyline,
    build_color_stops,
)


@dataclass
class Panel:
    label: str
    build: Callable[[], Map]
    # What to do on the page before the screenshot, given the page and a function from fractions of the map to
    # page pixels: pick a tool, click a shape.
    act: Callable | None = None
    settle_ms: int = 8000  # tiles, and thousands of extruded blocks, take a few seconds to draw
    # The element screenshotted, and the one waited for first. Another library's map (the "before" of a migration
    # picture) has its own.
    selector: str = ".here-map-container"
    ready: str = ".here-map-container canvas"


class Page:
    """Another library's map, written as an HTML page by ``write(path)``: what ``shoot`` needs of a ``Map``."""

    def __init__(self, write: Callable[[str], None]) -> None:
        self.to_html = write


@dataclass
class Picture:
    rows: list  # (row title or None, [panel name, ...])
    columns: int


# Data ------------------------------------------------------------------------------------------------------------


@cache
def strasbourg_sections() -> dict:
    from cities import CITIES
    from sections import buildings

    return asyncio.run(buildings(CITIES["strasbourg"][0]))


@cache
def strasbourg_roads() -> dict:
    from cities import CITIES
    from ribbons import roads

    return asyncio.run(roads(CITIES["strasbourg"][0], exaggeration=10))


@cache
def lifted(city: str) -> dict:
    from cities import CITIES
    from ground import on_terrain
    from sections import buildings

    async def load():
        sections = await buildings(CITIES[city][0])
        await on_terrain(sections)
        return sections

    return asyncio.run(load())


def heat_points() -> list:
    """The points of examples/heatmap.ipynb, from a fixed seed: the same picture each time."""
    rng = random.Random(7)
    points = [
        {
            "lat": 52.5200 + rng.uniform(-0.05, 0.05),
            "lng": 13.4050 + rng.uniform(-0.08, 0.08),
            "value": rng.uniform(1, 10),
        }
        for _ in range(300)
    ]
    for lat, lng in ((52.530, 13.340), (52.495, 13.395)):
        points += [
            {"lat": lat + rng.gauss(0, 0.003), "lng": lng + rng.gauss(0, 0.0045), "value": 10} for _ in range(400)
        ]
    return points


def cluster_points() -> list:
    """The eight cities of examples/marker_cluster.ipynb, each with points scattered around it, from a fixed seed."""
    rng = random.Random(3)
    cities = [
        (51.5074, -0.1278, 60), (50.8543, 0.5735, 8), (51.8959, 0.8919, 10), (51.2802, 1.0789, 8),
        (52.4862, -1.8904, 30), (53.4808, -2.2426, 30), (54.9783, -1.6178, 15), (55.9533, -3.1883, 20),
    ]  # fmt: skip
    return [
        {"lat": lat + rng.gauss(0, 0.08), "lng": lng + rng.gauss(0, 0.12), "data": f"point {i}"}
        for lat, lng, count in cities
        for i in range(count)
    ]


# Maps ------------------------------------------------------------------------------------------------------------


def blocks(sections: dict, center, heading, tilt, zoom=16.5, by="building_height", top=40) -> Map:
    m = Map(center=center, zoom=zoom, heading=heading, tilt=tilt, height="600px", basemap_style="raster.normal.map")
    m.add_layer(
        sections,
        style={"strokeColor": "rgba(0, 0, 0, 0)"},
        style_by={"fillColor": {"property": by, "stops": [[0, "#dbeafe"], [top, "#1d4ed8"]]}},
        extrusion="height",
        options={"elevation": "base"},
    )
    return m


def buildings_map() -> Map:
    return blocks(strasbourg_sections(), (48.5815, 7.7500), heading=20, tilt=55)


def roads_map() -> Map:
    ribbons = strasbourg_roads()
    elevations = [f["properties"]["elevation"] for f in ribbons["features"]]
    m = Map(center=(48.5815, 7.7500), zoom=16.5, tilt=60, heading=20, height="600px", basemap_style="raster.normal.map")
    m.add_layer(
        strasbourg_sections(),
        style={"strokeColor": "rgba(0, 0, 0, 0)", "fillColor": "rgba(160, 160, 160, 0.9)"},
        extrusion="height",
        options={"elevation": "base"},
    )
    m.add_layer(
        ribbons,
        style={"strokeColor": "rgba(0, 0, 0, 0)"},
        style_by={
            "fillColor": {
                "property": "elevation",
                "stops": [[min(elevations), "#2563eb"], [max(elevations), "#dc2626"]],
            }
        },
        extrusion="height",
        options={"elevation": "base"},
    )
    return m


def lifted_map(city: str) -> Callable[[], Map]:
    def build():
        from cities import CITIES

        _, (lng, lat), zoom, heading, tilt = CITIES[city]
        sections = lifted(city)
        high = max(f["properties"]["ground"] for f in sections["features"])
        m = Map(
            center=(lat, lng), zoom=zoom, heading=heading, tilt=tilt, height="600px", basemap_style="raster.normal.map"
        )
        m.add_layer(
            sections,
            style={"strokeColor": "rgba(0, 0, 0, 0)"},
            style_by={"fillColor": {"property": "ground", "stops": [[0, "#2563eb"], [max(high, 1), "#dc2626"]]}},
            extrusion="height",
            options={"elevation": "base"},
        )
        return m

    return build


def camera_map(heading: float, tilt: float) -> Callable[[], Map]:
    return lambda: blocks(strasbourg_sections(), (48.5815, 7.7500), heading=heading, tilt=tilt)


def cluster_map(eps: int) -> Callable[[], Map]:
    def build():
        m = Map(center=(53.2, -1.2), zoom=6, height="600px")
        m.add_layer(MarkerCluster(data_points=cluster_points(), eps=eps, min_weight=2))
        return m

    return build


def heatmap_map(**options) -> Callable[[], Map]:
    def build():
        m = Map(center=(52.5200, 13.4050), zoom=12, height="600px")
        m.add_layer(Heatmap(data=heat_points(), interpolate=True, **options))
        return m

    return build


def choropleth_map() -> Map:
    from branca.colormap import linear

    states = json.loads((EXAMPLES / "us-states.json").read_text())
    with open(EXAMPLES / "us_unemployment_oct2012.csv") as f:
        unemployment = {row["State"]: float(row["Unemployment"]) for row in csv.DictReader(f)}
    for feature in states["features"]:
        feature["properties"]["unemployment"] = unemployment.get(feature["id"])
    scale = linear.YlOrRd_04.scale(min(unemployment.values()), max(unemployment.values()))
    m = Map(center=(38.5, -96.5), zoom=4, height="600px")
    m.add_vector(
        states,
        style={"fillOpacity": 0.8, "strokeColor": "#ffffff", "lineWidth": 1},
        style_by={"fillColor": {"property": "unemployment", "stops": build_color_stops(scale, unemployment.values())}},
    )
    return m


POLYGON = [
    (52.5252, 13.3948),
    (52.5258, 13.4030),
    (52.5226, 13.4074),
    (52.5190, 13.4046),
    (52.5186, 13.3970),
    (52.5212, 13.3926),
]


def draw_map() -> Map:
    m = Map(center=(52.5218, 13.3995), zoom=15, height="600px")
    m.add_object(
        Polygon(
            points=POLYGON, style={"strokeColor": "#1d4ed8", "lineWidth": 3, "fillColor": "rgba(29, 78, 216, 0.25)"}
        )
    )
    m.add_object(
        Polyline(
            points=[(52.5172, 13.3900), (52.5160, 13.3980), (52.5168, 13.4080)],
            style={"strokeColor": "#b91c1c", "lineWidth": 4},
        )
    )
    m.add_object(
        Circle(
            center=(52.5250, 13.4120),
            radius=180,
            style={"strokeColor": "#15803d", "fillColor": "rgba(22, 163, 74, 0.25)"},
        )
    )
    m.add_control(DrawControl())
    return m


def select_polygon(page, at) -> None:
    """The edit tool picked, and the polygon clicked: its vertex handles and side-midpoint handles show."""
    page.locator('.here-map-draw-btn[data-tool="edit"]').click()
    page.mouse.click(*at(0.48, 0.45))


def draw_in_progress(page, at) -> None:
    """The polygon tool picked, and three points clicked: the dashed line of the shape being drawn shows."""
    page.locator('.here-map-draw-btn[data-tool="polygon"]').click()
    for fx, fy in ((0.25, 0.75), (0.45, 0.85), (0.62, 0.78)):
        page.mouse.click(*at(fx, fy))
        page.wait_for_timeout(300)
    page.mouse.move(*at(0.66, 0.62))


def basemap_map(style: str | None = None, external: bool = False) -> Callable[[], Map]:
    def build():
        m = Map(center=(52.51477, 13.39847), zoom=14, height="600px")
        if external:
            import xyzservices.providers as xyz

            m.basemap = xyz.OpenStreetMap.Mapnik
        elif style:
            m.basemap_style = style
        return m

    return build


# Migration pictures: the example of each migration page, in the other library and in 3.0.0 ------------------------

US_CENTER = (38.5, -96.5)
ROUTE = [(52.5163, 13.3777), (52.5170, 13.3880), (52.5177, 13.3960), (52.5190, 13.4030), (52.5185, 13.4083)]


def unemployment() -> tuple[dict, dict]:
    states = json.loads((EXAMPLES / "us-states.json").read_text())
    with open(EXAMPLES / "us_unemployment_oct2012.csv") as f:
        rates = {row["State"]: float(row["Unemployment"]) for row in csv.DictReader(f)}
    return states, rates


def folium_choropleth() -> Page:
    import folium

    states, rates = unemployment()
    m = folium.Map(location=US_CENTER, zoom_start=4, width=784, height=600)
    folium.Choropleth(
        geo_data=states,
        data=list(rates.items()),
        columns=["State", "Unemployment"],
        key_on="feature.id",
        fill_color="YlOrRd",
        fill_opacity=0.8,
        line_color="white",
    ).add_to(m)
    return Page(m.save)


def plotly_choropleth() -> Page:
    import plotly.express as px

    states, rates = unemployment()
    fig = px.choropleth_map(
        {"State": list(rates), "Unemployment": list(rates.values())},
        geojson=states,
        locations="State",
        color="Unemployment",
        color_continuous_scale="YlOrRd",
        map_style="carto-positron",
        center={"lat": US_CENTER[0], "lon": US_CENTER[1]},
        zoom=2.9,
        opacity=0.8,
    )
    fig.update_layout(width=784, height=600, margin={"l": 0, "r": 0, "t": 0, "b": 0})
    return Page(lambda path: fig.write_html(path, include_plotlyjs="cdn"))


def ipyleaflet_route() -> Page:
    import ipyleaflet
    from ipywidgets import Layout
    from ipywidgets.embed import embed_minimal_html

    m = ipyleaflet.Map(center=(52.5178, 13.3980), zoom=15, layout=Layout(height="600px", width="784px"))
    m.add(ipyleaflet.Marker(location=ROUTE[0], draggable=True))
    m.add(ipyleaflet.Polyline(locations=ROUTE, color="blue", fill=False, weight=4))
    return Page(lambda path: embed_minimal_html(path, views=[m], title="ipyleaflet"))


# The 1.x widget draws its own picture: it runs in another Python, given by OLD_WIDGET_PYTHON, that has
# here-map-widget-for-jupyter 1.1.3 (uv venv old && uv pip install --python old here-map-widget-for-jupyter==1.1.3).
# The page it writes (ipywidgets' embed) holds the API key: it stays in the temporary folder of the run.
OLD_WIDGET_PAGE = """
import sys
from ipywidgets import Layout
from ipywidgets.embed import embed_minimal_html
import here_map_widget as h

m = h.Map(api_key=sys.argv[2], center=[51.0, -1.5], zoom=5, layout=Layout(height="600px", width="784px"))
line = h.LineString(points=[53.3477, -6.2597, 0, 51.5008, -0.1224, 0, 48.8567, 2.3508, 0])
m.add_object(h.Polyline(object=line, style={"strokeColor": "#1d4ed8", "lineWidth": 4}))
m.add_object(h.Marker(lat=53.3477, lng=-6.2597, draggable=True))
embed_minimal_html(sys.argv[1], views=[m], title="1.x", drop_defaults=False)
"""
EUROPE_LINE = [(53.3477, -6.2597), (51.5008, -0.1224), (48.8567, 2.3508)]


def old_widget_line() -> Page:
    python = os.environ.get("OLD_WIDGET_PYTHON")
    if not python:
        sys.exit("migration_3_0_0 needs OLD_WIDGET_PYTHON: a Python with here-map-widget-for-jupyter 1.1.3")
    key = Map().api_key
    return Page(lambda path: subprocess.run([python, "-c", OLD_WIDGET_PAGE, path, key], check=True))


def from_docs(page: str, marker: str) -> Callable[[], Map]:
    """The map ``m`` that the Python code block of ``docs/source/<page>.rst`` holding ``marker`` builds, run as written:
    the picture of an example is always the picture of that example."""

    def build() -> Map:
        text = (ROOT / "docs" / "source" / f"{page}.rst").read_text()
        blocks = re.findall(r"\.\. code-block:: python\n\n((?:    .*\n|\n)+)", text)
        (code,) = [block for block in blocks if marker in block]
        namespace: dict = {"display": lambda *args: None}
        exec("from here_map_widget import *", namespace)  # noqa: S102 -- an example may use the page's earlier imports
        exec(textwrap.dedent(code), namespace)  # noqa: S102 -- the documentation's own example
        return namespace["m"]

    return build


def here_line() -> Map:
    from here_map_widget import Marker

    m = Map(center=(51.0, -1.5), zoom=5, height="600px")
    m.add_object(Polyline(points=EUROPE_LINE, style={"strokeColor": "#1d4ed8", "lineWidth": 4}))
    m.add_object(Marker(lat=EUROPE_LINE[0][0], lng=EUROPE_LINE[0][1], draggable=True))
    return m


def here_route() -> Map:
    from here_map_widget import Marker

    m = Map(center=(52.5178, 13.3980), zoom=15, height="600px")
    m.add_object(Marker(lat=ROUTE[0][0], lng=ROUTE[0][1], draggable=True))
    m.add_object(Polyline(points=ROUTE, style={"strokeColor": "blue", "lineWidth": 4}))
    return m


# Pictures --------------------------------------------------------------------------------------------------------

PANELS = {
    "buildings": Panel("buildings.ipynb: the blocks of Strasbourg", buildings_map),
    "roads": Panel("roads.ipynb: the roads lifted to their elevation", roads_map),
    "lifted_izmir": Panel("buildings_lifted.ipynb: Izmir on its ground", lifted_map("izmir")),
    "lifted_sf": Panel("buildings_lifted.ipynb: San Francisco on its ground", lifted_map("san francisco")),
    **{
        f"heading_{h}": Panel(f"heading {h} ({side} up)", camera_map(h, 45))
        for h, side in ((0, "north"), (90, "east"), (180, "south"), (270, "west"))
    },
    **{
        f"tilt_{t}": Panel(f"tilt {t}" + (" (straight down)" if t == 0 else ""), camera_map(0, t))
        for t in (0, 20, 40, 60)
    },
    "camera_index": Panel(
        "Vector tiles, tilt 45, heading 90 (east up); the blue buildings are HERE Map Content", camera_map(90, 45)
    ),
    "cluster_32": Panel("MarkerCluster, eps=32", cluster_map(32)),
    "cluster_16": Panel("MarkerCluster, eps=16", cluster_map(16)),
    "heatmap": Panel(
        "Heatmap, the colors of examples/heatmap.ipynb",
        heatmap_map(colors={"0": "blue", "0.5": "yellow", "0.53": "red"}, opacity=0.6),
        settle_ms=15000,
    ),
    "heatmap_fine": Panel(
        "Heatmap, coarseness=0, sample_depth=8, a transparent lowest color",
        heatmap_map(
            coarseness=0,
            sample_depth=8,
            colors={"0": "rgba(0, 0, 255, 0)", "0.5": "rgba(0, 0, 255, 0.5)", "0.52": "yellow", "0.54": "red"},
        ),
        settle_ms=15000,
    ),
    "choropleth": Panel("style_by: unemployment by state", choropleth_map),
    "folium_choropleth": Panel(
        "folium: Choropleth", folium_choropleth, selector=".folium-map", ready=".leaflet-tile-loaded", settle_ms=6000
    ),
    "plotly_choropleth": Panel(
        "Plotly: px.choropleth_map", plotly_choropleth, selector=".js-plotly-plot", ready=".js-plotly-plot canvas"
    ),
    "ipyleaflet_route": Panel(
        "ipyleaflet: Marker and Polyline", ipyleaflet_route, selector=".leaflet-container", ready=".leaflet-tile-loaded"
    ),
    "here_choropleth": Panel("3.0.0: add_vector with style_by", choropleth_map),
    "here_route": Panel("3.0.0: Marker and Polyline", here_route),
    "map": Panel("Map(center=(52.5200, 13.4050), zoom=12)", from_docs("api_reference/map", "zoom=12,")),
    "first_map": Panel(
        "Map(center=(52.5163, 13.3777), zoom=14) and a Marker", from_docs("getting_started", "zoom=14)")
    ),
    "pins": Panel(
        'the default marker, Icon.pin() and Icon.pin("darkred")',
        from_docs("api_reference/marker", 'Icon.pin("darkred")'),
    ),
    "old_line": Panel(
        "1.x (1.1.3, Maps API for JavaScript 3.1): LineString and Polyline",
        old_widget_line,
        selector="div[style*='784px']",
        ready="canvas",
        settle_ms=12000,
    ),
    "here_line": Panel("3.0.0 (Maps API for JavaScript 3.2): Polyline(points=...)", here_line),
    "drawing": Panel("polygon tool: three points clicked", draw_map, draw_in_progress),
    "editing": Panel("edit tool: a polygon selected", draw_map, select_polygon),
    **{
        f"basemap_{name}": Panel(label, basemap_map(style, external))
        for name, label, style, external in (
            ("vector", "vector.normal.map (the default)", None, False),
            ("raster", "raster.normal.map", "raster.normal.map", False),
            ("topo", "vector.normal.topo", "vector.normal.topo", False),
            ("satellite", "raster.satellite.map", "raster.satellite.map", False),
            ("hybrid", "hybrid.day.raster", "hybrid.day.raster", False),
            ("external", "basemap=xyz.OpenStreetMap.Mapnik", None, True),
        )
    },
    **{
        f"docs_{name}": Panel(label, from_docs(page, marker), settle_ms=settle_ms)
        for name, label, page, marker, settle_ms in (
            ("marker", "Marker", "api_reference/marker", 'data="Brandenburg Gate"', 4000),
            ("icon_svg", "Icon: an SVG of 40 x 40 px", "api_reference/marker", "red_dot = (", 4000),
            ("objects", "Polyline, Polygon, Rectangle and Circle", "api_reference/objects", "reach = Circle", 4000),
            ("wkt", "WKT: a polygon with a hole", "api_reference/wkt", "WKT(", 4000),
            (
                "tile_seamap",
                "TileLayer(xyz.OpenSeaMap) over the HERE basemap",
                "api_reference/tile_layer",
                "OpenSeaMap",
                10000,
            ),
            (
                "tile_parcels",
                "TileLayer: the cadastral parcels of IGN",
                "api_reference/tile_layer",
                "PARCELLAIRE",
                15000,
            ),
            ("layer_first", "add_vector: a point, a line and a polygon", "api_reference/layer", "Museum Island", 4000),
            (
                "plotly_scatter",
                "px.scatter_map rewritten: add_vector with point_style_by",
                "migration_from_plotly",
                "row.name,",
                6000,
            ),
            (
                "geopandas_rivers",
                "add_layer(GeoDataFrame): the rivers of Natural Earth",
                "api_reference/geopandas",
                "ne_10m_rivers",
                8000,
            ),
            ("overlay", "Overlay: an image over a Bbox", "api_reference/tile_layer", "image-overlay/data/0.png", 6000),
            ("map_tokyo", 'basemap_style="tko.normal.day": Tokyo', "api_reference/map", "tko.normal.day", 4000),
        )
    },
}

PICTURES = {
    "camera_heading_tilt": Picture(
        [("heading, with tilt 45", ["heading_0", "heading_90", "heading_180", "heading_270"]),
         ("tilt, with heading 0", ["tilt_0", "tilt_20", "tilt_40", "tilt_60"])],
        columns=4,
    ),
    "here_map_content": Picture([(None, ["buildings", "roads", "lifted_izmir"])], columns=3),
    "marker_cluster_heatmap": Picture([(None, ["cluster_32", "cluster_16"]), (None, ["heatmap", "heatmap_fine"])], columns=2),
    "style_by_choropleth": Picture([(None, ["choropleth"])], columns=1),
    "map": Picture([(None, ["map"])], columns=1),
    "getting_started": Picture([(None, ["first_map"])], columns=1),
    "icon_pin": Picture([(None, ["pins"])], columns=1),
    "draw_control": Picture([(None, ["drawing", "editing"])], columns=2),
    "basemaps": Picture(
        [(None, ["basemap_vector", "basemap_raster", "basemap_topo"]),
         (None, ["basemap_satellite", "basemap_hybrid", "basemap_external"])],
        columns=3,
    ),
    "migration_folium": Picture([(None, ["folium_choropleth", "here_choropleth"])], columns=2),
    "migration_plotly": Picture([(None, ["plotly_choropleth", "here_choropleth"])], columns=2),
    "migration_ipyleaflet": Picture([(None, ["ipyleaflet_route", "here_route"])], columns=2),
    "migration_3_0_0": Picture([(None, ["old_line", "here_line"])], columns=2),
    "index": Picture([(None, ["camera_index", "cluster_32", "heatmap"]), (None, ["choropleth", "editing", "docs_map_tokyo"])], columns=3),
    **{
        f"docs_{name}": Picture([(None, [f"docs_{name}"])], columns=1)
        for name in ("marker", "icon_svg", "objects", "wkt", "tile_seamap", "tile_parcels", "layer_first", "plotly_scatter", "geopandas_rivers", "overlay", "map_tokyo")
    },
}  # fmt: skip


# Shooting --------------------------------------------------------------------------------------------------------


def serve(directory: Path) -> http.server.ThreadingHTTPServer:
    """``directory`` on a local port: tile servers such as OpenStreetMap's refuse pages opened from a file."""

    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *args):  # a request line holds the API key
            pass

    handler = functools.partial(Quiet, directory=str(directory))
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


def shoot(browser, m: Map, panel: Panel, key: str, workdir: Path, port: int) -> bytes:
    """A screenshot of the map ``m`` of ``panel`` exported with ``to_html()``, after the panel's ``act`` if any."""
    act, settle_ms = panel.act, panel.settle_ms
    html = workdir / "map.html"
    m.to_html(str(html))
    page = browser.new_page(viewport={"width": 800, "height": 620})
    page.goto(f"http://127.0.0.1:{port}/map.html?apiKey={quote(key)}")
    container = page.locator(panel.selector).first
    page.wait_for_selector(panel.ready, timeout=120000)
    page.wait_for_timeout(settle_ms)
    if act:
        box = container.bounding_box()
        act(page, lambda fx, fy: (box["x"] + box["width"] * fx, box["y"] + box["height"] * fy))
        page.wait_for_timeout(1500)
    png = container.screenshot()
    page.close()
    return png


def layout(picture: Picture, shots: dict) -> str:
    """The page that lays out the panels of ``picture`` with their labels."""
    gap = 12
    picture_width = min(picture.columns * PANEL_WIDTH, MAX_WIDTH)
    width = (picture_width - gap * (picture.columns + 1)) // picture.columns
    rows = []
    for title, names in picture.rows:
        cells = "".join(
            f'<figure><img src="data:image/png;base64,{base64.b64encode(shots[n]).decode()}" width="{width}">'
            f"<figcaption>{PANELS[n].label}</figcaption></figure>"
            for n in names
        )
        heading = f"<h2>{title}</h2>" if title else ""
        rows.append(f'{heading}<div class="row">{cells}</div>')
    return (
        "<html><head><style>"
        f"body {{ margin: 0; padding: {gap}px; width: {picture_width - 2 * gap}px; background: #fff;"
        " font: 18px Helvetica, Arial, sans-serif; color: #1f2937; }"
        f".row {{ display: flex; gap: {gap}px; margin-bottom: {gap}px; }}"
        "figure { margin: 0; } img { display: block; border: 1px solid #d1d5db; box-sizing: border-box; }"
        "figcaption { text-align: center; padding-top: 8px; }"
        "h2 { font-size: 22px; font-weight: normal; margin: 4px 0 10px; color: #111827; }"
        f"</style></head><body>{''.join(rows)}</body></html>"
    )


def make(names: list) -> None:
    from playwright.sync_api import sync_playwright

    needed = {n for name in names for _, row in PICTURES[name].rows for n in row}
    # Everything that reads data runs before Playwright starts: its sync API cannot share the thread with asyncio.run.
    maps = {n: PANELS[n].build() for n in sorted(needed)}
    key = Map().api_key
    if not key:
        sys.exit("No API key: see the Credentials documentation")
    with sync_playwright() as pw, tempfile.TemporaryDirectory() as tmp:
        server = serve(Path(tmp))
        browser = pw.chromium.launch(args=["--ignore-gpu-blocklist", "--enable-webgl"])
        shots = {}
        for n in sorted(needed):
            shots[n] = shoot(browser, maps[n], PANELS[n], key, Path(tmp), server.server_address[1])
            print("shot", n)
        for name in names:
            page = browser.new_page(viewport={"width": MAX_WIDTH, "height": 400})
            page.set_content(layout(PICTURES[name], shots))
            out = IMAGES / f"{name}.jpg"
            page.locator("body").screenshot(path=str(out), type="jpeg", quality=85)
            page.close()
            print("wrote", out.relative_to(ROOT), f"{out.stat().st_size // 1024} KB")
        browser.close()
        server.shutdown()


def main(argv: list) -> None:
    if "--list" in argv:
        print("\n".join(PICTURES))
        return
    names = argv or list(PICTURES)
    unknown = [n for n in names if n not in PICTURES]
    if unknown:
        sys.exit(f"unknown picture(s): {', '.join(unknown)}; --list gives them")
    IMAGES.mkdir(parents=True, exist_ok=True)
    make(names)


if __name__ == "__main__":
    main(sys.argv[1:])

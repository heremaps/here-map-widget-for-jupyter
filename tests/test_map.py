###############################################################################
#
# Copyright (c) 2026 HERE Europe B.V.
#
# SPDX-License-Identifier: MIT
# License-Filename: LICENSE
#
###############################################################################

"""Tests for the Map anywidget."""

import json
import pathlib
import shutil
import subprocess
import tempfile
from unittest.mock import MagicMock, patch

import ipywidgets
import pytest
import traitlets

from here_map_widget import (
    IML,
    Choropleth,
    Circle,
    GeoJSONSource,
    Heatmap,
    Layer,
    Map,
    Marker,
    MarkerCluster,
    Polygon,
    Polyline,
    Rectangle,
    Style,
    WidgetControl,
    build_color_stops,
)


@pytest.fixture
def map_widget():
    return Map(api_key="an_api_key")


@pytest.fixture
def marker():
    return Marker(lat=48.5818, lng=7.7510)


def run_generated_esm_scenario(map_widget, scenario: dict) -> dict:
    """Execute the Python-generated ESM in Node and return the observed behavior."""
    node = shutil.which("node")
    if node is None:
        pytest.skip("node is not installed")

    harness = pathlib.Path(__file__).parent / "js" / "generated_esm_harness.mjs"
    with tempfile.TemporaryDirectory() as temp_dir:
        temp_path = pathlib.Path(temp_dir)
        scenario_path = temp_path / "scenario.json"
        esm_path = temp_path / "map_bundle.mjs"
        scenario_path.write_text(json.dumps(scenario), encoding="utf-8")
        esm_path.write_text(map_widget._esm, encoding="utf-8")
        result = subprocess.run(
            [node, str(harness), str(scenario_path), str(esm_path)],
            capture_output=True,
            text=True,
            cwd=harness.parent,
            check=False,
        )
    if result.returncode != 0:
        pytest.fail(f"generated_esm_harness.mjs failed:\n{result.stdout}\n{result.stderr}")
    return json.loads(result.stdout)


def test_esm_bundles_the_logic_helpers_before_the_module(map_widget):
    # Keep this as a cheap structural bundle-shape assertion: ordering/export shape
    # is packaging glue, not runtime behavior worth executing in the node harness.
    esm = map_widget._esm
    assert esm.index("globalThis.hereMapLogic") < esm.index("const logic = globalThis.hereMapLogic")
    # The key notice (here_map_sdk.js) reads the credentials helpers when it parses a dropped file.
    assert esm.index("root.hereMapCredentialsLogic = api") < esm.index(
        "const credLogic = globalThis.hereMapCredentialsLogic"
    )
    assert esm.rstrip().endswith("export default { render };")


def test_set_look_at_data_is_only_called_for_a_nonzero_camera(map_widget):
    # Regression test: calling setLookAtData at all -- even with values matching the
    # engine's own defaults (0/0) -- mirrors and flips the whole map. A plain map
    # that never asks for heading/tilt must never call it.
    esm = map_widget._esm
    assert "initialHeading !== 0 || initialTilt !== 0" in esm
    assert "map.getViewModel().setLookAtData" in esm


def test_esm_uses_h_map_rect_not_h_map_rectangle(map_widget):
    # Regression test: the SDK's map-object class for a rectangle is H.map.Rect,
    # not H.map.Rectangle -- confirmed against legacy's own shipped
    # legacy/js/lib/objects/Rectangle.js (`new H.map.Rect(view.obj, {...})`) and
    # the vendored SDK source's own functional test suite (zero hits for
    # H.map.Rectangle anywhere, many correct hits for H.map.Rect). Using the
    # wrong name throws "H.map.Rectangle is not a constructor" in the browser
    # console only, never surfacing in Python -- the same silent-failure shape
    # as the H.map.Polygon bug above.
    esm = map_widget._esm
    assert "new H.map.Rect(" in esm
    assert "H.map.Rectangle" not in esm


def test_esm_wraps_polygon_geometry_for_h_map_polygon(map_widget):
    # Regression test: H.map.Polygon's constructor requires an H.geo.Polygon (or
    # H.geo.MultiPolygon), not a bare H.geo.LineString -- unlike H.map.Polyline,
    # which does take a bare LineString. Passing the LineString directly makes the
    # SDK reject it at runtime with "Error setting state: H.map.Polygon#setGeometry
    # (Argument #0 LINESTRING (...))", silently in the browser console, never
    # surfacing in Python.
    esm = map_widget._esm
    assert "new H.map.Polygon(new H.geo.Polygon(exterior, holes)" in esm


def test_esm_wires_up_a_frontend_only_fullscreen_control(map_widget):
    # requestFullscreen() only works from within a real user gesture, so this is a
    # plain click handler with no Python-observable state -- not a Map method
    # triggered via `send`. It's a real H.ui.Control (like legacy's
    # FullscreenControl), not a manually-positioned button, so it gets corner
    # placement/collision-avoidance with the zoom/layer-switcher controls for free.
    esm = map_widget._esm
    assert "class FullscreenControl extends H.ui.Control" in esm
    assert "here-map-fullscreen-btn" in esm
    assert "container.requestFullscreen()" in esm
    assert "document.exitFullscreen()" in esm
    assert 'document.addEventListener("fullscreenchange"' in esm
    assert 'ui.addControl("fullscreen", fullscreenControl)' in esm
    assert "H.ui.LayoutAlignment" in esm


def test_esm_wires_up_embedded_widget_control(map_widget):
    # WidgetControl (map.py) is the one legacy class that deserves real widget
    # composition -- unlike FullscreenControl's plain DOM button, its content is
    # a real child ipywidget view, resolved via the standard @jupyter-widgets/base
    # widget_manager every anywidget model already exposes (model.widget_manager.
    # get_model/create_view), not a hand-rolled DOM element built here.
    esm = map_widget._esm
    assert "class EmbeddedWidgetControl extends H.ui.Control" in esm
    assert '"H_ctl H_el H_grp"' in esm
    assert "logic.parseWidgetRef(cd.widget)" in esm
    assert "model.widget_manager" in esm
    assert ".get_model(modelId)" in esm
    assert ".create_view(childModel)" in esm
    assert "control.setContent(view.el)" in esm


def test_defaults(map_widget):
    assert map_widget.center == [0.0, 0.0]
    assert map_widget.zoom == 3
    assert map_widget.auto_fit is False
    assert map_widget._fit_world_on_render is True
    assert map_widget.min_zoom == 1.0
    assert map_widget.basemap_style == "vector.normal.map"
    assert map_widget.bounds == []
    assert map_widget.overlay_layers == []
    assert map_widget.heading == 0.0
    assert map_widget.tilt == 0.0
    assert map_widget.fullscreen_position == "top-right"
    assert map_widget.zoom_control is True
    assert map_widget.scale_bar is True
    assert map_widget.map_settings_control is True
    assert map_widget.zoom_rectangle is False
    assert map_widget.fullscreen_control is True
    assert map_widget.distance_measurement_control is False
    assert map_widget._iml_data == []


def test_fullscreen_position_is_settable():
    m = Map("key", fullscreen_position="bottom-left")
    assert m.fullscreen_position == "bottom-left"


def test_standard_controls_are_settable():
    m = Map("key", zoom_control=False, scale_bar=False, map_settings_control=False, zoom_rectangle=True)
    assert m.zoom_control is False
    assert m.scale_bar is False
    assert m.map_settings_control is False
    assert m.zoom_rectangle is True


def test_esm_waiting_for_api_key_notice_accepts_a_dropped_credentials_file(map_widget):
    # Runtime-sensitive generated-module behavior belongs in a Python-driven node
    # execution test: Python generated the bundle, and this verifies the notice's
    # dropped credentials.properties flow actually sets api_key and saves changes.
    result = run_generated_esm_scenario(
        map_widget,
        {
            "type": "drop-credentials",
            "credentialsText": "here.api.key=loaded-from-drop\n",
        },
    )
    assert result["apiKey"] == "loaded-from-drop"
    assert result["setCalls"] == [["api_key", "loaded-from-drop"]]
    assert result["saveChangesCount"] == 1
    assert "here-map-notice-error" not in result["noticeClasses"]


def test_min_zoom_is_settable():
    m = Map("key", min_zoom=5.0)
    assert m.min_zoom == 5.0


def test_basemap_style_is_settable():
    m = Map("key", basemap_style="tko.normal.day")
    assert m.basemap_style == "tko.normal.day"


def test_style_is_settable():
    m = Map("key", style=Style("https://example.com/style.json"))
    assert m.style == {"url": "https://example.com/style.json"}


def test_basemap_defaults_to_empty(map_widget):
    assert map_widget.basemap == {}


def test_basemap_accepts_a_url_template_string():
    m = Map("key", basemap="https://tiles.example.com/{z}/{x}/{y}.png")
    assert m.basemap == {"url": "https://tiles.example.com/{z}/{x}/{y}.png"}


def test_basemap_accepts_an_xyzservices_like_provider():
    # A minimal xyzservices.TileProvider stand-in -- duck-typed on build_url()/get(),
    # so this works without xyzservices installed (see contrib.to_geojson for the
    # same approach applied to GeoPandas/Shapely).
    class FakeProvider:
        def build_url(self, **kwargs):
            return "https://tile.openstreetmap.org/{z}/{x}/{y}.png"

        def get(self, key, default=None):
            return {"max_zoom": 19, "html_attribution": "(c) OSM"}.get(key, default)

    m = Map("key", basemap=FakeProvider())
    assert m.basemap == {
        "url": "https://tile.openstreetmap.org/{z}/{x}/{y}.png",
        "min_zoom": 1,
        "max_zoom": 19,
        "attribution": "(c) OSM",
    }


def test_basemap_accepts_a_dict_with_url_and_attribution():
    # For a URL template with no xyzservices.providers entry, but with attribution/zoom
    # limits attached -- e.g. Wikimedia's OSM-based tiles (notebooks/basemaps.ipynb).
    m = Map(
        "key",
        basemap={
            "url": "https://maps.wikimedia.org/osm-intl/{z}/{x}/{y}.png",
            "attribution": "(c) OpenStreetMap contributors",
        },
    )
    assert m.basemap == {
        "url": "https://maps.wikimedia.org/osm-intl/{z}/{x}/{y}.png",
        "min_zoom": 1,
        "max_zoom": 19,
        "attribution": "(c) OpenStreetMap contributors",
    }


def test_basemap_dict_defaults_missing_keys(map_widget):
    map_widget.basemap = {"url": "https://tiles.example.com/{z}/{x}/{y}.png"}
    assert map_widget.basemap == {
        "url": "https://tiles.example.com/{z}/{x}/{y}.png",
        "min_zoom": 1,
        "max_zoom": 19,
        "attribution": "",
    }


def test_basemap_rejects_unsupported_types(map_widget):
    with pytest.raises(TypeError, match="basemap expects"):
        map_widget.basemap = 123


def test_basemap_disabled_via_empty_string_after_construction():
    m = Map("key", basemap="https://tiles.example.com/{z}/{x}/{y}.png")
    m.basemap = ""
    assert m.basemap == {}


def test_basemap_with_a_real_xyzservices_provider():
    xyz = pytest.importorskip("xyzservices")
    m = Map("key", basemap=xyz.providers.OpenStreetMap.Mapnik)
    assert m.basemap["url"] == "https://tile.openstreetmap.org/{z}/{x}/{y}.png"
    assert m.basemap["max_zoom"] == 19


def test_esm_external_basemap_uses_image_tile_provider(map_widget):
    # Regression test: Map.basemap builds a plain H.map.provider.ImageTileProvider
    # (mirroring legacy's ImageTileProviderView, legacy/js/lib/provider/ImageTile.js),
    # not a createDefaultLayers() path -- it must win over basemap_style when set.
    esm = map_widget._esm
    assert "new H.map.provider.ImageTileProvider(" in esm
    assert "getURL:" in esm
    assert 'const basemap = model.get("basemap")' in esm


def test_esm_external_basemap_sets_tile_size(map_widget):
    # Regression test: tileSize is a *required* ImageTileProvider option (the vendored
    # SDK's @types/H.d.ts has it as `tileSize: number`, not optional) -- omitting it
    # rendered the whole basemap at the wrong scale (reported as blurry/low-resolution).
    esm = map_widget._esm
    assert "tileSize: XYZ_TILE_SIZE" in esm
    assert "XYZ_TILE_SIZE = 256" in esm


def test_esm_wires_up_throttled_pointermove_hover(map_widget):
    esm = map_widget._esm
    assert 'map.addEventListener("pointermove", onPointerMove)' in esm
    assert "logic.shouldThrottle(lastPointerMoveAt, now, POINTER_MOVE_THROTTLE_MS)" in esm
    assert 'emit("pointermove", event)' in esm


def test_esm_wires_feature_properties_styles_and_layer_hover(map_widget):
    esm = map_widget._esm
    assert "geoJSONFeatures" in esm
    assert "resolveFeatureStyle" in esm
    assert 'object.addEventListener("pointermove"' in esm
    assert 'object.addEventListener("pointerleave"' in esm
    assert "object.setData(metadata)" in esm
    assert "feature: featureData.feature" in esm
    assert "extrusion" in esm
    assert "elevation" in esm


def test_esm_wires_up_marker_drag_matching_legacy_recipe(map_widget):
    # Regression test: H.map.Marker doesn't reposition itself on drag by default (unlike
    # some other map libraries) -- legacy/js/lib/objects/Marker.js's exact recipe (track
    # the pointer/marker offset, disable the default pan behavior, re-apply setGeometry
    # on every "drag" tick) is required, not just `marker.draggable = true`.
    esm = map_widget._esm
    assert 'marker.addEventListener(\n      "dragstart"' in esm
    assert "map.geoToScreen(marker.getGeometry())" in esm
    assert "new H.math.Point(" in esm
    assert "behavior.disable()" in esm
    assert "map.screenToGeo(pointer.viewportX - marker.dragOffset.x" in esm
    assert "behavior.enable()" in esm
    assert 'type: "marker_dragend"' in esm


def test_esm_wires_up_marker_info_bubble(map_widget):
    esm = map_widget._esm
    assert "new H.ui.InfoBubble(position, { content })" in esm
    assert "ui.addBubble(currentInfoBubble)" in esm
    assert "ui.removeBubble(currentInfoBubble)" in esm


def test_esm_sends_viewportchange_only_on_mapviewchangeend(map_widget):
    # Regression test: pushToModel also runs on initial mount and container resize, neither
    # of which is a "viewport changed" interaction a callback should be notified about --
    # only the mapviewchangeend-triggered call (onViewChangeEnd) sends the event.
    esm = map_widget._esm
    assert 'map.addEventListener("mapviewchangeend", view.onViewChangeEnd)' in esm
    assert '{ type: "viewportchange"' in esm


def test_esm_tko_normal_day_style_uses_a_hand_built_omv_pipeline(map_widget):
    # Regression test: createDefaultLayers() never sets a Vector Tile API path, so
    # it's always "base" data (only basic Japan coverage) -- "core" (detailed Japan
    # streets/POIs) needs a separate, hand-built pipeline instead, confirmed against
    # https://docs.here.com/maps-api-for-js/docs/get-started-japan (not general SDK
    # knowledge, since this has no legacy equivalent to check against). Triggered by
    # basemap_style="tko.normal.day" specifically, not a separate variant trait.
    esm = map_widget._esm
    assert 'path: "v2/vectortiles/core/mc"' in esm
    assert '.getOMVService({ path: "v2/vectortiles/core/mc" }).createLayer(style, {' in esm
    assert "new H.map.render.harp.Style(" in esm
    assert 'model.get("basemap_style") === JAPAN_CORE_STYLE' in esm


def test_missing_api_key_falls_back_to_credentials():
    fake_credentials = MagicMock(api_key="resolved-key")
    with patch("here_map_widget.map.Credentials", return_value=fake_credentials):
        m = Map()
    assert m.api_key == "resolved-key"


def test_empty_api_key_falls_back_to_credentials():
    fake_credentials = MagicMock(api_key="resolved-key")
    with patch("here_map_widget.map.Credentials", return_value=fake_credentials):
        m = Map(api_key="")
    assert m.api_key == "resolved-key"


def test_explicit_api_key_skips_credentials_lookup():
    fake_credentials = MagicMock(api_key="resolved-key")
    with patch("here_map_widget.map.Credentials", return_value=fake_credentials) as mock_credentials:
        m = Map(api_key="explicit-key")
    assert m.api_key == "explicit-key"
    mock_credentials.assert_not_called()


def test_missing_api_key_falls_back_to_empty_string_when_credentials_has_none():
    fake_credentials = MagicMock(api_key=None)
    with patch("here_map_widget.map.Credentials", return_value=fake_credentials):
        m = Map()
    assert m.api_key == ""


def test_camera_traits_are_settable():
    m = Map("key", heading=180.0, tilt=45.0)
    assert m.heading == 180.0
    assert m.tilt == 45.0


def test_add_rejects_non_str_non_layer(map_widget):
    with pytest.raises(TypeError):
        map_widget._add([1, 2, 3])


def test_add_layer(map_widget):
    map_widget.add_layer("hybrid.day.vector")
    assert map_widget.overlay_layers == ["hybrid.day.vector"]


def test_add_layer_is_idempotent(map_widget):
    map_widget.add_layer("hybrid.day.vector")
    map_widget.add_layer("hybrid.day.vector")
    assert map_widget.overlay_layers == ["hybrid.day.vector"]


def test_add_layer_supports_multiple_layers(map_widget):
    map_widget.add_layer("hybrid.day.vector")
    map_widget.add_layer("hybrid.day.traffic")
    assert map_widget.overlay_layers == ["hybrid.day.vector", "hybrid.day.traffic"]


def test_add_layer_rejects_a_circle_object(map_widget):
    circle = Circle(center=(48.58, 7.75), radius=1000)

    with pytest.raises(TypeError, match="add_object"):
        map_widget.add_layer(circle)


def test_add_layer_rejects_a_polyline_object(map_widget):
    polyline = Polyline(points=[(48.58, 7.75), (48.59, 7.76)])

    with pytest.raises(TypeError, match="add_object"):
        map_widget.add_layer(polyline)


def test_add_layer_rejects_a_polygon_object(map_widget):
    polygon = Polygon(points=[(48.58, 7.75), (48.59, 7.76), (48.57, 7.77)])

    with pytest.raises(TypeError, match="add_object"):
        map_widget.add_layer(polygon)


def test_add_layer_rejects_a_rectangle_object(map_widget):
    rectangle = Rectangle(bounds=[(48.58, 7.75), (48.6, 7.8)])

    with pytest.raises(TypeError, match="add_object"):
        map_widget.add_layer(rectangle)


def test_add_rejects_mixed_shape_sequences(map_widget):
    with pytest.raises(TypeError, match="add_objects"):
        map_widget.add_layer(
            [Circle(center=(48.58, 7.75), radius=1000), Polyline(points=[(48.58, 7.75), (48.59, 7.76)])]
        )


def test_remove_layer(map_widget):
    map_widget.add_layer("hybrid.day.vector")
    map_widget.remove_layer("hybrid.day.vector")
    assert map_widget.overlay_layers == []


def test_the_camera_a_starting_view_publishes_keeps_the_fit_but_a_later_change_clears_it(map_widget):
    map_widget.fit_bounds(((47, 5), (55, 15)))
    fit = map_widget._fit_bounds_on_render
    assert fit == [[47, 5], [55, 15]]

    map_widget._handle_frontend_event(map_widget, {"type": "_view_starting"}, [])
    map_widget.center = [51.2, 10.0]  # the first push of a view: what the fit gave it
    map_widget.zoom = 5.0
    assert map_widget._fit_bounds_on_render == fit

    map_widget._handle_frontend_event(map_widget, {"type": "_ready"}, [])
    map_widget.zoom = 6.0  # a pan or zoom after the view is ready is a new camera
    assert map_widget._fit_bounds_on_render == []


def _one_point(lng):
    return {
        "type": "FeatureCollection",
        "features": [{"type": "Feature", "geometry": {"type": "Point", "coordinates": [lng, 52]}, "properties": {}}],
    }


def _synced_lngs(map_widget):
    return [f["geometry"]["coordinates"][0] for item in map_widget._layers_data for f in item["data"]["features"]]


def test_replacing_a_layers_source_follows_the_new_source(map_widget):
    layer = Layer(GeoJSONSource(_one_point(13)))
    map_widget.add_layer(layer)
    old = layer.source

    layer.source = GeoJSONSource(_one_point(14))
    assert _synced_lngs(map_widget) == [14]

    layer.source.data = _one_point(15)
    assert _synced_lngs(map_widget) == [15]

    old.data = _one_point(16)  # the old source is no longer followed
    assert _synced_lngs(map_widget) == [15]


def test_replacing_a_shared_source_keeps_it_for_the_other_layer(map_widget):
    shared = GeoJSONSource(_one_point(13))
    first, second = Layer(shared), Layer(shared)
    map_widget.add_layer(first)
    map_widget.add_layer(second)

    first.source = GeoJSONSource(_one_point(14))
    shared.data = _one_point(15)
    assert sorted(_synced_lngs(map_widget)) == [14, 15]


def test_a_removed_layer_no_longer_follows_its_source_being_replaced(map_widget):
    layer = Layer(GeoJSONSource(_one_point(13)))
    map_widget.add_layer(layer)
    map_widget.remove_layer(layer)

    layer.source = GeoJSONSource(_one_point(14))
    assert map_widget._layers_data == []


def test_remove_alias_removes_a_layer(map_widget):
    layer = map_widget.add_layer({"type": "FeatureCollection", "features": []})

    map_widget._remove(layer)

    assert map_widget._layers_data == []


def test_remove_alias_removes_a_batch_added_layer(map_widget):
    layer = map_widget.add_layer({"type": "FeatureCollection", "features": []})
    map_widget._remove(layer)
    assert map_widget._layers_data == []


def test_remove_geo_removes_a_shape(map_widget):
    circle = Circle(center=(48.58, 7.75), radius=1000)
    map_widget.add_object(circle)

    map_widget.remove_geo(circle)

    assert map_widget._circles_data == []


def test_add_object_dispatches_to_the_matching_object_collection(map_widget):
    route = Polyline(points=[(48.58, 7.75), (48.59, 7.76)])

    map_widget.add_object(route)

    assert len(map_widget._polylines_data) == 1


def test_add_objects_dispatches_by_object_type(map_widget):
    marker = Marker(lat=48.58, lng=7.75)
    route = Polyline(points=[(48.58, 7.75), (48.59, 7.76)])
    reach = Circle(center=(48.58, 7.75), radius=1000)

    map_widget.add_object([marker, route, reach])

    assert len(map_widget._markers_data) == 1
    assert len(map_widget._polylines_data) == 1
    assert len(map_widget._circles_data) == 1


def test_remove_object_dispatches_to_the_matching_object_collection(map_widget):
    route = Polyline(points=[(48.58, 7.75), (48.59, 7.76)])
    map_widget.add_object(route)

    map_widget.remove_object(route)

    assert map_widget._polylines_data == []


def test_remove_objects_dispatches_by_object_type(map_widget):
    marker = Marker(lat=48.58, lng=7.75)
    route = Polyline(points=[(48.58, 7.75), (48.59, 7.76)])
    reach = Circle(center=(48.58, 7.75), radius=1000)
    map_widget.add_object([marker, route, reach])

    map_widget.remove_object([marker, route, reach])

    assert map_widget._markers_data == []
    assert map_widget._polylines_data == []
    assert map_widget._circles_data == []


def test_add_object_rejects_non_mapobject(map_widget):
    with pytest.raises(TypeError, match="MapObject"):
        map_widget.add_object(object())


def test_remove_object_rejects_non_mapobject(map_widget):
    with pytest.raises(TypeError, match="MapObject"):
        map_widget.remove_object(object())


def test_remove_layer_never_added_is_a_noop(map_widget):
    map_widget.remove_layer("hybrid.day.vector")
    assert map_widget.overlay_layers == []


def test_add_control_rejects_non_widget_control(map_widget):
    with pytest.raises(TypeError):
        map_widget.add_control(ipywidgets.Button())


def test_add_control(map_widget):
    button = ipywidgets.Button()
    control = WidgetControl(widget=button, alignment="TOP_LEFT", transparent_bg=True)
    map_widget.add_control(control)
    assert len(map_widget._controls_data) == 1
    (data,) = map_widget._controls_data
    assert data["alignment"] == "TOP_LEFT"
    assert data["transparent_bg"] is True
    # WidgetControl.widget is an anywidget.WidgetTrait -- it serializes the live
    # child widget to a resolvable wire reference, not the widget object itself.
    assert data["widget"] == f"anywidget:{button.model_id}"


def test_add_control_is_idempotent(map_widget):
    control = WidgetControl(widget=ipywidgets.Button())
    map_widget.add_control(control)
    map_widget.add_control(control)
    assert len(map_widget._controls_data) == 1


def test_add_control_defaults(map_widget):
    control = WidgetControl(widget=ipywidgets.Button())
    map_widget.add_control(control)
    (data,) = map_widget._controls_data
    assert data["alignment"] == "RIGHT_BOTTOM"
    assert data["transparent_bg"] is False


def test_control_resyncs_on_attribute_change(map_widget):
    control = WidgetControl(widget=ipywidgets.Button())
    map_widget.add_control(control)
    control.alignment = "BOTTOM_LEFT"
    (data,) = map_widget._controls_data
    assert data["alignment"] == "BOTTOM_LEFT"


def test_control_resyncs_when_widget_is_reassigned(map_widget):
    control = WidgetControl()
    map_widget.add_control(control)
    assert map_widget._controls_data[0]["widget"] is None
    new_widget = ipywidgets.Button()
    control.widget = new_widget
    assert map_widget._controls_data[0]["widget"] == f"anywidget:{new_widget.model_id}"


def test_remove_control(map_widget):
    control = WidgetControl(widget=ipywidgets.Button())
    map_widget.add_control(control)
    map_widget.remove_control(control)
    assert map_widget._controls_data == []


def test_remove_control_never_added_is_a_noop(map_widget):
    map_widget.remove_control(WidgetControl(widget=ipywidgets.Button()))
    assert map_widget._controls_data == []


def test_widget_control_widget_defaults_to_none():
    assert WidgetControl().widget is None


def test_widget_control_rejects_non_widget_like_objects():
    with pytest.raises(traitlets.TraitError):
        WidgetControl(widget="not a widget")


def test_marker_cluster_defaults():
    cluster = MarkerCluster()
    assert cluster.data_points == []
    assert cluster.eps == 32.0
    assert cluster.min_weight == 2
    assert cluster.min_zoom == 0.0
    assert cluster.max_zoom == 22.0
    assert cluster.show_bubble is False
    assert cluster.evt_type == "tap"
    assert cluster.clusterer == "supercluster"
    assert cluster.strategy == "dynamicgrid"


def test_marker_cluster_rejects_an_unknown_strategy():
    with pytest.raises(traitlets.TraitError):
        MarkerCluster(strategy="kmeans")


def test_add_marker_cluster_rejects_non_marker_cluster(map_widget):
    with pytest.raises(TypeError, match="add_layer does not accept"):
        map_widget.add_layer(Marker())


def test_add_marker_cluster(map_widget):
    cluster = MarkerCluster(data_points=[{"lat": 1.0, "lng": 2.0, "weight": 3, "data": "x"}], eps=10)
    map_widget.add_layer(cluster)
    assert len(map_widget._marker_clusters_data) == 1
    (data,) = map_widget._marker_clusters_data
    assert data["data_points"] == [{"lat": 1.0, "lng": 2.0, "weight": 3, "data": "x"}]
    assert data["eps"] == 10


def test_add_marker_cluster_is_idempotent(map_widget):
    cluster = MarkerCluster()
    map_widget.add_layer(cluster)
    map_widget.add_layer(cluster)
    assert len(map_widget._marker_clusters_data) == 1


def test_marker_cluster_resyncs_on_attribute_change(map_widget):
    cluster = MarkerCluster()
    map_widget.add_layer(cluster)
    cluster.eps = 50
    (data,) = map_widget._marker_clusters_data
    assert data["eps"] == 50


def test_remove_marker_cluster(map_widget):
    cluster = MarkerCluster()
    map_widget.add_layer(cluster)
    map_widget.remove_layer(cluster)
    assert map_widget._marker_clusters_data == []


def test_remove_marker_cluster_never_added_is_a_noop(map_widget):
    map_widget.remove_layer(MarkerCluster())
    assert map_widget._marker_clusters_data == []


def test_add_marker_cluster_fits_its_data_points_when_auto_fit(auto_fit_map):
    cluster = MarkerCluster(data_points=[{"lat": 1.0, "lng": 2.0}, {"lat": -3.0, "lng": 5.0}])
    auto_fit_map.add_layer(cluster)
    auto_fit_map.send.assert_called_once_with({"type": "fit_bounds", "bounds": [[-3.0, 2.0], [1.0, 5.0]]})


def test_heatmap_defaults():
    heatmap = Heatmap()
    assert heatmap.data == []
    assert heatmap.colors == {}
    assert heatmap.interpolate is False
    assert heatmap.opacity == 1.0
    assert heatmap.assume_values is False
    assert (heatmap.type, heatmap.coarseness, heatmap.sample_depth) == ("density", 1, 4)  # the SDK's own defaults


def test_heatmap_sends_its_type_coarseness_and_sample_depth(map_widget):
    heatmap = Heatmap(data=[{"lat": 1.0, "lng": 2.0, "value": 3.0}], type="value", coarseness=0, sample_depth=8)
    map_widget.add_layer(heatmap)
    (sent,) = map_widget._heatmaps_data
    assert (sent["type"], sent["coarseness"], sent["sample_depth"]) == ("value", 0, 8)
    heatmap.sample_depth = 6
    assert map_widget._heatmaps_data[0]["sample_depth"] == 6


@pytest.mark.parametrize("bad", [{"type": "sum"}, {"coarseness": 4}, {"sample_depth": 0}])
def test_heatmap_rejects_an_option_the_sdk_does_not_take(bad):
    with pytest.raises(traitlets.TraitError):
        Heatmap(**bad)


def test_add_heatmap_rejects_non_heatmap(map_widget):
    with pytest.raises(TypeError, match="add_layer does not accept"):
        map_widget.add_layer(Marker())


def test_add_heatmap(map_widget):
    heatmap = Heatmap(data=[{"lat": 1.0, "lng": 2.0, "value": 3}], opacity=0.5)
    map_widget.add_layer(heatmap)


def test_an_iml_gets_the_key_of_the_map_whether_given_to_add_layer_or_to_add_object():
    by_layer, by_object, in_a_list = (IML("hrn:here:data::catalog/1", "layer") for _ in range(3))
    widget = Map(api_key="the-map-key")
    widget.add_layer(by_layer)
    widget.add_object(by_object)
    widget.add_object([in_a_list])
    assert [p._api_key for p in (by_layer, by_object, in_a_list)] == ["the-map-key"] * 3


def test_an_iml_on_the_map_gets_the_map_s_new_key():
    provider = IML("hrn:here:data::catalog/1", "layer")
    widget = Map(api_key="first-key")
    widget.add_layer(provider)
    widget.api_key = "second-key"
    assert provider._api_key == "second-key"


def test_add_layer_supports_iml_provider(map_widget):
    provider = IML("hrn:here:data::catalog/1", "layer", stats_bbox=((1.0, 2.0), (3.0, 4.0)))
    map_widget.add_layer(provider)
    assert provider in map_widget._iml_providers
    assert provider.statistics_bbox == [(1.0, 2.0), (3.0, 4.0)]
    assert map_widget._iml_data[0]["catalog_hrn"] == "hrn:here:data::catalog/1"
    assert map_widget._iml_data[0]["layer_id"] == "layer"
    assert map_widget._iml_data[0]["stats_bbox"] == [(1.0, 2.0), (3.0, 4.0)]


@pytest.mark.asyncio
async def test_add_layer_fetches_iml_statistics_when_bbox_missing(monkeypatch, map_widget):
    provider = IML("hrn:here:data::catalog/1", "layer")

    class Response:
        def raise_for_status(self):
            return None

        async def json(self):
            return {"bbox": {"value": [2.0, 1.0, 4.0, 3.0]}}

    class Session:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return None

        def get(self, *args, **kwargs):
            class CM:
                async def __aenter__(self_inner):
                    return Response()

                async def __aexit__(self_inner, *args):
                    return None

            return CM()

    monkeypatch.setattr("here_map_widget.layers.HTTPSession", Session)
    monkeypatch.setattr("here_map_widget.layers.Credentials", lambda: type("C", (), {"api_key": "api-key"})())
    map_widget.api_key = "api-key"
    map_widget.add_layer(provider)
    await provider.statistics()
    assert provider.statistics_bbox == [[1.0, 2.0], [3.0, 4.0]]


@pytest.mark.asyncio
async def test_iml_fetch_statistics_caches_bbox(monkeypatch):
    provider = IML("hrn:here:data::catalog/1", "layer")

    class Response:
        def raise_for_status(self):
            return None

        async def json(self):
            return {"bbox": {"value": [2.0, 1.0, 4.0, 3.0]}}

    class Session:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return None

        def get(self, *args, **kwargs):
            class CM:
                async def __aenter__(self_inner):
                    return Response()

                async def __aexit__(self_inner, *args):
                    return None

            return CM()

    monkeypatch.setattr("here_map_widget.layers.HTTPSession", Session)
    monkeypatch.setattr("here_map_widget.layers.Credentials", lambda: type("C", (), {"api_key": "api-key"})())
    bbox = await provider.statistics("api-key")
    assert bbox == [[1.0, 2.0], [3.0, 4.0]]
    assert provider.statistics_bbox == [[1.0, 2.0], [3.0, 4.0]]


@pytest.mark.asyncio
async def test_iml_from_hrn_fetches_statistics(monkeypatch):
    class Response:
        def raise_for_status(self):
            return None

        async def json(self):
            return {"bbox": {"value": [2.0, 1.0, 4.0, 3.0]}}

    class Session:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return None

        def get(self, *args, **kwargs):
            class CM:
                async def __aenter__(self_inner):
                    return Response()

                async def __aexit__(self_inner, *args):
                    return None

            return CM()

    monkeypatch.setattr("here_map_widget.layers.HTTPSession", Session)
    monkeypatch.setattr("here_map_widget.layers.Credentials", lambda: type("C", (), {"api_key": "api-key"})())
    provider = await IML.from_hrn("hrn:here:data::catalog/1", "layer")
    assert provider.statistics_bbox == [[1.0, 2.0], [3.0, 4.0]]


def test_remove_layer_supports_iml_provider(map_widget):
    provider = IML("hrn:here:data::catalog/1", "layer")
    map_widget.add_layer(provider)
    map_widget.remove_layer(provider)
    assert provider not in map_widget._iml_providers
    assert map_widget._iml_data == []


def test_add_heatmap_is_idempotent(map_widget):
    heatmap = Heatmap()
    map_widget.add_layer(heatmap)
    map_widget.add_layer(heatmap)
    assert len(map_widget._heatmaps_data) == 1


def test_heatmap_resyncs_on_attribute_change(map_widget):
    heatmap = Heatmap()
    map_widget.add_layer(heatmap)
    heatmap.opacity = 0.3
    (data,) = map_widget._heatmaps_data
    assert data["opacity"] == 0.3


def test_remove_heatmap(map_widget):
    heatmap = Heatmap()
    map_widget.add_layer(heatmap)
    map_widget.remove_layer(heatmap)
    assert map_widget._heatmaps_data == []


def test_remove_heatmap_never_added_is_a_noop(map_widget):
    map_widget.remove_layer(Heatmap())
    assert map_widget._heatmaps_data == []


def test_add_heatmap_fits_its_data_points_when_auto_fit(auto_fit_map):
    heatmap = Heatmap(data=[{"lat": 1.0, "lng": 2.0}, {"lat": -3.0, "lng": 5.0}])
    auto_fit_map.add_layer(heatmap)
    auto_fit_map.send.assert_called_once_with({"type": "fit_bounds", "bounds": [[-3.0, 2.0], [1.0, 5.0]]})


def test_after_a_removal_the_next_fit_still_holds_a_heatmap_whose_points_are_in_buffers(auto_fit_map):
    # Heatmap.from_data keeps its points in float32 buffers and their box in `bounds`; `data` is empty. A removal
    # rebuilds the running box from what is left on the map, which the next fit uses.
    pd = pytest.importorskip("pandas")
    heatmap = Heatmap.from_data(pd.DataFrame({"lat": [10.0, 20.0], "lng": [30.0, 40.0], "value": [1.0, 2.0]}))
    far = Marker(lat=-50.0, lng=-50.0)
    auto_fit_map.add_layer(heatmap)
    auto_fit_map.add_object(far)
    auto_fit_map.remove_object(far)
    auto_fit_map.send.reset_mock()
    auto_fit_map.add_object(Marker(lat=15.0, lng=35.0))
    fits = [c.args[0]["bounds"] for c in auto_fit_map.send.call_args_list if c.args[0]["type"] == "fit_bounds"]
    assert fits == [[[10.0, 30.0], [20.0, 40.0]]]


def _fits(widget):
    return [c.args[0]["bounds"] for c in widget.send.call_args_list if c.args[0]["type"] == "fit_bounds"]


def test_a_moved_marker_is_where_the_next_fit_looks_for_it(auto_fit_map):
    moved = Marker(lat=0.0, lng=0.0)
    auto_fit_map.add_object(moved)
    moved.lat, moved.lng = 50.0, 50.0
    auto_fit_map.send.reset_mock()
    auto_fit_map.add_object(Marker(lat=1.0, lng=1.0))
    assert _fits(auto_fit_map) == [[[1.0, 1.0], [50.0, 50.0]]]  # not [[0, 0], [1, 1]]: the old place is gone


def test_new_layer_data_is_what_the_next_fit_holds(auto_fit_map):
    point = lambda lng, lat: {
        "type": "Feature",
        "geometry": {"type": "Point", "coordinates": [lng, lat]},
        "properties": {},
    }
    layer = auto_fit_map.add_geojson({"type": "FeatureCollection", "features": [point(0.0, 0.0)]})
    layer.source.data = {"type": "FeatureCollection", "features": [point(40.0, 30.0)]}
    auto_fit_map.send.reset_mock()
    auto_fit_map.add_object(Marker(lat=31.0, lng=41.0))
    assert _fits(auto_fit_map) == [[[30.0, 40.0], [31.0, 41.0]]]


def test_an_iml_with_a_statistics_box_is_fitted_like_the_other_layers(auto_fit_map):
    auto_fit_map.add_layer(IML("hrn:here:data::catalog/1", "layer", stats_bbox=((1.0, 2.0), (3.0, 4.0))))
    assert _fits(auto_fit_map) == [[[1.0, 2.0], [3.0, 4.0]]]


def test_esm_wires_up_marker_cluster_and_heatmap_layers(map_widget):
    # Regression test: MarkerCluster (H.clustering.Provider -> H.map.layer.ObjectLayer)
    # and Heatmap (H.data.heatmap.Provider -> H.map.layer.TileLayer, not ObjectLayer --
    # see Heatmap's docstring for why) each need their own SDK module loaded on top of
    # the base mapsjs-core/service/ui/mapevents set, confirmed against the vendored
    # SDK's own demo harness rather than guessed.
    esm = map_widget._esm
    assert '"mapsjs-data.js"' in esm
    assert '"mapsjs-clustering.js"' in esm
    assert "new H.clustering.Provider(" in esm
    assert "new H.map.layer.ObjectLayer(provider)" in esm
    assert "const HereMapSupercluster = " in esm  # the default clusterer
    assert "new H.data.heatmap.Provider(" in esm
    assert "new H.map.layer.TileLayer(provider)" in esm


def test_center_accepts_a_tuple():
    m = Map("key", center=(48.57436, 7.71556))
    assert m.center == [48.57436, 7.71556]


def test_no_center_or_zoom_fits_the_world():
    m = Map("key")
    assert m._fit_world_on_render is True


def test_explicit_center_skips_world_fit():
    m = Map("key", center=(48.57436, 7.71556))
    assert m._fit_world_on_render is False


def test_explicit_zoom_skips_world_fit():
    m = Map("key", zoom=10)
    assert m._fit_world_on_render is False


def test_explicit_center_and_zoom_skips_world_fit():
    m = Map("key", center=(48.57436, 7.71556), zoom=10)
    assert m._fit_world_on_render is False


@pytest.mark.parametrize("trait, value", [("center", [48.57, 7.71]), ("zoom", 12.0)])
def test_a_center_or_zoom_set_after_construction_stops_the_world_fit(trait, value):
    # Set before the map is shown, or synced back from a view the user panned: a later view and to_html() open there.
    m = Map("key")
    setattr(m, trait, value)
    assert m._fit_world_on_render is False
    assert m.get_state()["_fit_world_on_render"] is False


def test_esm_fits_the_world_bounds_when_flagged(map_widget):
    # No explicit center/zoom: fit roughly the populated world instead of using
    # center/zoom's own (arbitrary) default values, computed directly via plain
    # Mercator math (boundsLookAt) rather than the SDK's own bounds-fit -- that
    # forces a much lower zoom just to fit whichever edge is closer to a pole,
    # overshooting badly on the other edge too (see WORLD_FIT_NORTH_LAT/
    # WORLD_FIT_SOUTH_LAT's comment in here_map.mjs).
    esm = map_widget._esm
    assert 'model.get("_fit_world_on_render")' in esm
    assert "logic.boundsLookAt(" in esm
    assert "WORLD_FIT_SOUTH_LAT" in esm
    assert "WORLD_FIT_NORTH_LAT" in esm


def test_esm_computes_fit_bounds_directly_not_via_sdk_bounds_fit(map_widget):
    # Regression test: fit_bounds()/auto_fit used to call the SDK's own
    # setLookAtData({bounds: ...}), which has the same near-pole overshoot bug
    # as the world-fit default -- a GeoJSON dataset with global coverage (e.g.
    # one that includes Antarctica) would repeat the world side by side after
    # an auto_fit. Now computed directly via boundsLookAt instead.
    esm = map_widget._esm
    assert "onCustomMessage" in esm
    assert "logic.boundsLookAt(viewPort.width, viewPort.height, south, west, north, east)" in esm


def test_esm_wires_up_the_incremental_add_x_remove_x_reconciler(map_widget):
    # Regression test: post-render, add_<x>/remove_<x> (Marker/Polyline/Polygon/
    # Rectangle/Circle) send a one-off command instead of resyncing the whole
    # _<x>s_data list. The frontend needs an id-keyed incremental-apply path
    # (makeObjectStore) alongside the existing "remove all, rebuild all" reconciler
    # (still used for the initial render snapshot and for bulk add_<x>s/remove_<x>s),
    # plus a "_ready" handshake so Python knows a view is actually listening before
    # it starts sending them.
    esm = map_widget._esm
    assert 'model.send({ type: "_ready" });' in esm
    assert "msg.type === `add_${name}`" in esm
    assert "msg.type === `remove_${name}`" in esm
    assert "marker: markers.store," in esm
    assert "...shapes.stores," in esm
    for name in ("marker", "polyline", "polygon", "rectangle", "circle"):
        assert f"{name}: {name}Store" in esm or name == "marker"
        assert f"const {name}Store = logic.makeObjectStore(map, build{name.capitalize()}Object);" in esm


def test_esm_wires_synchronous_context_menu_items_and_action_messages(map_widget):
    esm = map_widget._esm
    assert 'map.addEventListener("contextmenu", onContextMenu);' in esm
    assert 'model.get("context_menu")' in esm
    assert "new H.util.ContextItem" in esm
    assert 'type: "contextmenu_action"' in esm
    assert "H.util.ContextItem.SEPARATOR" in esm


def test_esm_supports_desktop_long_left_press_context_menus(map_widget):
    esm = map_widget._esm
    assert "LONG_LEFT_PRESS_MS = 650" in esm
    assert 'model.get("long_press_context_menu")' in esm
    assert "new H.mapevents.ContextMenuEvent" in esm
    assert 'map.addEventListener("pointercancel", onLongLeftPressUp);' in esm
    assert "suppressNextTap" in esm


def test_set_center(map_widget):
    map_widget.set_center((45.75049, 4.84418))
    assert map_widget.center == [45.75049, 4.84418]


def test_fit_bounds_sends_the_rectangle_to_the_frontend(map_widget):
    map_widget.send = MagicMock()
    map_widget.fit_bounds([[45.0, 4.0], [48.0, 8.0]])
    map_widget.send.assert_called_once_with({"type": "fit_bounds", "bounds": [[45.0, 4.0], [48.0, 8.0]]})


def test_to_html_carries_the_last_fit_bounds():
    # Issue #12: the fit was a one-off message only, so an exported page opened at center/zoom instead.
    m = Map(center=(41.40, -81.63), zoom=14, api_key="")
    m.add_object(Marker(lat=41.40, lng=-81.63))
    m.add_object(Marker(lat=53.38, lng=-1.47))
    m.fit_bounds(((41.40, -81.63), (53.38, -1.47)))
    assert '"_fit_bounds_on_render": [[41.4, -81.63], [53.38, -1.47]]' in m.to_html()


def test_auto_fit_keeps_its_bounds_for_to_html():
    m = Map(auto_fit=True, api_key="")
    m.add_object(Marker(lat=1.0, lng=2.0))
    m.add_object(Marker(lat=3.0, lng=4.0))
    assert m._fit_bounds_on_render == [[1.0, 2.0], [3.0, 4.0]]


@pytest.mark.parametrize(
    "later",
    [
        lambda m: m.set_center((10.0, 20.0)),
        lambda m: setattr(m, "zoom", 7),
        lambda m: m.fly_to((10.0, 20.0)),
    ],
    ids=["set_center", "zoom", "fly_to"],
)
def test_a_view_set_after_the_fit_wins_over_it(map_widget, later):
    map_widget.send = MagicMock()
    map_widget.fit_bounds([[45.0, 4.0], [48.0, 8.0]])
    later(map_widget)
    assert map_widget._fit_bounds_on_render == []


def test_fit_bounds_rejects_a_malformed_rectangle(map_widget):
    with pytest.raises((ValueError, TypeError)):
        map_widget.fit_bounds([45.0, 4.0])


def test_fly_to_sends_center_and_zoom(map_widget):
    map_widget.send = MagicMock()
    map_widget.fly_to((45.75049, 4.84418), zoom=14)
    map_widget.send.assert_called_once_with(
        {"type": "fly_to", "center": [45.75049, 4.84418], "zoom": 14, "speed": None}
    )


def test_fly_to_without_zoom_sends_none(map_widget):
    map_widget.send = MagicMock()
    map_widget.fly_to((45.75049, 4.84418))
    map_widget.send.assert_called_once_with(
        {"type": "fly_to", "center": [45.75049, 4.84418], "zoom": None, "speed": None}
    )


def test_fly_to_sends_speed(map_widget):
    map_widget.send = MagicMock()
    map_widget.fly_to((45.75049, 4.84418), zoom=14, speed=2)
    map_widget.send.assert_called_once_with({"type": "fly_to", "center": [45.75049, 4.84418], "zoom": 14, "speed": 2})


def test_esm_flies_to_via_a_single_combined_set_look_at_data_call(map_widget):
    # Regression test, two layers:
    # 1. fly_to must not go through setLookAtData's heading/tilt fields (mirrors/flips
    #    the map, see test_set_look_at_data_is_only_called_for_a_nonzero_camera above) --
    #    the lookAt object built here only ever carries position/zoom.
    # 2. fly_to must issue ONE combined animated setLookAtData({position, zoom}, true)
    #    call, not separate setCenter(..., true) + setZoom(..., true) calls -- the
    #    latter each independently call setLookAtData, so the second (zoom-only) one
    #    was observed to cut the first's in-flight position animation short (e.g.
    #    flying Manhattan -> Sydney stalled zoomed out over NJ/Brooklyn, never actually
    #    panning further, once the zoom update landed).
    esm = map_widget._esm
    assert 'msg.type === "fly_to"' in esm
    assert "const lookAt = { position: { lat, lng } };" in esm
    assert "lookAt.zoom = logic.clampZoom(msg.zoom);" in esm
    assert "map.getViewModel().setLookAtData(lookAt, animate);" in esm
    assert "map.setCenter({ lat, lng }, true);" not in esm
    assert "map.setZoom(logic.clampZoom(msg.zoom), true);" not in esm


def test_esm_flies_to_with_speed_as_an_animate_multiplier(map_widget):
    # setLookAtData's animate param doubles as a speed factor when given a positive
    # number instead of a bare boolean (see ViewModel.js's own doc comment) -- fly_to's
    # optional speed is passed straight through as that multiplier, falling back to a
    # plain `true` when no (positive) speed is given.
    esm = map_widget._esm
    assert 'typeof msg.speed === "number" && msg.speed > 0 ? msg.speed : true' in esm


def test_on_interaction_dispatches_frontend_events(map_widget):
    events = []
    map_widget.on_interaction(lambda **event: events.append(event))

    map_widget._handle_frontend_event(map_widget, {"type": "click", "coordinates": [48.5, 7.7]}, [])

    assert events == [{"type": "click", "coordinates": [48.5, 7.7]}]


def test_on_interaction_registers_a_callback_once(map_widget):
    events = []

    def handler(**event):
        events.append(event)

    map_widget.on_interaction(handler)
    map_widget.on_interaction(handler)
    map_widget._handle_frontend_event(map_widget, {"type": "click", "coordinates": [48.5, 7.7]}, [])

    assert len(events) == 1


def test_on_interaction_remove(map_widget):
    events = []

    def handler(**event):
        events.append(event)

    map_widget.on_interaction(handler)
    map_widget.on_interaction(handler, remove=True)
    map_widget._handle_frontend_event(map_widget, {"type": "click", "coordinates": [48.5, 7.7]}, [])

    assert events == []


def test_context_menu_action_dispatches_to_registered_callbacks(map_widget):
    actions = []
    map_widget.context_menu = [{"id": "center_here", "label": "Center here", "target": "map"}]
    map_widget.on_context_menu_action(lambda **action: actions.append(action))

    map_widget._handle_frontend_event(
        map_widget,
        {
            "type": "contextmenu_action",
            "action_id": "center_here",
            "label": "Center here",
            "target": {"kind": "map"},
            "coordinates": [48.5, 7.7],
        },
        [],
    )

    assert actions == [
        {
            "action_id": "center_here",
            "label": "Center here",
            "target": {"kind": "map"},
            "coordinates": [48.5, 7.7],
        }
    ]


def test_context_menu_action_callback_can_be_removed(map_widget):
    actions = []

    def handler(**action):
        actions.append(action)

    map_widget.on_context_menu_action(handler)
    map_widget.on_context_menu_action(handler, remove=True)
    map_widget._handle_frontend_event(map_widget, {"type": "contextmenu_action", "action_id": "x"}, [])

    assert actions == []


def test_context_menu_items_are_synced(map_widget):
    map_widget.context_menu = [{"id": "remove", "label": "Remove", "target": "circle"}]

    assert map_widget.context_menu == [{"id": "remove", "label": "Remove", "target": "circle"}]


def test_long_press_context_menu_is_separate_and_empty_by_default(map_widget):
    assert map_widget.long_press_context_menu == []
    map_widget.long_press_context_menu = [{"id": "inspect", "label": "Inspect"}]

    assert map_widget.context_menu == []
    assert map_widget.long_press_context_menu == [{"id": "inspect", "label": "Inspect"}]


@pytest.mark.parametrize("content", [None, "click", {}, {"coordinates": [1.0, 2.0]}])
def test_malformed_frontend_messages_are_ignored(map_widget, content):
    map_widget.on_interaction(lambda **event: pytest.fail(f"should not be called with {event}"))
    map_widget._handle_frontend_event(map_widget, content, [])


def test_ready_message_flips_rendered_and_is_not_forwarded_to_on_interaction(map_widget):
    assert map_widget._rendered is False
    map_widget.on_interaction(lambda **event: pytest.fail(f"should not be called with {event}"))

    map_widget._handle_frontend_event(map_widget, {"type": "_ready"}, [])

    assert map_widget._rendered is True


def test_marker_dragend_updates_the_matching_markers_position(map_widget, marker):
    map_widget.add_object(marker)

    map_widget._handle_frontend_event(
        map_widget, {"type": "marker_dragend", "id": id(marker), "lat": 45.75, "lng": 4.84}, []
    )

    assert (marker.lat, marker.lng) == (45.75, 4.84)
    assert map_widget._markers_data[0]["lat"] == 45.75
    assert map_widget._markers_data[0]["lng"] == 4.84


def test_marker_dragend_ignores_an_unknown_marker_id(map_widget, marker):
    map_widget.add_object(marker)

    map_widget._handle_frontend_event(map_widget, {"type": "marker_dragend", "id": 0, "lat": 1.0, "lng": 2.0}, [])

    assert (marker.lat, marker.lng) == (48.5818, 7.7510)


def test_marker_dragend_is_forwarded_to_on_interaction_as_a_plain_dragend_event(map_widget, marker):
    map_widget.add_object(marker)
    events = []
    map_widget.on_interaction(lambda **event: events.append(event))

    map_widget._handle_frontend_event(
        map_widget, {"type": "marker_dragend", "id": id(marker), "lat": 45.75, "lng": 4.84}, []
    )

    assert events == [{"type": "dragend", "coordinates": [45.75, 4.84]}]


@pytest.fixture
def point():
    return {"type": "Feature", "geometry": {"type": "Point", "coordinates": [7.7510, 48.5818]}, "properties": {}}


@pytest.fixture
def source(point):
    return GeoJSONSource(data=point)


@pytest.fixture
def layer(source):
    return Layer(source)


def test_geojson_source_defaults():
    assert GeoJSONSource().data == {}


def test_geojson_source_accepts_data(point):
    assert GeoJSONSource(point).data == point


def test_layer_defaults(source):
    layer = Layer(source)
    assert layer.source is source
    assert layer.point_style == {}


def test_layer_accepts_point_style(source):
    layer = Layer(source, point_style={"fillColor": "#ff0000", "radius": 10})
    assert layer.point_style == {"fillColor": "#ff0000", "radius": 10}


def test_layer_style_defaults_to_empty(source):
    assert Layer(source).style == {}


def test_layer_accepts_style(source):
    layer = Layer(source, style={"strokeColor": "blue", "lineWidth": 3})
    assert layer.style == {"strokeColor": "blue", "lineWidth": 3}


def test_layer_accepts_feature_styling_and_hover_options(source):
    layer = Layer(
        source,
        hover_style={"fillColor": "yellow"},
        style_by={"fillColor": {"property": "value", "stops": [[0, "blue"], [10, "red"]]}},
        point_style_by={"radius": {"property": "count", "range": [3, 12]}},
        extrusion={"property": "height", "range": [0, 100]},
        elevation=4,
        tooltip="height",
    )
    assert layer.hover_style == {"fillColor": "yellow"}
    assert layer.style_by["fillColor"]["property"] == "value"
    assert layer.point_style_by["radius"]["property"] == "count"
    assert layer.extrusion["property"] == "height"
    assert layer.elevation == 4
    assert layer.tooltip == "height"


def test_add_layer_object_populates_layers_data(map_widget, layer, point):
    map_widget._add(layer)
    assert map_widget._layers_data == [{"point_style": {}, "style": {}, "data": point}]


def test_add_layer_notifies_observers_with_populated_layers_data(map_widget, layer, point):
    # Regression test: _sync_layers must build the new `_layers_data` list
    # locally and assign it to the trait exactly once. Traitlets fires change
    # notifications (which is what pushes the new value over the anywidget
    # comm to the frontend) synchronously on assignment, not on later in-place
    # mutation -- assigning `[]` first and `.append()`-ing into it would only
    # ever notify/sync that initial empty list, leaving the frontend
    # permanently without any layer data despite `_layers_data` looking
    # correct afterwards from the Python side.
    observed = []
    map_widget.observe(lambda change: observed.append(change["new"]), names="_layers_data")
    map_widget._add(layer)
    assert len(observed) == 1
    assert observed[0] == [{"point_style": {}, "style": {}, "data": point}]


def test_feature_styling_options_are_carried_through_layers_data(map_widget, source):
    layer = Layer(source, hover_style={"fillColor": "yellow"}, color_by="value", size_by="count")
    map_widget._add(layer)
    data = map_widget._layers_data[0]
    assert data["hover_style"] == {"fillColor": "yellow"}
    assert data["color_by"] == "value"
    assert data["size_by"] == "count"


def test_layer_tooltip_is_carried_through_layers_data(map_widget, source):
    layer = Layer(source, tooltip="height")
    map_widget._add(layer)
    assert map_widget._layers_data[0]["tooltip"] == "height"


def test_layer_tooltip_defaults_to_empty_and_is_omitted(map_widget, layer):
    map_widget._add(layer)
    assert "tooltip" not in map_widget._layers_data[0]


def test_changing_feature_styling_options_resyncs_layers_data(map_widget, layer):
    map_widget._add(layer)
    layer.style_by = {"fillColor": {"property": "score", "stops": [[0, "blue"], [1, "red"]]}}
    assert map_widget._layers_data[0]["style_by"] == layer.style_by
    layer.hover_style = {"lineWidth": 4}
    assert map_widget._layers_data[0]["hover_style"] == {"lineWidth": 4}


def test_build_color_stops_with_callable_scale():
    stops = build_color_stops(lambda value: f"c{value}", [10, 0, 10, 5])
    assert stops == [[0, "c0"], [5, "c5"], [10, "c10"]]


def test_build_color_stops_with_mapping_scale():
    stops = build_color_stops({0: "blue", 5: "green", 10: "red"}, [10, 5, 0, 5])
    assert stops == [[0, "blue"], [5, "green"], [10, "red"]]


def test_build_color_stops_rejects_invalid_scale():
    with pytest.raises(TypeError, match="callable or mapping"):
        build_color_stops("not-a-scale", [0, 1])


def test_add_layer_object_is_idempotent(map_widget, layer):
    map_widget._add(layer)
    map_widget._add(layer)
    assert len(map_widget._layers_data) == 1


def test_add_layer_object_supports_multiple_layers(map_widget, source, point):
    a = Layer(source)
    b = Layer(GeoJSONSource(point))
    map_widget._add(a)
    map_widget._add(b)
    assert len(map_widget._layers_data) == 2


def test_multiple_layers_can_share_one_source(map_widget, source):
    halo = Layer(source, point_style={"radius": 14})
    core = Layer(source, point_style={"radius": 4})
    map_widget._add(halo)
    map_widget._add(core)
    assert len(map_widget._layers_data) == 2

    # Regression test: traitlets dedups `source.observe(self._sync_layers, ...)`
    # calls sharing the same bound method, so removing one of two layers that
    # share a source must not crash on unobserve, nor stop the remaining
    # layer from resyncing when the shared source's data changes.
    map_widget._remove(halo)
    assert len(map_widget._layers_data) == 1

    new_data = {"type": "Feature", "geometry": {"type": "Point", "coordinates": [1.0, 2.0]}, "properties": {}}
    source.data = new_data
    assert map_widget._layers_data[0]["data"] == new_data

    map_widget._remove(core)
    assert map_widget._layers_data == []


def test_remove_layer_object(map_widget, layer):
    map_widget._add(layer)
    map_widget._remove(layer)
    assert map_widget._layers_data == []


def test_remove_layer_object_never_added_is_a_noop(map_widget, layer):
    map_widget._remove(layer)
    assert map_widget._layers_data == []


def test_changing_layer_point_style_resyncs_layers_data(map_widget, layer):
    map_widget._add(layer)
    layer.point_style = {"radius": 12}
    assert map_widget._layers_data[0]["point_style"] == {"radius": 12}


def test_add_layer_rejects_circle_even_when_point_radius_is_desired(map_widget):
    circle = Circle(center=(48.58, 7.75), radius=1000, style={"fillColor": "orange"})

    with pytest.raises(TypeError, match="add_object"):
        map_widget.add_layer(circle)


def test_changing_layer_style_resyncs_layers_data(map_widget, layer):
    map_widget._add(layer)
    layer.style = {"strokeColor": "blue"}
    assert map_widget._layers_data[0]["style"] == {"strokeColor": "blue"}


def test_changing_source_data_resyncs_layers_data(map_widget, layer, source):
    map_widget._add(layer)
    new_data = {"type": "Feature", "geometry": {"type": "Point", "coordinates": [4.8, 45.75]}, "properties": {}}
    source.data = new_data
    assert map_widget._layers_data[0]["data"] == new_data


def test_removed_layer_object_no_longer_resyncs_layers_data(map_widget, layer, source):
    map_widget._add(layer)
    map_widget._remove(layer)
    source.data = {"type": "Feature", "geometry": {"type": "Point", "coordinates": [0.0, 0.0]}, "properties": {}}
    assert map_widget._layers_data == []


def test_add_layer_string_and_object_are_independent(map_widget, layer):
    map_widget.add_layer("hybrid.day.vector")
    map_widget._add(layer)
    assert map_widget.overlay_layers == ["hybrid.day.vector"]
    assert len(map_widget._layers_data) == 1


def test_remove_layer_string_does_not_touch_layer_objects(map_widget, layer):
    map_widget.add_layer("hybrid.day.vector")
    map_widget._add(layer)
    map_widget.remove_layer("hybrid.day.vector")
    assert map_widget.overlay_layers == []
    assert len(map_widget._layers_data) == 1


def test_add_geojson_builds_a_layer_and_source(map_widget, point):
    layer = map_widget.add_geojson(point)
    assert isinstance(layer, Layer)
    assert isinstance(layer.source, GeoJSONSource)
    assert layer.source.data == point
    assert map_widget._layers_data == [{"point_style": {}, "style": {}, "data": point}]


def test_add_geojson_accepts_a_style(map_widget, point):
    layer = map_widget.add_geojson(point, style={"fillColor": "#ff0000", "radius": 10})
    assert layer.point_style == {"fillColor": "#ff0000", "radius": 10}
    assert map_widget._layers_data[0]["point_style"] == {"fillColor": "#ff0000", "radius": 10}


def test_add_geojson_forwards_tooltip_to_layer(map_widget, point):
    layer = map_widget.add_geojson(point, tooltip="name")
    assert layer.tooltip == "name"
    assert map_widget._layers_data[0]["tooltip"] == "name"


def test_add_geojson_returned_layer_can_be_removed(map_widget, point):
    layer = map_widget.add_geojson(point)
    map_widget._remove(layer)
    assert map_widget._layers_data == []


def test_add_geojson_returned_layer_resyncs_on_data_change(map_widget, point):
    layer = map_widget.add_geojson(point)
    new_point = {"type": "Feature", "geometry": {"type": "Point", "coordinates": [0.0, 0.0]}, "properties": {}}
    layer.source.data = new_point
    assert map_widget._layers_data[0]["data"] == new_point


def test_add_layer_accepts_a_list_of_polygon_objects(map_widget):
    polygons = [
        Polygon(points=[(48.58, 7.75), (48.60, 7.77), (48.56, 7.79)], style={"fillColor": "#f00"}),
        Polygon(points=[(45.75, 4.84), (45.77, 4.86), (45.73, 4.88)], style={"fillColor": "#0f0"}),
    ]

    map_widget.add_object(polygons)

    assert len(map_widget._polygons_data) == 2
    assert map_widget._polygons_data[0]["style"] == {"fillColor": "#f00"}
    assert map_widget._polygons_data[1]["style"] == {"fillColor": "#0f0"}


def test_add_vector_builds_a_layer_and_source(map_widget):
    linestring = {"type": "LineString", "coordinates": [[7.75, 48.58], [4.84, 45.75]]}
    layer = map_widget.add_vector(linestring)
    assert isinstance(layer, Layer)
    assert layer.source.data == linestring
    assert layer.style == {}
    assert layer.point_style == {}


def test_add_vector_accepts_style_and_point_style_independently(map_widget, point):
    layer = map_widget.add_vector(point, style={"strokeColor": "blue"}, point_style={"radius": 9})
    assert layer.style == {"strokeColor": "blue"}
    assert layer.point_style == {"radius": 9}
    assert map_widget._layers_data[0]["style"] == {"strokeColor": "blue"}
    assert map_widget._layers_data[0]["point_style"] == {"radius": 9}


def test_add_vector_forwards_tooltip_to_layer(map_widget, point):
    layer = map_widget.add_vector(point, tooltip="name")
    assert layer.tooltip == "name"
    assert map_widget._layers_data[0]["tooltip"] == "name"


# Map.add_layer (GeoPandas/Shapely interop via contrib.to_geojson)


def test_add_forwards_a_plain_geojson_dict_to_add_geojson(map_widget, point):
    layer = map_widget.add_layer(point)
    assert isinstance(layer, Layer)
    assert layer.source.data == point
    assert map_widget._layers_data == [{"point_style": {}, "style": {}, "data": point}]


def test_add_accepts_a_geo_interface_object_without_geopandas_or_shapely(map_widget):
    # A minimal __geo_interface__ implementer (see contrib.to_geojson) -- proves
    # `add_layer` works without either optional dependency installed.
    class FakeGeometry:
        def __init__(self):
            self.__geo_interface__ = {"type": "Point", "coordinates": (7.7510, 48.5818)}

    layer = map_widget.add_layer(FakeGeometry())
    assert layer.source.data == {"type": "Point", "coordinates": (7.7510, 48.5818)}


def test_add_accepts_a_point_style(map_widget, point):
    layer = map_widget.add_layer(point, point_style={"fillColor": "#ff0000", "radius": 10})
    assert layer.point_style == {"fillColor": "#ff0000", "radius": 10}


def test_add_accepts_a_style_for_line_and_polygon_features(map_widget):
    linestring = {"type": "LineString", "coordinates": [[7.75, 48.58], [4.84, 45.75]]}
    layer = map_widget.add_layer(linestring, style={"strokeColor": "blue", "lineWidth": 3})
    assert layer.style == {"strokeColor": "blue", "lineWidth": 3}
    assert layer.source.data == linestring


def test_add_forwards_tooltip_to_layer(map_widget, point):
    layer = map_widget.add_layer(point, point_style={"fillColor": "#e6550d"}, tooltip="name")
    assert layer.tooltip == "name"
    assert map_widget._layers_data[0]["tooltip"] == "name"


def test_add_rejects_objects_without_a_geo_interface(map_widget):
    with pytest.raises(TypeError, match="__geo_interface__"):
        map_widget.add_layer(object())


def test_add_with_a_real_geodataframe(map_widget):
    gpd = pytest.importorskip("geopandas")
    shapely = pytest.importorskip("shapely")
    gdf = gpd.GeoDataFrame(
        {"name": ["Strasbourg Cathedral"]},
        geometry=[shapely.geometry.Point(7.7510, 48.5818)],
        crs="EPSG:4326",
    )
    layer = map_widget.add_layer(gdf)
    assert isinstance(layer, Layer)
    assert layer.source.data["type"] == "FeatureCollection"
    assert layer.source.data["features"][0]["geometry"] == {"type": "Point", "coordinates": (7.7510, 48.5818)}


def test_add_with_a_real_shapely_geometry(map_widget):
    shapely = pytest.importorskip("shapely")
    layer = map_widget.add_layer(shapely.geometry.Point(7.7510, 48.5818))
    assert layer.source.data == {"type": "Point", "coordinates": (7.7510, 48.5818)}


def test_add_markers_populates_markers_data_in_one_sync(map_widget):
    sync_calls = []
    original_sync = map_widget._sync_markers
    map_widget._sync_markers = lambda *a, **kw: (sync_calls.append(1), original_sync(*a, **kw))

    a = Marker(lat=1.0, lng=1.0)
    b = Marker(lat=2.0, lng=2.0)
    map_widget.add_object([a, b])

    assert len(sync_calls) == 1
    assert [d["lat"] for d in map_widget._markers_data] == [1.0, 2.0]


def test_add_markers_rejects_non_marker(map_widget):
    with pytest.raises(TypeError):
        map_widget.add_object([Marker(), [1.0, 2.0]])


def test_add_markers_is_idempotent(map_widget, marker):
    map_widget.add_object([marker, marker])
    assert len(map_widget._markers_data) == 1


def test_remove_markers(map_widget):
    a = Marker(lat=1.0, lng=1.0)
    b = Marker(lat=2.0, lng=2.0)
    map_widget.add_object([a, b])
    map_widget.remove_object([a, b])
    assert map_widget._markers_data == []


def test_add_polylines_populates_polylines_data_in_one_sync(map_widget):
    sync_calls = []
    original_sync = map_widget._sync_polylines
    map_widget._sync_polylines = lambda *a, **kw: (sync_calls.append(1), original_sync(*a, **kw))

    a = Polyline(points=[(1.0, 1.0)])
    b = Polyline(points=[(2.0, 2.0)])
    map_widget.add_object([a, b])

    assert len(sync_calls) == 1
    assert len(map_widget._polylines_data) == 2


def test_add_polylines_rejects_non_polyline(map_widget):
    with pytest.raises(TypeError):
        map_widget.add_object([Polyline(), [[1.0, 1.0]]])


def test_remove_polylines(map_widget):
    a = Polyline()
    b = Polyline()
    map_widget.add_object([a, b])
    map_widget.remove_object([a, b])
    assert map_widget._polylines_data == []


def test_add_polygons_populates_polygons_data_in_one_sync(map_widget):
    sync_calls = []
    original_sync = map_widget._sync_polygons
    map_widget._sync_polygons = lambda *a, **kw: (sync_calls.append(1), original_sync(*a, **kw))

    a = Polygon(points=[(1.0, 1.0), (2.0, 2.0), (3.0, 3.0)])
    b = Polygon(points=[(4.0, 4.0), (5.0, 5.0), (6.0, 6.0)])
    map_widget.add_object([a, b])

    assert len(sync_calls) == 1
    assert len(map_widget._polygons_data) == 2


def test_add_polygons_rejects_non_polygon(map_widget):
    with pytest.raises(TypeError):
        map_widget.add_object([Polygon(), [[1.0, 1.0]]])


def test_remove_polygons(map_widget):
    a = Polygon()
    b = Polygon()
    map_widget.add_object([a, b])
    map_widget.remove_object([a, b])
    assert map_widget._polygons_data == []


def test_add_rectangles_populates_rectangles_data_in_one_sync(map_widget):
    sync_calls = []
    original_sync = map_widget._sync_rectangles
    map_widget._sync_rectangles = lambda *a, **kw: (sync_calls.append(1), original_sync(*a, **kw))

    a = Rectangle(bounds=[(1.0, 1.0), (2.0, 2.0)])
    b = Rectangle(bounds=[(3.0, 3.0), (4.0, 4.0)])
    map_widget.add_object([a, b])

    assert len(sync_calls) == 1
    assert len(map_widget._rectangles_data) == 2


def test_add_rectangles_rejects_non_rectangle(map_widget):
    with pytest.raises(TypeError):
        map_widget.add_object([Rectangle(), [(1.0, 1.0), (2.0, 2.0)]])


def test_remove_rectangles(map_widget):
    a = Rectangle()
    b = Rectangle()
    map_widget.add_object([a, b])
    map_widget.remove_object([a, b])
    assert map_widget._rectangles_data == []


def test_add_circles_populates_circles_data_in_one_sync(map_widget):
    sync_calls = []
    original_sync = map_widget._sync_circles
    map_widget._sync_circles = lambda *a, **kw: (sync_calls.append(1), original_sync(*a, **kw))

    a = Circle(center=(1.0, 1.0))
    b = Circle(center=(2.0, 2.0))
    map_widget.add_object([a, b])

    assert len(sync_calls) == 1
    assert len(map_widget._circles_data) == 2


def test_add_circles_rejects_non_circle(map_widget):
    with pytest.raises(TypeError):
        map_widget.add_object([Circle(), (1.0, 1.0)])


def test_remove_circles(map_widget):
    a = Circle()
    b = Circle()
    map_widget.add_object([a, b])
    map_widget.remove_object([a, b])
    assert map_widget._circles_data == []


# Post-render singular add_<x>/remove_<x>: a one-off command instead of a full
# _<x>s_data resync. `map_widget._rendered` starts False (no test here simulates a
# real frontend view), so every test above this point exercises the pre-render,
# full-resync path unaffected by this -- these tests flip the flag explicitly.


def test_post_render_add_marker_sends_a_one_off_command_instead_of_resyncing(map_widget, marker):
    map_widget._rendered = True
    map_widget.send = MagicMock()

    map_widget.add_object(marker)

    map_widget.send.assert_called_once_with(
        {
            "type": "add_marker",
            "lat": 48.5818,
            "lng": 7.7510,
            "data": "",
            "draggable": False,
            "icon": "",
            "icon_height": None,
            "icon_width": None,
            "icon_anchor": None,
            "info": "",
            "evt_type": "tap",
            "show_bubble": False,
            "id": id(marker),
        }
    )
    assert map_widget._markers_data == []


def test_post_render_add_and_remove_of_an_iml_sync_its_list_since_the_frontend_has_no_one_off_command(map_widget):
    # The frontend handles add_<x>/remove_<x> for markers and shapes only: an "add_iml" was dropped there, and the
    # IML never reached the map.
    iml = IML(catalog_hrn="hrn:here:data::olp-here:catalog", layer_id="layer")
    map_widget._rendered = True
    map_widget.send = MagicMock()

    map_widget.add_object(iml)
    assert len(map_widget._iml_data) == 1
    map_widget.remove_object(iml)
    assert map_widget._iml_data == []
    map_widget.send.assert_not_called()


def test_post_render_remove_marker_sends_a_one_off_command_instead_of_resyncing(map_widget, marker):
    map_widget.add_object(marker)
    stale_data = map_widget._markers_data
    map_widget._rendered = True
    map_widget.send = MagicMock()

    map_widget.remove_object(marker)

    map_widget.send.assert_called_once_with({"type": "remove_marker", "id": id(marker)})
    assert map_widget._markers_data == stale_data
    assert marker not in map_widget._markers


def test_post_render_add_polyline_sends_a_one_off_command_instead_of_resyncing(map_widget):
    p = Polyline(points=[(48.58, 7.75), (45.75, 4.84)])
    map_widget._rendered = True
    map_widget.send = MagicMock()

    map_widget.add_object(p)

    map_widget.send.assert_called_once_with(
        {"type": "add_polyline", "points": [[48.58, 7.75], [45.75, 4.84]], "style": {}, "id": id(p)}
    )
    assert map_widget._polylines_data == []


def test_post_render_remove_polyline_sends_a_one_off_command_instead_of_resyncing(map_widget):
    p = Polyline(points=[(48.58, 7.75)])
    map_widget.add_object(p)
    stale_data = map_widget._polylines_data
    map_widget._rendered = True
    map_widget.send = MagicMock()

    map_widget.remove_object(p)

    map_widget.send.assert_called_once_with({"type": "remove_polyline", "id": id(p)})
    assert map_widget._polylines_data == stale_data
    assert p not in map_widget._polylines


def test_post_render_add_polygon_sends_a_one_off_command_instead_of_resyncing(map_widget):
    p = Polygon(points=[(1.0, 1.0), (2.0, 2.0), (3.0, 3.0)])
    map_widget._rendered = True
    map_widget.send = MagicMock()

    map_widget.add_object(p)

    map_widget.send.assert_called_once_with(
        {
            "type": "add_polygon",
            "points": [[1.0, 1.0], [2.0, 2.0], [3.0, 3.0]],
            "holes": [],
            "style": {},
            "extrusion": 0.0,
            "elevation": 0.0,
            "id": id(p),
        }
    )
    assert map_widget._polygons_data == []


def test_post_render_remove_polygon_sends_a_one_off_command_instead_of_resyncing(map_widget):
    p = Polygon(points=[(1.0, 1.0), (2.0, 2.0), (3.0, 3.0)])
    map_widget.add_object(p)
    stale_data = map_widget._polygons_data
    map_widget._rendered = True
    map_widget.send = MagicMock()

    map_widget.remove_object(p)

    map_widget.send.assert_called_once_with({"type": "remove_polygon", "id": id(p)})
    assert map_widget._polygons_data == stale_data
    assert p not in map_widget._polygons


def test_post_render_add_rectangle_sends_a_one_off_command_instead_of_resyncing(map_widget):
    r = Rectangle(bounds=[(45.0, 4.0), (48.0, 8.0)])
    map_widget._rendered = True
    map_widget.send = MagicMock()

    map_widget.add_object(r)

    map_widget.send.assert_called_once_with(
        {
            "type": "add_rectangle",
            "bounds": [[45.0, 4.0], [48.0, 8.0]],
            "style": {},
            "extrusion": 0.0,
            "elevation": 0.0,
            "id": id(r),
        }
    )
    assert map_widget._rectangles_data == []


def test_post_render_remove_rectangle_sends_a_one_off_command_instead_of_resyncing(map_widget):
    r = Rectangle(bounds=[(45.0, 4.0), (48.0, 8.0)])
    map_widget.add_object(r)
    stale_data = map_widget._rectangles_data
    map_widget._rendered = True
    map_widget.send = MagicMock()

    map_widget.remove_object(r)

    map_widget.send.assert_called_once_with({"type": "remove_rectangle", "id": id(r)})
    assert map_widget._rectangles_data == stale_data
    assert r not in map_widget._rectangles


def test_post_render_add_circle_sends_a_one_off_command_instead_of_resyncing(map_widget):
    c = Circle(center=(48.58, 7.75), radius=500.0)
    map_widget._rendered = True
    map_widget.send = MagicMock()

    map_widget.add_object(c)

    map_widget.send.assert_called_once_with(
        {
            "type": "add_circle",
            "center": [48.58, 7.75],
            "radius": 500.0,
            "style": {},
            "extrusion": 0.0,
            "elevation": 0.0,
            "id": id(c),
        }
    )
    assert map_widget._circles_data == []


def test_post_render_remove_circle_sends_a_one_off_command_instead_of_resyncing(map_widget):
    c = Circle(center=(48.58, 7.75), radius=500.0)
    map_widget.add_object(c)
    stale_data = map_widget._circles_data
    map_widget._rendered = True
    map_widget.send = MagicMock()

    map_widget.remove_object(c)

    map_widget.send.assert_called_once_with({"type": "remove_circle", "id": id(c)})
    assert map_widget._circles_data == stale_data
    assert c not in map_widget._circles


def test_post_render_add_marker_still_updates_auto_fit(auto_fit_map, marker):
    auto_fit_map._rendered = True

    auto_fit_map.add_object(marker)

    auto_fit_map.send.assert_called_with({"type": "fit_bounds", "bounds": [[48.5818, 7.751], [48.5818, 7.751]]})


# auto_fit: add_<x>/add_<x>s re-fits the viewport to the combined bounding box
# of everything currently on the map, not just what was just added.


@pytest.fixture
def auto_fit_map():
    m = Map(api_key="an_api_key", auto_fit=True)
    m.send = MagicMock()
    return m


def test_auto_fit_defaults_to_false(map_widget):
    assert map_widget.auto_fit is False


def test_add_marker_does_not_fit_by_default(map_widget):
    map_widget.send = MagicMock()
    map_widget.add_object(Marker(lat=1.0, lng=2.0))
    map_widget.send.assert_not_called()


def test_add_marker_fits_when_auto_fit(auto_fit_map):
    auto_fit_map.add_object(Marker(lat=1.0, lng=2.0))
    auto_fit_map.send.assert_called_once_with({"type": "fit_bounds", "bounds": [[1.0, 2.0], [1.0, 2.0]]})


def test_add_markers_fits_the_combined_bbox_when_auto_fit(auto_fit_map):
    auto_fit_map.add_object([Marker(lat=1.0, lng=2.0), Marker(lat=3.0, lng=-4.0)])
    auto_fit_map.send.assert_called_once_with({"type": "fit_bounds", "bounds": [[1.0, -4.0], [3.0, 2.0]]})


def test_add_polyline_fits_its_points_when_auto_fit(auto_fit_map):
    auto_fit_map.add_object(Polyline(points=[(1.0, 2.0), (3.0, -4.0)]))
    auto_fit_map.send.assert_called_once_with({"type": "fit_bounds", "bounds": [[1.0, -4.0], [3.0, 2.0]]})


def test_add_polygon_fits_its_points_when_auto_fit(auto_fit_map):
    auto_fit_map.add_object(Polygon(points=[(1.0, 2.0), (3.0, -4.0), (0.0, 0.0)]))
    auto_fit_map.send.assert_called_once_with({"type": "fit_bounds", "bounds": [[0.0, -4.0], [3.0, 2.0]]})


def test_add_rectangle_fits_its_bounds_when_auto_fit(auto_fit_map):
    auto_fit_map.add_object(Rectangle(bounds=[(1.0, 2.0), (3.0, 4.0)]))
    auto_fit_map.send.assert_called_once_with({"type": "fit_bounds", "bounds": [[1.0, 2.0], [3.0, 4.0]]})


def test_add_circle_fits_its_bbox_when_auto_fit(auto_fit_map):
    auto_fit_map.add_object(Circle(center=(0.0, 0.0), radius=111320.0))
    (call,) = auto_fit_map.send.call_args_list
    (message,) = call.args
    assert message["type"] == "fit_bounds"
    (south, west), (north, east) = message["bounds"]
    assert south == pytest.approx(-1.0, abs=1e-6)
    assert north == pytest.approx(1.0, abs=1e-6)
    assert west == pytest.approx(-1.0, abs=1e-6)
    assert east == pytest.approx(1.0, abs=1e-6)


def test_add_polygons_fits_the_combined_bbox_when_auto_fit(auto_fit_map):
    a = Polygon(points=[(1.0, 2.0)])
    b = Polygon(points=[(-3.0, 5.0)])
    auto_fit_map.add_object([a, b])
    auto_fit_map.send.assert_called_once_with({"type": "fit_bounds", "bounds": [[-3.0, 2.0], [1.0, 5.0]]})


def test_no_op_add_does_not_fit(auto_fit_map):
    p = Polygon()
    auto_fit_map.add_object(p)
    auto_fit_map.send.reset_mock()
    auto_fit_map.add_object(p)  # already added, idempotent
    auto_fit_map.send.assert_not_called()


def test_add_fits_the_bbox_of_everything_added_so_far_not_just_the_latest(auto_fit_map):
    # Regression test: a second, unrelated add_<x> call must still cover the
    # first object's point(s) in its fit -- not overwrite the view with only
    # the latest addition's bounds.
    auto_fit_map.add_object(Marker(lat=1.0, lng=2.0))
    auto_fit_map.add_object(Polygon(points=[(-3.0, 5.0)]))
    auto_fit_map.send.assert_called_with({"type": "fit_bounds", "bounds": [[-3.0, 2.0], [1.0, 5.0]]})
    assert auto_fit_map.send.call_count == 2


def test_add_layer_fits_its_geojson_point_data_when_auto_fit(auto_fit_map):
    geojson = {"type": "Feature", "geometry": {"type": "Point", "coordinates": [2.0, 1.0]}}
    layer = Layer(GeoJSONSource(data=geojson))
    auto_fit_map._add(layer)
    auto_fit_map.send.assert_called_once_with({"type": "fit_bounds", "bounds": [[1.0, 2.0], [1.0, 2.0]]})


def test_add_layer_fits_its_geojson_linestring_data_when_auto_fit(auto_fit_map):
    # Regression test: auto_fit must cover every geometry type a Layer can render
    # now (see add_vector), not just Point -- this river-like LineString's bbox
    # should be [[-3.0, 2.0], [1.0, 5.0]], not an empty/unfitted bbox.
    geojson = {"type": "LineString", "coordinates": [[2.0, 1.0], [5.0, -3.0]]}
    layer = Layer(GeoJSONSource(data=geojson))
    auto_fit_map._add(layer)
    auto_fit_map.send.assert_called_once_with({"type": "fit_bounds", "bounds": [[-3.0, 2.0], [1.0, 5.0]]})


def test_add_layer_fits_a_polygon_feature_collections_bbox_when_auto_fit(auto_fit_map):
    # Regression test for the recursive descent in _flatten_geojson_positions --
    # a Polygon's coordinates nest one level deeper than a LineString's.
    geojson = {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "geometry": {
                    "type": "Polygon",
                    "coordinates": [[[2.0, 1.0], [2.0, -3.0], [5.0, -3.0], [5.0, 1.0], [2.0, 1.0]]],
                },
            },
        ],
    }
    layer = Layer(GeoJSONSource(data=geojson))
    auto_fit_map._add(layer)
    auto_fit_map.send.assert_called_once_with({"type": "fit_bounds", "bounds": [[-3.0, 2.0], [1.0, 5.0]]})


def test_add_geojson_fits_the_combined_bbox_with_prior_objects_when_auto_fit(auto_fit_map):
    auto_fit_map.add_object(Marker(lat=1.0, lng=2.0))
    geojson = {"type": "Feature", "geometry": {"type": "Point", "coordinates": [-3.0, 5.0]}}
    auto_fit_map.add_geojson(geojson)
    auto_fit_map.send.assert_called_with({"type": "fit_bounds", "bounds": [[1.0, -3.0], [5.0, 2.0]]})


def test_add_layer_named_overlay_does_not_fit(auto_fit_map):
    auto_fit_map.add_layer("hybrid.day.vector")
    auto_fit_map.send.assert_not_called()


def test_remove_shrinks_the_running_bbox_for_the_next_add(auto_fit_map):
    # Regression test: the running auto-fit bbox only grows incrementally on add
    # (for O(1) cost per add), so a removal must trigger a full recompute --
    # otherwise a later add would keep including a removed object's stale extent.
    far_marker = Marker(lat=1.0, lng=1.0)
    auto_fit_map.add_object(far_marker)
    auto_fit_map.add_object(Marker(lat=10.0, lng=10.0))
    auto_fit_map.remove_object(far_marker)
    auto_fit_map.send.reset_mock()
    auto_fit_map.add_object(Marker(lat=11.0, lng=11.0))
    auto_fit_map.send.assert_called_once_with({"type": "fit_bounds", "bounds": [[10.0, 10.0], [11.0, 11.0]]})


def test_to_html_embeds_the_same_esm_and_current_state(map_widget):
    map_widget.center = [45.75049, 4.84418]
    map_widget.add_object(Marker(lat=1.0, lng=2.0, info="hi"))
    page = map_widget.to_html(title="A <Test> Title")
    assert page.startswith("<!DOCTYPE html>")
    assert "&lt;Test&gt;" in page  # title is HTML-escaped
    assert map_widget._esm in page
    assert '"center": [45.75049, 4.84418]' in page
    assert '"info": "hi"' in page
    # export default {...} is inert here (nothing imports this module) -- render
    # is called directly, as an ordinary top-level binding in the same script.
    assert 'render({ model, el: document.getElementById("here-map-root") });' in page


def test_to_html_only_includes_our_own_synced_traits(map_widget):
    # Regression test: traits(sync=True) also picks up ipywidgets/anywidget's own
    # base-class synced traits (layout, tabbable, ...) -- not all plain-JSON
    # (layout is a Widget instance) and not read by our JS anyway.
    page = map_widget.to_html()
    assert '"layout"' not in page
    assert '"tabbable"' not in page


def test_to_html_writes_to_filename(map_widget, tmp_path):
    out = tmp_path / "map.html"
    page = map_widget.to_html(filename=out)
    assert out.read_text(encoding="utf-8") == page


def test_to_html_prepends_drive_for_a_relative_filename_in_a_browser_runtime(map_widget, monkeypatch):
    # Regression test: JupyterLite's own file browser reads from /drive, the mount
    # point for its browser-backed contents storage -- not the kernel's plain working
    # directory, which isn't visible there. A relative filename must land under /drive
    # to actually show up.
    monkeypatch.setattr("here_map_widget._view.IS_BROWSER_RUNTIME", True)
    written = {}
    monkeypatch.setattr(
        pathlib.Path, "write_text", lambda self, data, encoding=None: written.update(path=self, data=data)
    )
    map_widget.to_html(filename="here_map_export.html")
    assert written["path"] == pathlib.Path("/drive/here_map_export.html")


def test_to_html_does_not_double_prepend_drive_in_a_browser_runtime(map_widget, monkeypatch):
    # Regression test: a relative filename already starting with "drive" (e.g. a user
    # anticipating the rewrite above) must be anchored as /drive/..., not doubled into
    # /drive/drive/....
    monkeypatch.setattr("here_map_widget._view.IS_BROWSER_RUNTIME", True)
    written = {}
    monkeypatch.setattr(
        pathlib.Path, "write_text", lambda self, data, encoding=None: written.update(path=self, data=data)
    )
    map_widget.to_html(filename="drive/here_map_export.html")
    assert written["path"] == pathlib.Path("/drive/here_map_export.html")


def test_to_html_does_not_prepend_drive_for_an_absolute_filename_in_a_browser_runtime(
    map_widget, monkeypatch, tmp_path
):
    monkeypatch.setattr("here_map_widget._view.IS_BROWSER_RUNTIME", True)
    out = tmp_path / "map.html"
    page = map_widget.to_html(filename=out)
    assert out.read_text(encoding="utf-8") == page


def test_to_html_escapes_closing_script_tags_in_state(map_widget):
    map_widget.add_object(Marker(lat=1.0, lng=2.0, info="</script><script>alert(1)</script>"))
    page = map_widget.to_html()
    assert "</script><script>alert(1)</script>" not in page


def test_to_html_exports_a_heatmap_of_float32_buffers_that_the_page_reads_back(map_widget):
    # Regression test: Heatmap.from_data keeps its points as float32 bytes, which json.dumps refused
    # ("Object of type bytes is not JSON serializable"). The page now gets them as base64 and decodes them.
    np = pytest.importorskip("numpy")
    pd = pytest.importorskip("pandas")
    node = shutil.which("node")
    lat, lng, value = [48.5, 41.4], [7.7, -81.6], [3.0, 1.0]
    map_widget.add_layer(Heatmap.from_data(pd.DataFrame({"lat": lat, "lng": lng, "value": value})))
    page = map_widget.to_html()
    assert '{"$bytes": "' in page
    if node is None:
        pytest.skip("node is not installed")
    start = page.index("const fromJson")
    end = page.index("\n// Never embedded", start)
    script = (
        page[start:end]
        + """
    const binary = state._heatmaps_data[0].heatmap_data;
    const floats = (bytes) => Array.from(new Float32Array(bytes.buffer, bytes.byteOffset, bytes.byteLength / 4));
    console.log(JSON.stringify({ lat: floats(binary.lat), lng: floats(binary.lng), value: floats(binary.value),
      length: binary.length, typed: binary.lat instanceof Uint8Array }));
    """
    )
    result = subprocess.run([node, "-e", script], capture_output=True, text=True, check=True)
    read = json.loads(result.stdout)
    assert read["typed"] is True and read["length"] == 2
    for key, expected in (("lat", lat), ("lng", lng), ("value", value)):
        assert read[key] == np.asarray(expected, dtype=np.float32).tolist()


def test_to_html_never_embeds_the_api_key(map_widget):
    # Regression test: the exported HTML is meant to be saved to a file that could
    # plausibly be published/committed/shared, so it must not carry a credential.
    # The frontend reads it from ?apiKey=... on the page's own URL instead.
    assert map_widget.api_key == "an_api_key"
    page = map_widget.to_html()
    assert "an_api_key" not in page
    assert '"api_key":' not in page  # not present in the embedded state JSON
    assert 'new URLSearchParams(window.location.search).get("apiKey")' in page


def test_to_html_excludes_controls(map_widget):
    # Regression test: a WidgetControl's embedded widget is a live
    # "anywidget:<model_id>" reference, meaningless with no live kernel/widget
    # manager behind an exported static page -- dropped rather than shipped as
    # dead weight that could confuse a reader of the exported HTML.
    map_widget.add_control(WidgetControl(widget=ipywidgets.Button()))
    page = map_widget.to_html()
    assert '"_controls_data":' not in page  # not present in the embedded state JSON


def test_to_html_shim_model_set_dispatches_change_listeners(map_widget):
    # Regression test: the exported page's hand-rolled model shim must fire local
    # "change:<key>" listeners on .set(), matching real anywidget/Backbone semantics --
    # otherwise the "waiting for an API key…" notice's credentials-file upload (which
    # does model.set("api_key", ...)) would never trigger onApiKeyChange/start().
    page = map_widget.to_html()
    assert "for (const callback of listeners[`change:${key}`] || []) callback();" in page


# Tests for Choropleth class


def test_choropleth_converts_geo_data_and_choro_data():
    """Test Choropleth converts geo_data and choro_data to vector params."""
    geo_json_data = {
        "type": "FeatureCollection",
        "features": [
            {"id": "state1", "geometry": {"type": "Point", "coordinates": [0, 0]}, "properties": {}},
            {"id": "state2", "geometry": {"type": "Point", "coordinates": [1, 1]}, "properties": {}},
        ],
    }
    choro_data = {"state1": 10, "state2": 20}
    colormap = {10: "#fff7bc", 20: "#fec44f"}

    choro = Choropleth(geo_json_data, choro_data, colormap, style={"fillOpacity": 0.8})
    geo_data, style, style_by = choro.to_vector_params()

    # Check that choro values are injected into properties
    assert geo_data["features"][0]["properties"]["value"] == 10
    assert geo_data["features"][1]["properties"]["value"] == 20

    # Check style is preserved
    assert style == {"fillOpacity": 0.8}

    # Check style_by has correct structure
    assert "fillColor" in style_by
    assert style_by["fillColor"]["property"] == "value"
    assert len(style_by["fillColor"]["stops"]) == 2


def test_choropleth_with_custom_value_property():
    """Test Choropleth with custom value_property key."""
    geo_json_data = {
        "type": "FeatureCollection",
        "features": [
            {"id": "a", "geometry": {"type": "Point", "coordinates": [0, 0]}, "properties": {}},
        ],
    }
    choro_data = {"a": 5}
    colormap = {5: "#ff0000"}

    choro = Choropleth(geo_json_data, choro_data, colormap, value_property="unemployment")
    geo_data, _, style_by = choro.to_vector_params()

    # Check custom property name
    assert geo_data["features"][0]["properties"]["unemployment"] == 5
    assert style_by["fillColor"]["property"] == "unemployment"


def test_choropleth_with_callable_colormap():
    """Test Choropleth with callable colormap (e.g., Branca-like)."""
    geo_json_data = {
        "type": "FeatureCollection",
        "features": [
            {"id": "x", "geometry": {"type": "Point", "coordinates": [0, 0]}, "properties": {}},
            {"id": "y", "geometry": {"type": "Point", "coordinates": [1, 1]}, "properties": {}},
        ],
    }
    choro_data = {"x": 10, "y": 20}

    def mock_colormap(value):
        return f"#{value:02x}0000"

    choro = Choropleth(geo_json_data, choro_data, mock_colormap)
    _, _, style_by = choro.to_vector_params()

    # Check stops were created from callable colormap
    assert len(style_by["fillColor"]["stops"]) == 2
    assert style_by["fillColor"]["stops"][0][1] == "#0a0000"  # color for value 10
    assert style_by["fillColor"]["stops"][1][1] == "#140000"  # color for value 20


def test_choropleth_does_not_mutate_original_geojson():
    """Test Choropleth.to_vector_params doesn't mutate the original geo_data."""
    geo_json_data = {
        "type": "FeatureCollection",
        "features": [
            {"id": "state1", "geometry": {"type": "Point", "coordinates": [0, 0]}, "properties": {}},
        ],
    }
    choro_data = {"state1": 10}
    colormap = {10: "#ff0000"}

    choro = Choropleth(geo_json_data, choro_data, colormap)
    choro.to_vector_params()

    # Original should be unchanged
    assert "value" not in geo_json_data["features"][0]["properties"]


def test_map_add_layer_with_choropleth():
    """Test Map.add_layer recognizes and handles Choropleth."""
    m = Map(api_key="test_key")
    geo_json_data = {
        "type": "FeatureCollection",
        "features": [
            {
                "id": "state1",
                "geometry": {"type": "Polygon", "coordinates": [[[0, 0], [1, 0], [1, 1], [0, 1], [0, 0]]]},
                "properties": {},
            },
        ],
    }
    choro_data = {"state1": 15}
    colormap = {15: "#ff0000"}

    choro = Choropleth(geo_json_data, choro_data, colormap, style={"fillOpacity": 0.7})
    layer = m.add_layer(choro)

    assert isinstance(layer, Layer)
    # Check that properties were injected
    assert layer.source.data["features"][0]["properties"]["value"] == 15


def test_map_add_layer_with_choropleth_and_overrides():
    """Test Map.add_layer merges user style with Choropleth style."""
    m = Map(api_key="test_key")
    geo_json_data = {
        "type": "FeatureCollection",
        "features": [
            {
                "id": "s1",
                "geometry": {"type": "Polygon", "coordinates": [[[0, 0], [1, 0], [1, 1], [0, 1], [0, 0]]]},
                "properties": {},
            },
        ],
    }
    choro_data = {"s1": 10}
    colormap = {10: "#ff0000"}

    choro = Choropleth(geo_json_data, choro_data, colormap, style={"fillOpacity": 0.5})
    # Override with additional style
    layer = m.add_layer(choro, style={"lineWidth": 2})

    # Check that both styles are applied
    assert layer.style["fillOpacity"] == 0.5
    assert layer.style["lineWidth"] == 2


def test_map_add_layer_with_sequence_of_choropleths():
    """Test Map.add_layer handles a sequence of Choropleth objects."""
    m = Map(api_key="test_key")
    geo_json_data = {
        "type": "FeatureCollection",
        "features": [
            {"id": "s1", "geometry": {"type": "Point", "coordinates": [0, 0]}, "properties": {}},
        ],
    }

    choro1 = Choropleth(geo_json_data, {"s1": 10}, {10: "#ff0000"})
    choro2 = Choropleth(geo_json_data, {"s1": 20}, {20: "#00ff00"})

    layers = m.add_layer([choro1, choro2])

    assert len(layers) == 2
    assert all(isinstance(layer, Layer) for layer in layers)


def test_map_add_layer_preserves_error_handling_for_unrelated_types():
    """Test Map.add_layer still rejects invalid types."""
    m = Map(api_key="test_key")

    # Test that MapObject is still rejected
    circle = Circle(center=(0, 0))
    with pytest.raises(TypeError, match="add_layer does not accept Circle"):
        m.add_layer(circle)

    # Test that invalid sequences are still rejected
    with pytest.raises(TypeError, match="homogeneous sequence"):
        m.add_layer([Choropleth({}, {}, {}), "not_a_geo_object"])

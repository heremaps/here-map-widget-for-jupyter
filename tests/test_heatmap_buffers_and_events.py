###############################################################################
#
# Copyright (c) 2026 HERE Europe B.V.
#
# SPDX-License-Identifier: MIT
# License-Filename: LICENSE
#
###############################################################################

"""``Heatmap.from_data`` turns columns into float32 buffers, and ``Map`` routes each frontend event to its handlers."""

from unittest.mock import MagicMock

import numpy as np
import pandas as pd
import polars as pl
import pytest

from here_map_widget import Heatmap, Map, Marker


def floats(raw: bytes) -> list[float]:
    return np.frombuffer(raw, dtype="<f4").tolist()


@pytest.mark.parametrize(
    "make",
    [
        lambda d: pd.DataFrame(d),
        lambda d: pl.DataFrame(d),
        lambda d: pl.DataFrame(d).lazy(),
        lambda d: {name: np.asarray(values) for name, values in d.items()},
    ],
    ids=["pandas", "polars", "polars-lazy", "dict-of-arrays"],
)
def test_columns_become_little_endian_float32_buffers_with_the_bounds_of_the_finite_points(make):
    heatmap = Heatmap.from_data(make({"lat": [1.0, 3.0, np.nan], "lng": [2.0, 6.0, 9.0], "value": [5.0, 6.0, 7.0]}))
    data = heatmap.heatmap_data
    assert data["encoding"] == "float32-le" and data["length"] == 3
    assert floats(data["lat"])[:2] == [1.0, 3.0] and np.isnan(floats(data["lat"])[2])
    assert floats(data["lng"]) == [2.0, 6.0, 9.0]
    assert floats(data["value"]) == [5.0, 6.0, 7.0]
    assert heatmap.bounds == (1.0, 2.0, 3.0, 6.0)


@pytest.mark.parametrize(
    "make",
    [
        lambda d: pd.DataFrame(d),
        lambda d: pl.DataFrame(d),
        lambda d: pl.DataFrame(d).lazy(),
        lambda d: {name: np.asarray(values) for name, values in d.items()},
    ],
    ids=["pandas", "polars", "polars-lazy", "dict-of-arrays"],
)
def test_value_defaults_to_one_without_a_value_column(make):
    without_value = Heatmap.from_data(make({"lat": [1.0, 2.0], "lng": [3.0, 4.0]}))
    assert floats(without_value.heatmap_data["value"]) == [1.0, 1.0]


@pytest.mark.parametrize(
    "make",
    [lambda d: pd.DataFrame(d), lambda d: pl.DataFrame(d), lambda d: pl.DataFrame(d).lazy()],
    ids=["pandas", "polars", "polars-lazy"],
)
def test_a_frame_without_lng_is_refused_with_a_message(make):
    with pytest.raises(TypeError, match="must provide 'lat' and 'lng' columns"):
        Heatmap.from_data(make({"lat": [1.0]}))


def test_no_finite_point_means_no_bounds():
    nowhere = Heatmap.from_data(pd.DataFrame({"lat": [np.nan], "lng": [np.nan]}))
    assert nowhere.bounds is None
    empty = Heatmap.from_data(pd.DataFrame({"lat": [], "lng": []}))
    assert empty.heatmap_data["length"] == 0 and empty.bounds is None


@pytest.mark.parametrize(
    "data, error, message",
    [
        (pd.DataFrame({"lat": [1.0]}), TypeError, "must provide 'lat' and 'lng' columns"),
        (42, TypeError, "must provide 'lat' and 'lng' columns"),
        ({"lat": np.zeros((2, 2)), "lng": np.zeros((2, 2))}, ValueError, "one-dimensional"),
        ({"lat": np.zeros(2), "lng": np.zeros(3)}, ValueError, "the same number of values"),
        ({"lat": np.zeros(2), "lng": np.zeros(2), "value": np.zeros((2, 2))}, ValueError, "'value' must be one"),
        ({"lat": np.zeros(2), "lng": np.zeros(2), "value": np.zeros(3)}, ValueError, "must have the same length"),
    ],
)
def test_columns_that_cannot_be_a_heatmap_are_refused_with_a_message(data, error, message):
    with pytest.raises(error, match=message):
        Heatmap.from_data(data)


def test_a_list_of_dicts_and_an_empty_list_stay_plain_points():
    assert Heatmap.from_data([]).data == []
    assert Heatmap.from_data([{"lat": 1.0, "lng": 2.0}]).data == [{"lat": 1.0, "lng": 2.0}]


@pytest.fixture
def widget():
    m = Map(api_key="a-key")
    m.send = MagicMock()
    return m


def test_each_frontend_event_goes_to_its_own_handlers_and_nothing_else(widget):
    interactions, actions = [], []
    widget.on_interaction(lambda **kw: interactions.append(kw))
    widget.on_context_menu_action(lambda **kw: actions.append(kw))
    marker = Marker(lat=1.0, lng=2.0)
    widget.add_object(marker)

    for content in (None, "text", {"no": "type"}):
        widget._handle_frontend_event(widget, content, [])
    assert interactions == [] and actions == []

    widget._handle_frontend_event(widget, {"type": "_ready"}, [])
    assert widget._rendered is True and interactions == []

    widget._handle_frontend_event(widget, {"type": "marker_dragend", "id": id(marker), "lat": 5.0, "lng": 6.0}, [])
    assert (marker.lat, marker.lng) == (5.0, 6.0)
    assert interactions == [{"type": "dragend", "coordinates": [5.0, 6.0]}]

    widget._handle_frontend_event(widget, {"type": "contextmenu_action", "action_id": 7}, [])
    assert actions == []
    widget._handle_frontend_event(
        widget, {"type": "contextmenu_action", "action_id": "go", "target": {"kind": "map"}, "coordinates": [1, 2]}, []
    )
    assert actions == [{"action_id": "go", "target": {"kind": "map"}, "coordinates": [1, 2], "label": None}]

    widget._handle_frontend_event(widget, {"type": "click", "coordinates": [3, 4]}, [])
    assert interactions[-1] == {"type": "click", "coordinates": [3, 4]}
    assert len(actions) == 1


def test_without_numpy_from_data_says_it_needs_numpy(monkeypatch):
    import here_map_widget.heatmap as heatmap_module

    pd = pytest.importorskip("pandas")
    monkeypatch.setattr(heatmap_module, "HAS_NUMPY", False)
    with pytest.raises(ImportError, match="needs numpy"):
        Heatmap.from_data(pd.DataFrame({"lat": [1.0], "lng": [2.0]}))


def test_a_dragged_marker_moves_in_one_change_so_no_observer_sees_half_a_position():
    widget = Map(api_key="a-key")
    marker = Marker(lat=1.0, lng=2.0)
    widget.add_object(marker)
    seen = []
    marker.observe(lambda change: seen.append((marker.lat, marker.lng)), names=["lat", "lng"])
    widget._handle_frontend_event(widget, {"type": "marker_dragend", "id": id(marker), "lat": 5.0, "lng": 6.0}, [])
    assert set(seen) == {(5.0, 6.0)}  # never (5.0, 2.0)

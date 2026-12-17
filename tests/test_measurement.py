###############################################################################
#
# Copyright (c) 2026 HERE Europe B.V.
#
# SPDX-License-Identifier: MIT
# License-Filename: LICENSE
#
###############################################################################

import pytest

from here_map_widget import Map, MeasurementWorkflow


@pytest.fixture
def map_widget():
    return Map(api_key="an_api_key")


def test_measurement_attach_adds_path_and_control(map_widget):
    workflow = MeasurementWorkflow(map_widget)
    workflow.attach()
    assert len(map_widget._polylines_data) == 1
    assert len(map_widget._controls_data) == 1


def test_measurement_click_adds_draggable_marker_and_distance_updates(map_widget):
    workflow = MeasurementWorkflow(map_widget)
    workflow.attach()
    map_widget._handle_frontend_event(map_widget, {"type": "click", "coordinates": [48.58, 7.75]}, [])
    map_widget._handle_frontend_event(map_widget, {"type": "click", "coordinates": [48.59, 7.76]}, [])
    assert len(map_widget._markers_data) == 2
    assert all(item["draggable"] is True for item in map_widget._markers_data)
    assert workflow.distance_m > 0
    assert "Distance:" in workflow.readout.value


def test_measurement_dragend_recomputes_distance_from_marker_positions(map_widget):
    workflow = MeasurementWorkflow(map_widget)
    workflow.attach()
    map_widget._handle_frontend_event(map_widget, {"type": "click", "coordinates": [48.58, 7.75]}, [])
    map_widget._handle_frontend_event(map_widget, {"type": "click", "coordinates": [48.59, 7.76]}, [])
    previous = workflow.distance_m
    marker_id = map_widget._markers_data[1]["id"]
    map_widget._handle_frontend_event(
        map_widget, {"type": "marker_dragend", "id": marker_id, "lat": 49.0, "lng": 8.0}, []
    )
    assert workflow.distance_m != previous


def test_measurement_clear_resets_objects_and_readout(map_widget):
    workflow = MeasurementWorkflow(map_widget)
    workflow.attach()
    map_widget._handle_frontend_event(map_widget, {"type": "click", "coordinates": [48.58, 7.75]}, [])
    workflow.clear()
    assert map_widget._markers_data == []
    assert map_widget._polylines_data[0]["points"] == []
    assert workflow.distance_m == 0
    assert workflow.readout.value == "<b>Distance:</b> 0 m"


def test_measurement_detach_unhooks_interaction_and_removes_ui(map_widget):
    workflow = MeasurementWorkflow(map_widget)
    workflow.attach()
    workflow.detach()
    assert map_widget._polylines_data == []
    assert map_widget._controls_data == []
    map_widget._handle_frontend_event(map_widget, {"type": "click", "coordinates": [48.58, 7.75]}, [])
    assert map_widget._markers_data == []


def test_measurement_can_render_external_ui_instead_of_widget_control(map_widget):
    workflow = MeasurementWorkflow(map_widget, embed_ui=False)
    workflow.attach()
    assert map_widget._controls_data == []
    assert workflow.panel is not None

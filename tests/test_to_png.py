###############################################################################
#
# Copyright (c) 2026 HERE Europe B.V.
#
# SPDX-License-Identifier: MIT
# License-Filename: LICENSE
#
###############################################################################

"""``Map.to_png``: Python asks the views for an image and takes the first answer (the capture is in test_js_features)."""

import base64
from unittest.mock import MagicMock

import pytest

from here_map_widget import Map

PNG = b"\x89PNG\r\n\x1a\nnot-a-real-image"


@pytest.fixture
def shown():
    m = Map(api_key="k")
    m.send = MagicMock()
    m._handle_frontend_event(m, {"type": "_ready"}, [])
    return m


def answer(m, request, **fields):
    m._handle_frontend_event(m, {"type": "png", "request": request, **fields}, [])


def test_to_png_needs_a_view_that_has_been_shown():
    with pytest.raises(RuntimeError, match="show the map first"):
        Map(api_key="k").to_png()


def test_to_png_asks_the_views_and_numbers_each_request(shown):
    shown.to_png()
    shown.to_png(controls=True)

    assert [call.args[0] for call in shown.send.call_args_list] == [
        {"type": "to_png", "request": 1, "controls": False},
        {"type": "to_png", "request": 2, "controls": True},
    ]


def test_the_first_answer_is_written_kept_and_passed_on_and_a_second_view_is_ignored(shown, tmp_path):
    received = []
    shown.to_png(tmp_path / "map.png", callback=received.append)

    answer(shown, 1, data=base64.b64encode(PNG).decode())
    answer(shown, 1, data=base64.b64encode(b"from a second view").decode())

    assert (tmp_path / "map.png").read_bytes() == PNG
    assert shown.last_png == PNG
    assert received == [PNG]


def test_a_view_that_cannot_make_the_image_is_reported_as_a_warning(shown, tmp_path):
    shown.to_png(tmp_path / "map.png")

    with pytest.warns(UserWarning, match="tainted"):
        answer(shown, 1, error="The canvas has been tainted by cross-origin data.")

    assert not (tmp_path / "map.png").exists()
    assert shown.last_png is None


def test_an_answer_to_no_request_is_ignored(shown):
    answer(shown, 99, data=base64.b64encode(PNG).decode())

    assert shown.last_png is None


def test_a_relative_filename_goes_under_drive_in_a_browser_runtime(shown, monkeypatch, tmp_path):
    written = {}
    monkeypatch.setattr("here_map_widget._view.IS_BROWSER_RUNTIME", True)
    monkeypatch.setattr(
        "here_map_widget._view.export_path",
        lambda filename, browser: written.setdefault("path", (filename, browser)) and tmp_path / "out.png",
    )
    shown.to_png("map.png")

    answer(shown, 1, data=base64.b64encode(PNG).decode())

    assert written["path"] == ("map.png", True)
    assert (tmp_path / "out.png").read_bytes() == PNG

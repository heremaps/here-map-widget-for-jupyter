###############################################################################
#
# Copyright (c) 2026 HERE Europe B.V.
#
# SPDX-License-Identifier: MIT
# License-Filename: LICENSE
#
###############################################################################

"""The offline network of the browser tests (``tests/browser/offline_network.py``), without a browser.

A fake route stands for Playwright's: it records whether the request was fulfilled, aborted or sent on.
"""

import pytest

from tests.browser import offline_network


class FakeRoute:
    def __init__(self, url):
        self.request = type("Request", (), {"url": url})()
        self.done = None

    def fulfill(self, **kwargs):
        self.done = ("fulfill", kwargs)

    def abort(self):
        self.done = ("abort",)

    def fallback(self):
        self.done = ("fallback",)


class FakeContext:
    def route(self, pattern, handler):
        self.pattern, self.handler = pattern, handler


@pytest.fixture
def offline(tmp_path, monkeypatch):
    monkeypatch.setenv("BROWSER_TEST_MODE", "offline")
    monkeypatch.setenv("HERE_MAP_OFFLINE_CACHE", str(tmp_path))
    context, misses = FakeContext(), []
    offline_network.install(context, misses)
    return context, misses


def run(context, url):
    route = FakeRoute(url)
    context.handler(route)
    return route.done


def test_only_requests_that_leave_the_machine_are_routed():
    assert offline_network.LOCAL.match("https://js.api.here.com/v3/3.2/mapsjs-core.js")
    assert not offline_network.LOCAL.match("http://127.0.0.1:8888/lab")
    assert not offline_network.LOCAL.match("http://localhost:8888/lab")


def test_the_cache_key_ignores_the_api_key():
    with_key = offline_network._key("https://js.api.here.com/a.json?apiKey=secret&b=1")
    assert with_key == offline_network._key("https://js.api.here.com/a.json?b=1")


def test_a_recorded_sdk_file_is_served_and_its_metadata_keeps_no_key(offline, tmp_path):
    context, misses = offline
    url = "https://js.api.here.com/v3/3.2/mapsjs-core.js?apiKey=secret"
    offline_network._save(url, 200, {"content-type": "text/javascript"}, b"// core")

    assert run(context, url) == ("fulfill", {"status": 200, "content_type": "text/javascript", "body": b"// core"})
    assert misses == []
    assert "secret" not in "".join(p.read_text() for p in tmp_path.glob("*.json"))


def test_a_recorded_download_of_a_notebook_is_served_too(offline):
    context, misses = offline
    url = "https://raw.githubusercontent.com/org/repo/style.json"
    offline_network._save(url, 200, {"content-type": "application/json"}, b"{}")

    assert run(context, url) == ("fulfill", {"status": 200, "content_type": "application/json", "body": b"{}"})
    assert misses == []


def test_map_tiles_are_empty(offline):
    context, misses = offline
    vector = run(context, "https://vector.hereapi.com/v2/vectortiles/base/mc/15/1/2/omv?apikey=k")
    raster = run(context, "https://maps.hereapi.com/v3/base/mc/15/1/2/png8?style=satellite.day&apiKey=k")

    assert vector == ("fulfill", {"status": 200, "content_type": "application/x-protobuf", "body": b""})
    assert raster == ("fulfill", {"status": 200, "content_type": "image/png", "body": offline_network.EMPTY_PNG})
    assert misses == []


def test_an_unrecorded_icon_sheet_of_the_style_is_a_404_not_a_miss(offline):
    context, misses = offline
    url = "https://js.api.here.com/v3/3.2.13.0/styles/harp/oslo/assets/tmc/hybrid.png"

    assert run(context, url) == ("fulfill", {"status": 404, "body": b""})
    assert misses == []


def test_a_raster_tile_of_another_provider_is_empty_too(offline):
    context, misses = offline
    for url in ("https://tile.openstreetmap.org/13/4399/2685.png", "https://a.tile.example.org/5/1/2@2x.jpg"):
        assert run(context, url) == (
            "fulfill",
            {"status": 200, "content_type": "image/png", "body": offline_network.EMPTY_PNG},
        )
    assert misses == []


def test_anything_else_is_aborted_and_listed_without_its_key(offline):
    context, misses = offline

    assert run(context, "https://js.api.here.com/v3/3.2/not-recorded.js") == ("abort",)
    assert run(context, "https://example.org/data.json?apiKey=secret") == ("abort",)
    assert misses == ["https://js.api.here.com/v3/3.2/not-recorded.js", "https://example.org/data.json?apiKey=***"]


class FakeResponse:
    def __init__(self, status, body, content_type="text/css"):
        self.status, self._body, self.headers = status, body, {"content-type": content_type}

    def body(self):
        return self._body


def test_a_304_does_not_replace_what_was_recorded(tmp_path, monkeypatch):
    # The page asks for the SDK stylesheet, then the shadow root of a marimo widget asks for it again and the browser
    # gets a 304: kept, it replaced the stylesheet with an empty body, and offline the controls had no style.
    monkeypatch.setenv("BROWSER_TEST_MODE", "record")
    monkeypatch.setenv("HERE_MAP_OFFLINE_CACHE", str(tmp_path))
    context = FakeContext()
    offline_network.install(context, [])
    url = "https://js.api.here.com/v3/3.2/mapsjs-ui.css"
    for response in (FakeResponse(200, b".H_btn{}"), FakeResponse(304, b"")):
        route = FakeRoute(url)
        route.request.method = "GET"
        route.fetch = lambda response=response: response
        context.handler(route)
        assert route.done == ("fulfill", {"response": response, "body": response.body()})

    assert offline_network._cached(url) == (
        {"path": "/v3/3.2/mapsjs-ui.css", "status": 200, "content_type": "text/css"},
        b".H_btn{}",
    )


def test_no_route_is_installed_online(monkeypatch):
    monkeypatch.delenv("BROWSER_TEST_MODE", raising=False)
    context = FakeContext()
    offline_network.install(context, [])
    assert not hasattr(context, "handler")

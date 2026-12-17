###############################################################################
#
# Copyright (c) 2026 HERE Europe B.V.
#
# SPDX-License-Identifier: MIT
# License-Filename: LICENSE
#
###############################################################################

"""The network of a browser test page, by ``BROWSER_TEST_MODE``.

- ``record``: the page uses the network, and every GET it sends outside ``127.0.0.1`` but to the HERE tile hosts is
  saved in the cache directory: the HERE SDK files and style assets from ``js.api.here.com``, and whatever a test
  notebook downloads (a style JSON, a badge image).
- ``offline``: nothing leaves the machine. HERE map tiles are empty, recorded requests come from the cache, and any
  other request outside ``127.0.0.1`` is aborted and listed, so that the test fails with the URLs it tried.
  A test adds its own ``page.route`` handlers on top (for ``*.example.test`` hosts, say): Playwright runs the handler
  registered last first.

The cache holds HERE files: it stays out of the repository, in ``HERE_MAP_OFFLINE_CACHE`` or
``~/.cache/here-map-widget/offline``. Recorded paths keep no ``apiKey``.
"""

import hashlib
import json
import os
import re
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlparse

SDK_HOST = "js.api.here.com"
STYLE_ASSET = re.compile(r"/styles/harp/[^/]+/assets/")
TILE_HOSTS = ("vector.hereapi.com", "maps.hereapi.com")
# A raster tile of any other provider (OpenStreetMap, OpenTopoMap, ... as `Map.basemap` or a `TileLayer`): /z/x/y.png.
XYZ_TILE = re.compile(r"/\d+/\d+/\d+(@2x)?\.(png|jpe?g|webp)$")
LOCAL = re.compile(r"^https?://(?!(127\.0\.0\.1|localhost)[:/])")


def mode() -> str:
    return os.environ.get("BROWSER_TEST_MODE", "")


def cache_dir() -> Path:
    return Path(os.environ.get("HERE_MAP_OFFLINE_CACHE", Path.home() / ".cache" / "here-map-widget" / "offline"))


def _key(url: str) -> str:
    """The cache file name of a URL: its path and its query without the API key."""
    parts = urlparse(url)
    query = urlencode(sorted((k, v) for k, v in parse_qsl(parts.query) if k.lower() != "apikey"))
    return hashlib.sha256(f"{parts.path}?{query}".encode()).hexdigest()


def _save(url: str, status: int, headers: dict, body: bytes) -> None:
    directory = cache_dir()
    directory.mkdir(parents=True, exist_ok=True)
    name = _key(url)
    (directory / f"{name}.body").write_bytes(body)
    meta = {"path": urlparse(url).path, "status": status, "content_type": headers.get("content-type", "")}
    (directory / f"{name}.json").write_text(json.dumps(meta), encoding="utf-8")


def _cached(url: str) -> tuple[dict, bytes] | None:
    name = cache_dir() / _key(url)
    if not (name.with_suffix(".json").exists() and name.with_suffix(".body").exists()):
        return None
    return json.loads(name.with_suffix(".json").read_text(encoding="utf-8")), name.with_suffix(".body").read_bytes()


# A 1 x 1 transparent PNG, for raster tiles.
EMPTY_PNG = bytes.fromhex(
    "89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c489"
    "0000000b49444154789c6360000200000500017a5eab3f0000000049454e44ae426082"
)


def _is_tile(url: str) -> bool:
    parts = urlparse(url)
    return parts.hostname in TILE_HOSTS or bool(XYZ_TILE.search(parts.path))


def _empty_tile(route) -> None:
    if "/vectortiles/" in urlparse(route.request.url).path:
        route.fulfill(status=200, content_type="application/x-protobuf", body=b"")  # an empty vector tile
    else:
        route.fulfill(status=200, content_type="image/png", body=EMPTY_PNG)


def install(context, misses: list[str]) -> None:
    """Sets the network of ``context`` for the current mode; ``misses`` gets the URLs an offline test could not get."""
    if mode() == "record":
        from playwright.sync_api import Error as PlaywrightError  # here: the unit tests of this module need no browser

        def record(route):
            if _is_tile(route.request.url) or route.request.method != "GET":
                route.fallback()
                return
            try:
                response = route.fetch()
                body = response.body()
            except PlaywrightError:  # the page closed while the request was in flight: nothing to save
                return
            # A 404 is replayed as a 404. A 304 is not kept: it answers a request the browser sent again with the copy
            # it already has (the SDK stylesheet, asked for by the page and then by the shadow root of a marimo
            # widget), has no body, and would replace the file that was recorded first.
            if response.status != 304:
                _save(route.request.url, response.status, response.headers, body)
            route.fulfill(response=response, body=body)

        context.route(LOCAL, record)
        return
    if mode() != "offline":
        return

    def serve(route):
        url = route.request.url
        host = urlparse(url).hostname
        if _is_tile(url):
            _empty_tile(route)
        elif hit := _cached(url):
            meta, body = hit
            route.fulfill(status=meta["status"], content_type=meta["content_type"], body=body)
        elif host == SDK_HOST and STYLE_ASSET.search(urlparse(url).path):
            # An icon sheet the style asks for only in some runs (the traffic icons of the hybrid overlay, asked for
            # offline but not in the record runs): the map draws without it, as with any missing sprite.
            route.fulfill(status=404, body=b"")
        else:
            misses.append(re.sub(r"apiKey=[^&]+", "apiKey=***", url))
            route.abort()

    context.route(LOCAL, serve)

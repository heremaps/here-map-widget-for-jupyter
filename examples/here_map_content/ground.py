###############################################################################
#
# Copyright (c) 2026 HERE Europe B.V.
#
# SPDX-License-Identifier: MIT
# License-Filename: LICENSE
#
###############################################################################

"""The height of the ground at given points, from the ``dem`` style of the HERE Raster Tile API, for the
notebooks of this folder.

A ``dem`` tile is a 256 x 256 RGBA PNG whose color encodes a height in meters:
``-10000 + (R * 256 * 256 + G * 256 + B) * 0.1``, above the geoid. The tiles stop at zoom 14 (about 10 m per pixel).
They are read with the standard library (``zlib``), so no image package is needed, and with the API key of the
credentials file (``here.api.key``).

HERE documentation (public pages):

- Raster Tile API styles: https://docs.here.com/map-rendering/docs/styles-raster-tile-api
- Terrain from the ``dem`` style: https://docs.here.com/map-rendering/docs/example-dem

Every host this module calls or links to is a public HERE domain. Keep it that way: this file goes to the public
GitHub copy, and ``tests/test_here_map_content_hosts.py`` fails on any other host.
"""

from __future__ import annotations

import math
import struct
import zlib

from here_map_widget.auth import Credentials
from here_map_widget.http import HTTPSession

TILES = "https://maps.hereapi.com/v3/base/mc/{z}/{x}/{y}/png?size=256&style=dem&apiKey={key}"
DEM_ZOOM = 14
SIZE = 256


def _tile_pixel(lat: float, lng: float, zoom: int) -> tuple[int, int, int, int]:
    """The tile column and row of a point at ``zoom``, and its pixel in that tile (Web Mercator)."""
    n = 2**zoom
    x = (lng + 180) / 360 * n
    y = (1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * n
    column, row = int(x), int(y)
    return column, row, min(SIZE - 1, int((x - column) * SIZE)), min(SIZE - 1, int((y - row) * SIZE))


def _unfilter(rows: bytes, width: int, height: int, channels: int) -> list[bytearray]:
    """The pixel rows of non-interlaced 8-bit PNG data, with the five PNG filters undone."""
    stride, out, previous = width * channels, [], bytearray(width * channels)
    for r in range(height):
        start = r * (stride + 1)
        kind, line = rows[start], bytearray(rows[start + 1 : start + 1 + stride])
        for i in range(stride):
            left = line[i - channels] if i >= channels else 0
            up = previous[i]
            corner = previous[i - channels] if i >= channels else 0
            if kind == 1:
                line[i] = (line[i] + left) & 0xFF
            elif kind == 2:
                line[i] = (line[i] + up) & 0xFF
            elif kind == 3:
                line[i] = (line[i] + (left + up) // 2) & 0xFF
            elif kind == 4:
                guess = left + up - corner
                near = min((abs(guess - left), 0, left), (abs(guess - up), 1, up), (abs(guess - corner), 2, corner))
                line[i] = (line[i] + near[2]) & 0xFF
        out.append(line)
        previous = line
    return out


def decode_dem(png: bytes) -> list[list[float]]:
    """The heights of a ``dem`` tile, row by row, in meters."""
    if png[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("not a PNG")
    position, data, header = 8, b"", None
    while position < len(png):
        length, kind = struct.unpack(">I4s", png[position : position + 8])
        chunk = png[position + 8 : position + 8 + length]
        if kind == b"IHDR":
            header = struct.unpack(">IIBBBBB", chunk)
        elif kind == b"IDAT":
            data += chunk
        position += 12 + length
    width, height, depth, color, _, _, interlace = header
    if depth != 8 or color not in (2, 6) or interlace:
        raise ValueError(f"unsupported PNG: depth {depth}, color type {color}, interlace {interlace}")
    channels = 4 if color == 6 else 3
    rows = _unfilter(zlib.decompress(data), width, height, channels)
    return [
        [-10000 + (row[i] * 65536 + row[i + 1] * 256 + row[i + 2]) * 0.1 for i in range(0, width * channels, channels)]
        for row in rows
    ]


async def ground(points: list[tuple[float, float]], api_key: str | None = None, zoom: int = DEM_ZOOM) -> list[float]:
    """The height of the ground, in meters above the geoid, at each ``(lat, lng)`` of ``points``.

    Each tile is fetched once. The height is the one of the tile pixel the point falls in.
    """
    key = api_key or Credentials().api_key
    if not key:
        raise RuntimeError("No API key: the credentials file needs here.api.key, for the dem tiles")
    cells = [_tile_pixel(lat, lng, zoom) for lat, lng in points]
    tiles: dict[tuple[int, int], list[list[float]]] = {}
    async with HTTPSession() as session:
        for column, row in {(c[0], c[1]) for c in cells}:
            async with session.get(TILES.format(z=zoom, x=column, y=row, key=key)) as response:
                response.raise_for_status()
                tiles[column, row] = decode_dem(await response.read())
    return [tiles[column, row][py][px] for column, row, px, py in cells]


def _center(feature: dict) -> tuple[float, float]:
    ring = feature["geometry"]["coordinates"][0]
    return sum(p[1] for p in ring) / len(ring), sum(p[0] for p in ring) / len(ring)


async def on_terrain(sections: dict, ribbons: dict | None = None, api_key: str | None = None) -> dict:
    """Puts the ``buildings`` and ``roads(exaggeration=1)`` of one box on the ground of the ``dem`` tiles, for a map
    without terrain: the ``base`` of every feature becomes its height above the lowest ground of the box.

    - A building section stands on the ground at its center, plus the ``base`` it had (on top of a section below it).
      Its ``ground`` property is that ground, above the lowest ground of the box.
    - A road ribbon keeps its catalog elevation, moved by the median difference between the road elevations and the
      ground under them. The catalog's heights look like heights above the ellipsoid, the ``dem`` ones are above the
      geoid; the median is a calibration, not a geoid model. A ribbon below the lowest ground (an underpass) is put at 0.
      ``ribbons`` is optional: without it, only the buildings are moved.

    Changes the features in place and returns ``{"lowest": m, "offset": m}``: the lowest ground and the median offset.
    """
    houses, roads = sections["features"], (ribbons or {"features": []})["features"]
    heights = await ground([_center(f) for f in houses + roads], api_key)
    under_houses, under_roads = heights[: len(houses)], heights[len(houses) :]
    lowest = min(heights)
    gaps = sorted(f["properties"]["elevation"] - h for f, h in zip(roads, under_roads))
    offset = gaps[len(gaps) // 2] if gaps else 0.0
    for feature, height in zip(houses, under_houses):
        feature["properties"]["ground"] = round(height - lowest, 1)
        feature["properties"]["base"] = round(feature["properties"]["base"] + height - lowest, 1)
    lowest_road = min((f["properties"]["elevation"] for f in roads), default=0.0)
    for feature in roads:
        lifted = feature["properties"]["base"] + lowest_road - offset - lowest
        feature["properties"]["base"] = round(max(0.0, lifted), 1)
    return {"lowest": lowest, "offset": offset}

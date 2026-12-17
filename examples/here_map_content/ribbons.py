###############################################################################
#
# Copyright (c) 2026 HERE Europe B.V.
#
# SPDX-License-Identifier: MIT
# License-Filename: LICENSE
#
###############################################################################

"""The roads of HERE Map Content (layers ``topology-geometry``, ``adas-attributes`` and ``topology-attributes`` of
``rib-2``) as ribbons that follow their elevation: flat-topped steps for ``Map`` (``roads``), or sloped rings for a 3D
engine (``scene``).
"""

from __future__ import annotations

import itertools
import math

from rib2 import Bbox, HereMapContent, inside, tile_ids
from sections import buildings


async def _road_segments(bbox: Bbox, content: HereMapContent, lanes: int) -> list:
    """The road segments of ``bbox`` that have an elevation at both ends: (points, start elevation, end elevation, lanes)."""
    adas, topology = await content.message_class("adas-attributes"), await content.message_class("topology-geometry")
    attributes_class = await content.message_class("topology-attributes")
    segments = []
    for tile in tile_ids(bbox):
        attributes = await content.partition("adas-attributes", tile, adas)
        geometry = await content.partition("topology-geometry", tile, topology)
        lane_attributes = await content.partition("topology-attributes", tile, attributes_class)
        if attributes is None or geometry is None:
            continue
        lane_count = {}  # segment identifier -> number of lanes, for the segments that have it
        for entry in lane_attributes.physical_lane_count if lane_attributes is not None else []:
            for index in entry.segment_anchor_index:
                for ref in lane_attributes.segment_anchor[index].oriented_segment_ref:
                    lane_count[ref.segment_ref.identifier] = entry.lane_count
        junction = {}
        for entry in attributes.elevation:
            for index in entry.node_anchor_index:
                junction[attributes.node_anchor[index].node_ref.identifier] = entry.signed_elevation / 100
        for segment in geometry.segment:
            start, end = segment.start_node_ref.identifier, segment.end_node_ref.identifier
            points = [(p.longitude, p.latitude) for p in segment.geometry.point]
            if len(points) > 1 and start in junction and end in junction and any(inside(p, bbox) for p in points):
                segments.append((points, junction[start], junction[end], lane_count.get(segment.identifier, lanes)))
    return segments


def _profile(points, start, end, spacing):
    """A segment in meters, with a point at least every ``spacing`` m, and its elevation at each point.

    Returns the points as (x, y) in meters, the meters per degree of longitude, and the elevations: linear in the
    distance along the segment, between ``start`` and ``end``.
    """
    scale = math.cos(math.radians(points[0][1])) * 111320
    xy = [(x * scale, y * 110540) for x, y in points]
    xy = [
        (a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n)
        for a, b in itertools.pairwise(xy)
        for n in [max(1, math.ceil(math.dist(a, b) / spacing))]
        for k in range(n)
    ] + [xy[-1]]
    along = [0.0]
    for a, b in itertools.pairwise(xy):
        along.append(along[-1] + math.dist(a, b))
    return xy, scale, [start + (end - start) * d / (along[-1] or 1.0) for d in along]


def _sides(xy, i, width):
    """The left and the right edge of a ribbon of ``width`` m at point ``i`` of ``xy``."""
    (x0, y0), (x1, y1) = xy[max(i - 1, 0)], xy[min(i + 1, len(xy) - 1)]
    length = math.hypot(x1 - x0, y1 - y0) or 1.0
    dx, dy = -(y1 - y0) / length * width / 2, (x1 - x0) / length * width / 2
    return (xy[i][0] + dx, xy[i][1] + dy), (xy[i][0] - dx, xy[i][1] - dy)


async def roads(
    bbox: Bbox,
    content: HereMapContent | None = None,
    *,
    lane_width: float = 3.0,
    lanes: int = 2,
    step: float = 0.2,
    spacing: float = 10.0,
    exaggeration: float = 10.0,
    thickness: float = 2.0,
) -> dict:
    """The roads of ``bbox`` as a GeoJSON FeatureCollection of ribbons that follow the elevation of the road.

    Layers read: ``topology-geometry`` (the road segments), ``adas-attributes`` (an elevation, in cm, for each junction)
    and ``topology-attributes`` (the number of lanes of some segments).

    - Elevation: interpolated along a segment between its two junctions. A segment is cut into pieces of at most
      ``spacing`` m, and the pieces in the same ``step`` (m) of elevation make one ribbon, ``thickness`` m thick. A
      ribbon reaches down to the lowest of its neighbors on the segment, so that a step is a wall, not a gap.
    - Width: the number of lanes of the segment times ``lane_width`` (m). A segment with no lane count gets ``lanes``.
      ``lane_width`` and ``lanes`` are assumptions, not read from the catalog: the ``administrative-place-profiles``
      layer has an ``average_lane_width_non_mtrw`` per country (3.0 m for France).

    Each feature has ``elevation`` (m), ``base`` (``(elevation - lowest) * exaggeration``, so that a few meters of
    relief show) and ``height`` (the thickness, plus the wall down to ``base``). Segments with no elevation at one end
    are left out.
    """
    segments = await _road_segments(bbox, content or HereMapContent(), lanes)
    lowest = min((min(a, b) for _, a, b, _ in segments), default=0.0)
    features = []
    for points, start, end, count in segments:
        width = max(count, 1) * lane_width
        xy, scale, elevation = _profile(points, start, end, spacing)
        points = [(x / scale, y / 110540) for x, y in xy]
        level = [round(e / step) for e in elevation]
        runs, first = [], 0  # (first point, last point): consecutive points in the same band share a ribbon
        while first < len(points) - 1:
            last = first + 1
            while last < len(points) - 1 and level[last] == level[first]:
                last += 1
            runs.append((first, last))
            first = last
        tops = [level[a] * step for a, _ in runs]
        for n, (first, last) in enumerate(runs):
            left, right = zip(*(_sides(xy, i, width) for i in range(first, last + 1)))
            ring = [[x / scale, y / 110540] for x, y in (*left, *right[::-1])]
            # A ribbon reaches down to the lowest of its neighbors on the segment, so that a step is a wall, not a gap.
            bottom = min(tops[max(n - 1, 0) : n + 2])
            features.append(
                {
                    "type": "Feature",
                    "geometry": {"type": "Polygon", "coordinates": [ring + [ring[0]]]},
                    "properties": {
                        "elevation": round(tops[n], 1),
                        "height": round(thickness + (tops[n] - bottom) * exaggeration, 1),
                        "base": round((bottom - lowest) * exaggeration, 1),
                    },
                }
            )
    return {"type": "FeatureCollection", "features": features}


async def scene(
    bbox: Bbox,
    content: HereMapContent | None = None,
    *,
    lane_width: float = 3.0,
    lanes: int = 2,
    spacing: float = 10.0,
) -> dict:
    """The buildings and the roads of ``bbox`` for a 3D engine that draws sloped surfaces (deck.gl, CesiumJS).

    ``roads`` returns flat-topped ribbons, which is all that the HERE Maps API for JavaScript can draw. Here a road is
    one ribbon per segment, with its own elevation at each vertex, so that it can slope. The width is as in ``roads``.

    - ``roads``: a list of ``{"ring": [[lng, lat, elevation m], ...], "elevation": mean elevation m}``.
    - ``buildings``: the FeatureCollection of ``buildings``. A section stands on the ground plus its ``base``, and the
      catalog has no terrain: the ground comes from the engine's own terrain.

    The elevations of the roads are as they come from the catalog, which looks like heights above the ellipsoid. A
    terrain model such as the HERE ``dem`` style gives heights above the geoid, a few tens of meters lower or higher.
    """
    content = content or HereMapContent()
    ribbons = []
    for points, start, end, count in await _road_segments(bbox, content, lanes):
        xy, scale, elevation = _profile(points, start, end, spacing)
        left, right = zip(*(_sides(xy, i, max(count, 1) * lane_width) for i in range(len(xy))))
        ring = [[x / scale, y / 110540, z] for (x, y), z in zip((*left, *right[::-1]), (*elevation, *elevation[::-1]))]
        ribbons.append({"ring": ring + [ring[0]], "elevation": round(sum(elevation) / len(elevation), 2)})
    return {"roads": ribbons, "buildings": await buildings(bbox, content)}

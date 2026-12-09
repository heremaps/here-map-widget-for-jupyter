###############################################################################
#
# Copyright (c) 2026 HERE Europe B.V.
#
# SPDX-License-Identifier: MIT
# License-Filename: LICENSE
#
###############################################################################

"""Latitude/longitude arithmetic with no state: the maths behind a Map's auto-fit."""

import math
from collections.abc import Sequence
from typing import TYPE_CHECKING

from .types import LatLng

if TYPE_CHECKING:
    from .objects import Circle

METERS_PER_DEGREE_LAT = 111_320.0

Bounds = tuple[float, float, float, float]  # (min_lat, min_lng, max_lat, max_lng)


def circle_bbox_points(circle: "Circle") -> list[LatLng]:
    """Approximate corner points of a Circle's bounding box, in degrees."""
    lat, lng = circle.center
    dlat = circle.radius / METERS_PER_DEGREE_LAT
    dlng = circle.radius / (METERS_PER_DEGREE_LAT * max(0.01, math.cos(math.radians(lat))))
    return [(lat - dlat, lng - dlng), (lat + dlat, lng + dlng)]


def expand_bounds(bounds: Bounds | None, points: Sequence[LatLng]) -> Bounds | None:
    """``bounds`` grown to include ``points``, never shrunk; ``bounds`` itself when there are no points."""
    if not points:
        return bounds
    lats = [p[0] for p in points]
    lngs = [p[1] for p in points]
    min_lat, min_lng, max_lat, max_lng = min(lats), min(lngs), max(lats), max(lngs)
    if bounds is not None:
        prev_min_lat, prev_min_lng, prev_max_lat, prev_max_lng = bounds
        min_lat, min_lng = min(min_lat, prev_min_lat), min(min_lng, prev_min_lng)
        max_lat, max_lng = max(max_lat, prev_max_lat), max(max_lng, prev_max_lng)
    return (min_lat, min_lng, max_lat, max_lng)

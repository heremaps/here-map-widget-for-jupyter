###############################################################################
#
# Copyright (c) 2026 HERE Europe B.V.
#
# SPDX-License-Identifier: MIT
# License-Filename: LICENSE
#
###############################################################################

"""Trait types of the map objects: lists of ``[lat, lng]`` points, checked on every assignment."""

from collections.abc import Sequence

import traitlets

from .types import LatLng


def lat_lngs(points: Sequence[LatLng]) -> list[list[float]]:
    """``points`` as ``[[lat, lng], ...]`` of floats; a point that is not a pair of numbers is refused."""
    result = []
    for point in points:
        try:
            lat, lng = point
            result.append([float(lat), float(lng)])
        except (TypeError, ValueError) as error:
            raise traitlets.TraitError(f"a point is a (lat, lng) pair of numbers, got {point!r}") from error
    return result


class LatLngs(traitlets.List):
    """A list of ``[lat, lng]`` points, made floats when set. ``counts``, if given, are the numbers of points allowed
    (``(0, 2)`` for the bounds of a rectangle)."""

    def __init__(self, counts: tuple[int, ...] | None = None, **kwargs) -> None:
        self.counts = counts
        super().__init__(default_value=[], **kwargs)

    def validate(self, obj, value):
        points = lat_lngs(super().validate(obj, value))
        if self.counts is not None and len(points) not in self.counts:
            raise traitlets.TraitError(f"{self.name} holds {' or '.join(map(str, self.counts))} points, got {value!r}")
        return points

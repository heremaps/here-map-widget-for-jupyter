###############################################################################
#
# Copyright (c) 2026 HERE Europe B.V.
#
# SPDX-License-Identifier: MIT
# License-Filename: LICENSE
#
###############################################################################

"""The building cross sections of HERE Map Content (layer ``buildings`` of ``rib-2``), as GeoJSON for ``Map``.

A building is a stack of horizontal cross sections: each is a footprint polygon with a height, standing on its parent
sections (or on the ground) plus a ``base_offset``.
"""

from __future__ import annotations

from rib2 import Bbox, HereMapContent, inside, tile_ids


async def buildings(bbox: Bbox, content: HereMapContent | None = None) -> dict:
    """The building cross sections of ``bbox`` as a GeoJSON FeatureCollection.

    Each feature is one cross section: a polygon with ``height`` (its own height, m) and ``base`` (how far above the
    ground it starts, m), ready for ``extrusion="height"`` and ``elevation="base"``, and ``building_height`` (the top
    of the highest section of its building, m), the same for all the sections of a building: a color ramp on it gives
    a building one color, not one per section.
    """
    content = content or HereMapContent()
    partition_class = await content.message_class("buildings")
    features = []
    for tile in tile_ids(bbox):
        partition = await content.partition("buildings", tile, partition_class)
        if partition is not None:
            features += [f for b in partition.building_structure for f in _features(b, bbox)]
    return {"type": "FeatureCollection", "features": features}


def _features(building, bbox: Bbox) -> list[dict]:
    sections = {s.id: s for s in building.horizontal_cross_sections}
    bases: dict[str, float] = {}

    def base(section) -> float:
        if section.id not in bases:
            bases[section.id] = 0.0  # guards against a cycle in the parent links
            below = [base(sections[p]) + sections[p].height for p in section.parent_cross_sections if p in sections]
            bases[section.id] = max(below, default=0.0) + section.base_offset.value
        return bases[section.id]

    features = []
    for section in sections.values():
        polygon = section.geometry.polygon
        outer = [(p.longitude, p.latitude) for p in polygon.exterior_ring.point]
        if not outer or section.height <= 0 or not inside(outer[0], bbox):
            continue
        rings = [outer] + [[(p.longitude, p.latitude) for p in ring.point] for ring in polygon.interior_ring]
        features.append(
            {
                "type": "Feature",
                "geometry": {"type": "Polygon", "coordinates": [[list(p) for p in r] for r in rings]},
                "properties": {"height": round(section.height, 1), "base": round(base(section), 1)},
            }
        )
    top = max((f["properties"]["base"] + f["properties"]["height"] for f in features), default=0.0)
    for feature in features:
        feature["properties"]["building_height"] = round(top, 1)
    return features

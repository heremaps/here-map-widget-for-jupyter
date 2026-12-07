###############################################################################
#
# Copyright (c) 2026 HERE Europe B.V.
#
# SPDX-License-Identifier: MIT
# License-Filename: LICENSE
#
###############################################################################

"""The points auto_fit reads from GeoJSON."""

from here_map_widget.geojson_utils import geojson_latlngs, is_geojson_position


def test_positions_with_an_altitude_count_like_the_others():
    line = {"type": "LineString", "coordinates": [[7.0, 48.0, 140.0], [8.0, 49.0, 150.5]]}
    assert geojson_latlngs(line) == [(48.0, 7.0), (49.0, 8.0)]
    assert is_geojson_position([7.0, 48.0, 140.0])
    assert not is_geojson_position([[7.0, 48.0], [8.0, 49.0]])  # a list of positions is not one

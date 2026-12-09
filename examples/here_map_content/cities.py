###############################################################################
#
# Copyright (c) 2026 HERE Europe B.V.
#
# SPDX-License-Identifier: MIT
# License-Filename: LICENSE
#
###############################################################################

"""The boxes the notebooks of this folder read from HERE Map Content, and the camera each one is seen from.

Each entry is ``(bbox, (lng, lat), zoom, heading, tilt)``: the box as (west, south, east, north), then where the camera
looks, its zoom, and its heading and tilt in degrees.

Izmir looks uphill from its low streets; Porto up a street that climbs between houses; San Francisco from Russian Hill
east, over the Broadway tunnel, toward the bay and Yerba Buena Island; Strasbourg over the Grande Île, which is flat.
"""

CITIES = {
    "izmir": ((27.130, 38.410, 27.150, 38.420), (27.1375, 38.4135), 16.6, 150, 78),
    "porto": ((-8.620, 41.140, -8.600, 41.150), (-8.6102, 41.14582), 18.3, 101, 80),
    "san francisco": ((-122.425, 37.790, -122.405, 37.800), (-122.4170, 37.7976), 17.3, 80, 70),
    "strasbourg": ((7.738, 48.577, 7.758, 48.587), (7.750, 48.5815), 17.2, 20, 60),
}

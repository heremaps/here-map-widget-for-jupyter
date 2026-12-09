###############################################################################
#
# Copyright (c) 2026 HERE Europe B.V.
#
# SPDX-License-Identifier: MIT
# License-Filename: LICENSE
#
###############################################################################

"""The messages a Map and its views send each other over the widget comm, and their fields.

Each message is a dict with a ``type``. ``tests/test_protocol.py`` checks that the Python side and the JS files
(``js/``) send and handle these types and no others. Fields are listed for reading; only those of the Python messages
are checked.
"""

# The kinds of map object a view can add or remove one at a time, after the first render. The others (an IML) are
# synced in full.
INCREMENTAL_KINDS = ("marker", "polyline", "polygon", "rectangle", "circle")


def add_type(kind: str) -> str:
    return f"add_{kind}"


def remove_type(kind: str) -> str:
    return f"remove_{kind}"


FIT_BOUNDS = "fit_bounds"
FLY_TO = "fly_to"
TO_PNG = "to_png"

# Python to the views: the camera commands, a capture of the map, and the one-off add and remove of an object.
TO_FRONTEND: dict[str, tuple[str, ...]] = {
    FIT_BOUNDS: ("bounds",),
    FLY_TO: ("center", "zoom", "speed"),
    TO_PNG: ("request", "controls"),
    **{add_type(kind): ("id", "<the object's traits>") for kind in INCREMENTAL_KINDS},
    **{remove_type(kind): ("id",) for kind in INCREMENTAL_KINDS},
}

READY = "_ready"
VIEW_STARTING = "_view_starting"
MARKER_DRAGEND = "marker_dragend"
CONTEXTMENU_ACTION = "contextmenu_action"
DRAW_CREATED = "draw_created"
DRAW_EDITED = "draw_edited"
DRAW_DELETED = "draw_deleted"
BUBBLE_CLOSED = "bubble_closed"
PNG = "png"

# A view to Python, handled by the Map itself.
INTERNAL: dict[str, tuple[str, ...]] = {
    VIEW_STARTING: (),  # a view is about to publish its first center and zoom: they are not a camera change
    READY: (),
    MARKER_DRAGEND: ("id", "lat", "lng"),
    CONTEXTMENU_ACTION: ("action_id", "label", "target", "coordinates"),
    DRAW_CREATED: ("shape", "points", "<shape fields>"),
    DRAW_EDITED: ("shape", "id", "<edited fields>"),
    DRAW_DELETED: ("shape", "id"),
    BUBBLE_CLOSED: ("id",),
    PNG: ("request", "data", "error"),  # the answer to TO_PNG: the image in base64, or why there is none
}

# A view to Python, passed as they are to the on_interaction callbacks (documented in Map.on_interaction).
INTERACTION: dict[str, tuple[str, ...]] = {
    "click": ("coordinates",),
    "mousedown": ("coordinates", "button"),
    "mouseup": ("coordinates", "button"),
    "pointermove": ("coordinates", "<feature, properties and id over a Layer feature>"),
    "contextmenu": ("coordinates",),
    "longpress": ("coordinates",),
    "viewportchange": ("center", "zoom"),
}

FROM_FRONTEND = {**INTERNAL, **INTERACTION}

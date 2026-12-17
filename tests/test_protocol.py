###############################################################################
#
# Copyright (c) 2026 HERE Europe B.V.
#
# SPDX-License-Identifier: MIT
# License-Filename: LICENSE
#
###############################################################################

"""Python and the JS files send and handle the messages that ``_protocol`` declares, and no others.

The JS side is read as text: the ``type`` of each ``model.send`` and ``emit``/``emitAt`` call, the ``msg.type ===``
checks, and the stores that take one-off ``add_<kind>``/``remove_<kind>`` commands. A message renamed or added on one
side only makes a test here fail.
"""

import re
from pathlib import Path
from unittest.mock import MagicMock

from here_map_widget import Circle, Map, Marker, Polygon, Polyline, Rectangle, _protocol as protocol

JS = Path(__file__).resolve().parents[1] / "src" / "here_map_widget" / "js"


def _js() -> str:
    return "\n".join(path.read_text(encoding="utf-8") for path in sorted(JS.glob("here_map*.*js")))


def test_the_types_the_views_send_are_declared_and_each_declared_type_is_sent():
    js = _js()
    sent = set(re.findall(r'model\.send\(\{\s*type:\s*"([a-z_]+)"', js))
    sent |= set(re.findall(r'\bemit(?:At)?\("([a-z_]+)"', js))
    assert sent == set(protocol.FROM_FRONTEND)


def test_the_types_the_views_handle_are_the_ones_python_sends():
    js = _js()
    handled = set(re.findall(r'msg\.type === "([a-z_]+)"', js))
    assert handled == {protocol.FIT_BOUNDS, protocol.FLY_TO, protocol.TO_PNG}
    # The one-off commands are matched as `add_${name}`/`remove_${name}` over the stores of customMessageHandler.
    assert "msg.type === `add_${name}`" in js and "msg.type === `remove_${name}`" in js
    handler = re.search(r"const INCREMENTAL_STORES = \{(.*?)\};", js, re.DOTALL).group(1)
    shapes = re.search(r"stores: \{([^}]*)\}", js).group(1)
    kinds = re.findall(r"(\w+):", handler) + re.findall(r"(\w+):", shapes)
    assert sorted(kinds) == sorted(protocol.INCREMENTAL_KINDS)


def test_python_handles_every_internal_message_and_passes_the_others_to_on_interaction():
    m = Map(api_key="k")
    assert set(m._frontend_handlers()) == set(protocol.INTERNAL)
    seen = []
    m.on_interaction(lambda **event: seen.append(event["type"]))
    for event_type in protocol.INTERACTION:
        m._handle_frontend_event(m, {"type": event_type, "coordinates": [0.0, 0.0]}, [])
    assert seen == list(protocol.INTERACTION)


def test_python_sends_only_declared_types_with_their_fields():
    m = Map(api_key="k")
    m._rendered = True
    m.send = MagicMock()
    m.fit_bounds([[48.5, 7.7], [48.6, 7.8]])
    m.fly_to((48.58, 7.75), zoom=12)
    m.to_png()
    objects = [
        Marker(lat=48.58, lng=7.75),
        Polyline(points=[(48.58, 7.75), (48.59, 7.76)]),
        Polygon(points=[(48.58, 7.75), (48.59, 7.76), (48.58, 7.77)]),
        Rectangle(bounds=[(48.58, 7.75), (48.59, 7.76)]),
        Circle(center=(48.58, 7.75), radius=100),
    ]
    for obj in objects:
        m.add_object(obj)
        m.remove_object(obj)

    messages = [call.args[0] for call in m.send.call_args_list]
    assert {message["type"] for message in messages} == set(protocol.TO_FRONTEND)
    for message in messages:
        declared = [field for field in protocol.TO_FRONTEND[message["type"]] if not field.startswith("<")]
        assert set(declared) <= set(message) - {"type"}, message["type"]

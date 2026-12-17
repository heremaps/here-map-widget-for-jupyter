###############################################################################
#
# Copyright (c) 2026 HERE Europe B.V.
#
# SPDX-License-Identifier: MIT
# License-Filename: LICENSE
#
###############################################################################


"""Python callbacks for the frontend's interaction and context-menu events."""

from collections.abc import Callable
from typing import TYPE_CHECKING

from . import _protocol as protocol
from .draw import EDITABLE

if TYPE_CHECKING:
    from .draw import DrawControl
    from .map import Map
    from .objects import MapObject, Marker


class EventsFeature:
    """Python callbacks for the frontend's interaction and context-menu events."""

    # What this feature needs from Map. Map declares each of them; tests/test_feature_contracts.py checks
    # that every `self.x` used below is listed here, and that Map really has it.
    _containers: dict
    _context_menu_handlers: "list[Callable[..., None]]"
    _draw_control: "DrawControl | None"
    _interaction_handlers: "list[Callable[..., None]]"
    _markers: "list[Marker]"
    _rendered: bool
    _view_starting: bool
    _sync_unsynced: "Callable[[], None]"  # defined by ObjectsFeature
    add_object: "Callable[..., None]"  # defined by ObjectsFeature
    remove_object: "Callable[..., None]"  # defined by ObjectsFeature
    _on_bubble_closed: "Callable[[dict], None]"  # defined by BubblesFeature
    _on_png: "Callable[[dict], None]"  # defined by ViewFeature

    def on_interaction(self, callback: Callable[..., None], remove: bool = False) -> None:
        """Register a map interaction callback.

        The callback is invoked with keyword arguments ``type`` and, for
        most event types, ``coordinates`` as ``[lat, lng]``:

        - ``"click"``, ``"mousedown"``, ``"mouseup"`` -- a tap/pointer event
          on the map itself. ``"mousedown"`` and ``"mouseup"`` also receive
          ``button``: ``0`` left (or a touch or pen contact), ``1`` middle,
          ``2`` right.
        - ``"contextmenu"`` -- a right press with a mouse, or a long press on
          a touch screen (the SDK's own context menu gesture). Sent whether or
          not :attr:`context_menu` has items.
        - ``"longpress"`` -- the left mouse button held for 650 ms without
          moving more than a few pixels. The click that ends it is not sent.
          Sent whether or not :attr:`long_press_context_menu` has items.
        - ``"pointermove"`` -- hover, i.e. the pointer moving over the map
          without a button pressed. Throttled on the frontend (at most one
          callback per 50 ms) since raw ``pointermove`` fires far more often
          than any callback needs. When the pointer is over a ``Layer``
          feature, the callback also receives its ``feature``, ``properties``,
          and stable ``id``.
        - ``"dragend"`` -- a draggable ``Marker`` was dropped; ``coordinates``
          is where it landed (also already applied to that ``Marker``'s own
          ``lat``/``lng`` traits by the time this fires). Only the final
          position is reported, not every point along the drag -- the continuous
          in-flight syncing conflicts with the "remove all, rebuild all"
          reconciler ``_sync_markers`` uses.
        - ``"viewportchange"`` -- the visible viewport changed (pan/zoom/
          rotate, from user interaction or a programmatic ``fit_bounds``);
          ``center`` (``[lat, lng]``) and ``zoom`` instead of ``coordinates``.
          Equivalent to observing ``center``/``zoom``/``bounds`` directly,
          offered here too for a single callback that handles every
          interaction type uniformly.
        """
        if remove:
            if callback in self._interaction_handlers:
                self._interaction_handlers.remove(callback)
        elif callback not in self._interaction_handlers:
            self._interaction_handlers.append(callback)

    def on_context_menu_action(self, callback: Callable[..., None], remove: bool = False) -> None:
        """Register a callback for a predeclared context-menu item click.

        The callback receives ``action_id``, ``target``, ``coordinates``, and
        ``label`` keyword arguments. Menu items themselves must be declared in
        :attr:`context_menu` before the context menu opens because HERE's SDK
        consumes its ``ContextMenuEvent.items`` synchronously.
        """
        if remove:
            if callback in self._context_menu_handlers:
                self._context_menu_handlers.remove(callback)
        elif callback not in self._context_menu_handlers:
            self._context_menu_handlers.append(callback)

    def _handle_frontend_event(self, _widget: "Map", content: dict | None, _buffers: list) -> None:
        if not isinstance(content, dict) or "type" not in content:
            return
        handle = self._frontend_handlers().get(content["type"], self._on_interaction_event)
        handle(content)

    def _frontend_handlers(self) -> "dict[str, Callable[[dict], None]]":
        """The handler of each message of ``protocol.INTERNAL``; the others go to the on_interaction callbacks."""
        return {
            protocol.VIEW_STARTING: self._on_view_starting,
            protocol.READY: self._on_frontend_ready,
            protocol.MARKER_DRAGEND: self._on_marker_dragend,
            protocol.CONTEXTMENU_ACTION: self._on_context_menu_action,
            protocol.DRAW_CREATED: self._on_draw_created,
            protocol.DRAW_EDITED: self._on_draw_edited,
            protocol.DRAW_DELETED: self._on_draw_deleted,
            protocol.BUBBLE_CLOSED: self._on_bubble_closed,
            protocol.PNG: self._on_png,
        }

    def _on_view_starting(self, _content: dict) -> None:
        # The center and zoom a view publishes while it starts are the ones it got from the last fit_bounds: they are
        # not a camera change that should cancel that fit (a later view fits again). `_ready` ends this.
        self._view_starting = True

    def _on_frontend_ready(self, _content: dict) -> None:
        # Sent once a frontend view has finished its initial full-list reconciler
        # pass, from that point on able to apply the one-off add_<x>/remove_<x>
        # commands incrementally -- not a user-facing interaction event. A view
        # that is shown after one-off commands was built from lists without
        # them: they are synced in full now.
        self._view_starting = False
        self._rendered = True
        self._sync_unsynced()

    def _on_marker_dragend(self, content: dict) -> None:
        # Applies the dropped position to the dragged Marker's own traits (which
        # also triggers _sync_markers, same as any other programmatic lat/lng set)
        # before reporting a plain "dragend" interaction event below -- internal
        # state sync and the public callback surface are two different concerns,
        # both driven by the same frontend message.
        for marker in self._markers:
            if id(marker) == content.get("id"):
                # One change of the position, not two: an observer never sees the new lat with the old lng.
                with marker.hold_trait_notifications():
                    marker.lat = content["lat"]
                    marker.lng = content["lng"]
                break
        for callback in list(self._interaction_handlers):
            callback(type="dragend", coordinates=[content["lat"], content["lng"]])

    def _on_context_menu_action(self, content: dict) -> None:
        action_id = content.get("action_id")
        if not isinstance(action_id, str):
            return
        for callback in list(self._context_menu_handlers):
            callback(
                action_id=action_id,
                target=content.get("target"),
                coordinates=content.get("coordinates"),
                label=content.get("label"),
            )

    def _on_draw_created(self, content: dict) -> None:
        # A shape drawn with the DrawControl: it becomes a map object like any other, then the callbacks are told.
        if self._draw_control is None:
            return
        shape = self._draw_control._shape(content)
        self.add_object(shape)
        self._draw_control._created(shape)

    def _edited_shape(self, content: dict) -> "MapObject | None":
        """The shape on the map that a ``draw_edited`` or ``draw_deleted`` message names, if the toolbar is there."""
        kind = EDITABLE.get(content.get("shape"))
        if self._draw_control is None or kind is None:
            return None
        return next((shape for shape in self._containers[kind] if id(shape) == content.get("id")), None)

    def _on_draw_edited(self, content: dict) -> None:
        shape = self._edited_shape(content)
        if shape is not None:
            self._draw_control._edit(shape, content)
            self._draw_control._notify("edited", shape)

    def _on_draw_deleted(self, content: dict) -> None:
        shape = self._edited_shape(content)
        if shape is not None:
            self.remove_object(shape)
            self._draw_control._notify("deleted", shape)

    def _on_interaction_event(self, content: dict) -> None:
        for callback in list(self._interaction_handlers):
            callback(**content)

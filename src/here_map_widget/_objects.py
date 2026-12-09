###############################################################################
#
# Copyright (c) 2026 HERE Europe B.V.
#
# SPDX-License-Identifier: MIT
# License-Filename: LICENSE
#
###############################################################################


"""Adding, updating and removing the HERE map objects (markers, shapes, groups) of a Map."""

import dataclasses
from collections.abc import Callable, Sequence
from typing import TYPE_CHECKING, Any

from ._serialize import item_dict
from .objects import Group, MapObject
from .types import LatLng

if TYPE_CHECKING:
    from .objects import Marker


@dataclasses.dataclass(frozen=True)
class _Kind:
    """What the map keeps for one type of object: the list it is in, the sync and the traits that push that list to the
    frontend, the one-off commands that add or remove one after the first render (None: the frontend has none, the
    list is synced in full), and the points it is fitted by."""

    container: list
    sync: Callable[[], None]
    traits: tuple[str, ...]
    add_type: str | None
    remove_type: str | None
    points: Callable[[Any], Sequence[LatLng]]


class ObjectsFeature:
    """Adding, updating and removing the HERE map objects (markers, shapes, groups) of a Map."""

    # What this feature needs from Map. Map declares each of them; tests/test_feature_contracts.py checks
    # that every `self.x` used below is listed here, and that Map really has it.
    _MARKER_TRAITS: tuple[str, ...]
    api_key: str
    _containers: dict
    _markers: "list[Marker]"
    _markers_data: list
    _rendered: bool
    _type_info: dict
    _unsynced: set
    send: "Callable[..., None]"
    _auto_fit: "Callable[..., Any]"  # defined by ViewFeature
    _recompute_auto_fit_bounds: "Callable[..., Any]"  # defined by ViewFeature
    _mark_auto_fit_stale: "Callable[..., Any]"  # defined by ViewFeature

    def _kind(self, obj_type: type) -> "_Kind":
        """What the map keeps for objects of ``obj_type`` (one of the keys of ``_type_info``)."""
        sync_name, traits_name, add_type, remove_type, points = self._type_info[obj_type]
        return _Kind(
            container=self._containers[obj_type],
            sync=getattr(self, sync_name),
            traits=getattr(self, traits_name),
            add_type=add_type,
            remove_type=remove_type,
            points=points,
        )

    def _by_kind(self, objects: Sequence[Any], verb: str) -> "tuple[list[Group], dict[type, list]]":
        """The groups of ``objects``, and the others by type; anything that is not a map object is refused."""
        groups: list[Group] = []
        by_type: dict[type, list] = {}
        for o in objects:
            if isinstance(o, Group):
                groups.append(o)
            elif type(o) in self._type_info:
                by_type.setdefault(type(o), []).append(o)
            else:
                raise TypeError(f"{verb} expects a MapObject instance, got {type(o).__name__}")
        return groups, by_type

    def _give_api_key(self, obj: Any) -> None:
        """An IML fetches its statistics with the map's key, as when it is given to ``add_layer``."""
        if hasattr(obj, "_api_key"):
            obj._api_key = self.api_key

    def _add_object_single(self, obj: Any, kind: "_Kind") -> None:
        """Post-render: sends one-off incremental command (avoids O(n²) from add loops), and leaves the list to
        ``_sync_unsynced``. Pre-render: uses full sync (cheap, no frontend listener yet)."""
        if obj in kind.container:
            return
        self._give_api_key(obj)
        kind.container.append(obj)
        obj.observe(kind.sync, names=kind.traits)
        obj.observe(self._mark_auto_fit_stale, names=kind.traits)
        if self._rendered and kind.add_type:
            self.send({"type": kind.add_type, **item_dict(obj, kind.traits)})
            self._unsynced.add(kind.sync)
        else:
            kind.sync()
        self._auto_fit(kind.points(obj))

    def _add_objects_batch(self, objects: Sequence[Any], kind: "_Kind") -> None:
        changed = False
        for obj in objects:
            if obj not in kind.container:
                self._give_api_key(obj)
                kind.container.append(obj)
                obj.observe(kind.sync, names=kind.traits)
                obj.observe(self._mark_auto_fit_stale, names=kind.traits)
                changed = True
        if changed:
            kind.sync()
            self._auto_fit([p for obj in objects for p in kind.points(obj)])

    def _remove_object_single(self, obj: Any, kind: "_Kind") -> None:
        """Post-render: sends one-off incremental command. Pre-render: full sync."""
        if obj not in kind.container:
            return
        kind.container.remove(obj)
        obj.unobserve(kind.sync, names=kind.traits)
        obj.unobserve(self._mark_auto_fit_stale, names=kind.traits)
        if self._rendered and kind.remove_type:
            self.send({"type": kind.remove_type, "id": id(obj)})
            self._unsynced.add(kind.sync)
        else:
            kind.sync()
        self._recompute_auto_fit_bounds()

    def _remove_objects_batch(self, objects: Sequence[Any], kind: "_Kind") -> None:
        changed = False
        for obj in objects:
            if obj in kind.container:
                kind.container.remove(obj)
                obj.unobserve(kind.sync, names=kind.traits)
                obj.unobserve(self._mark_auto_fit_stale, names=kind.traits)
                changed = True
        if changed:
            kind.sync()
            self._recompute_auto_fit_bounds()

    def _sync_unsynced(self) -> None:
        """Sync in full the lists that one-off commands have left behind.

        A one-off command reaches only the views that are open; the ``_<x>s_data`` list keeps what it held, so that
        adding objects one by one does not send the whole list each time. A view shown later is built from the lists:
        this brings them up to date, once, when such a view says it is ready, and before ``to_html``. The open views
        then get the full list too, and rebuild it.
        """
        unsynced, self._unsynced = self._unsynced, set()
        for sync in unsynced:
            sync()

    def _add_group(self, group: Group) -> None:
        # A group passes the objects added to it later on to its one map: on two maps, the second would miss them.
        if group._map is not None and group._map is not self:
            raise ValueError("this Group is on another map already: remove_object(group) from that map first")
        group._map = self
        for contained_obj in group.objects():
            self.add_object(contained_obj)

    def _remove_group(self, group: Group) -> None:
        if group._map is not self:  # on another map, or on none: this map has nothing of it to remove
            return
        for contained_obj in group.objects():
            self.remove_object(contained_obj)
        group._map = None

    def add_object(self, obj: "MapObject | Sequence[MapObject]") -> None:
        """Add one or more HERE map objects to the map.

        Accepts a single object or sequence of objects. Single objects added
        post-render use incremental updates for efficiency; batches always sync
        completely.
        """
        if isinstance(obj, (list, tuple)):
            groups, by_type = self._by_kind(obj, "add_object")
            # Groups first: they register their contained objects.
            for group in groups:
                self._add_group(group)
            for obj_type, objs in by_type.items():
                self._add_objects_batch(objs, self._kind(obj_type))
        elif isinstance(obj, Group):
            self._add_group(obj)
        elif type(obj) in self._type_info:
            self._add_object_single(obj, self._kind(type(obj)))
        else:
            raise TypeError(f"add_object expects a MapObject instance, got {type(obj).__name__}")

    def remove_object(self, obj: "MapObject | Sequence[MapObject]") -> None:
        """Remove one or more HERE map objects from the map.

        Accepts a single object or sequence of objects. Single objects removed
        post-render use incremental updates for efficiency; batches always sync
        completely.
        """
        if isinstance(obj, (list, tuple)):
            groups, by_type = self._by_kind(obj, "remove_object")
            # Groups first: they unregister their contained objects.
            for group in groups:
                self._remove_group(group)
            for obj_type, objs in by_type.items():
                self._remove_objects_batch(objs, self._kind(obj_type))
        elif isinstance(obj, Group):
            self._remove_group(obj)
        elif type(obj) in self._type_info:
            self._remove_object_single(obj, self._kind(type(obj)))
        else:
            raise TypeError(f"remove_object expects a MapObject instance, got {type(obj).__name__}")

    def _sync_markers(self, _change: dict | None = None) -> None:
        self._markers_data = [item_dict(m, self._MARKER_TRAITS) for m in self._markers]

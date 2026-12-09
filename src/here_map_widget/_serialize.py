###############################################################################
#
# Copyright (c) 2026 HERE Europe B.V.
#
# SPDX-License-Identifier: MIT
# License-Filename: LICENSE
#
###############################################################################

"""The dict the frontend receives for one map object, layer or overlay."""

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    import traitlets  # only for the annotation of item_dict

    from .layers import Layer, Overlay


def item_dict(item: "traitlets.HasTraits", trait_names: tuple[str, ...]) -> dict:
    """``{trait: value}`` for ``trait_names``, plus a stable ``id`` for this object.

    ``id(item)`` only needs to stay unique among currently-tracked objects, not
    globally/forever -- ``self._markers``/etc. hold a reference for the object's
    whole time on the map, so it can't be reused by a different one meanwhile.
    Used both for the full ``_<x>s_data`` list (``_sync_<x>``) and for one-off
    ``add_object``/``remove_object`` commands, so a frontend view can reconcile
    the two against the same object identity regardless of which path last
    touched a given item.
    """
    return {
        **{name: getattr(item, name) for name in trait_names},
        "id": id(item),
    }


def layer_dict(layer: "Layer") -> dict:
    """The entry of a ``Layer`` in ``_layers_data``.

    ``point_style``, ``style`` and ``data`` always; the other entries only when set, which keeps the three-key shape
    for ordinary layers and stays compatible with old notebooks and serialized state.
    """
    item = {"point_style": layer.point_style, "style": layer.style, "data": layer.source.data}
    for name in ("hover_style", "style_by", "point_style_by", "tooltip"):
        value = getattr(layer, name)
        if value:
            item[name] = value
    for name in ("extrusion", "elevation"):
        value = getattr(layer, name)
        if value not in (None, 0, 0.0, ""):
            item[name] = value
    for name in ("color_by", "size_by", "extrusion_by", "elevation_by"):
        value = getattr(layer, name)
        if value not in (None, "", {}):
            item[name] = value
    return item


def overlay_dict(overlay: "Overlay") -> dict:
    """The entry of an ``Overlay`` in ``_overlays_data``, with a stable ``id`` as in ``item_dict``."""
    return {
        "id": id(overlay),
        "bounding_box": overlay.bounding_box.to_dict() if overlay.bounding_box is not None else None,
        "bitmap": overlay.bitmap,
        "min": overlay.min,
        "max": overlay.max,
        "opacity": overlay.opacity,
        "visibility": overlay.visibility,
        "volatility": overlay.volatility,
    }

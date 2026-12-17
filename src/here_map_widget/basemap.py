###############################################################################
#
# Copyright (c) 2026 HERE Europe B.V.
#
# SPDX-License-Identifier: MIT
# License-Filename: LICENSE
#
###############################################################################


def resolve_external_basemap(value: object) -> dict:
    """A ``{"url", "min_zoom", "max_zoom", "attribution"}`` dict for ``Map.basemap``, or ``{}``.

    ``value`` is one of:

    - ``None``/``""`` -- basemap disabled, falls back to ``basemap_style``.
    - A plain URL template string (``{x}``/``{y}``/``{z}`` placeholders,
      resolved per-tile on the frontend) -- no attribution, for a tile source
      with no metadata to attach.
    - A plain ``dict`` with a ``"url"`` key, plus optionally ``"min_zoom"``/
      ``"max_zoom"``/``"attribution"`` -- for a URL template *with*
      attribution/zoom limits attached, e.g. a source ``xyzservices`` has no
      entry for. Checked after the ``build_url``-object case below, since an
      ``xyzservices.TileProvider`` is itself a ``dict`` subclass and must go
      through ``build_url()`` first to resolve its own placeholders.
    - An ``xyzservices.TileProvider``-like object -- duck-typed on
      ``build_url``/``get`` rather than importing ``xyzservices``, the same
      approach ``contrib.to_geojson`` uses for GeoPandas/Shapely.
      ``build_url()`` is called with no ``x``/``y``/``z`` so those three
      placeholders stay literal in the result (resolved per-tile on the
      frontend instead); every other placeholder (subdomain, API key,
      retina, ...) is resolved once, here.
    """
    if value is None or value == "":
        # The `is None` branch only actually runs via Map(basemap=None) (construction) --
        # traitlets skips this cross-validator entirely for a `None` *assignment*
        # post-construction (`m.basemap = None` stays `None`, unvalidated). Use `""`
        # to disable it after construction instead -- see Map.basemap's docstring.
        return {}
    if isinstance(value, str):
        return {"url": value}
    build_url = getattr(value, "build_url", None)
    if callable(build_url):
        get = value.get
        return {
            "url": build_url(),
            "min_zoom": get("min_zoom", 1),
            "max_zoom": get("max_zoom", 19),
            "attribution": get("html_attribution", "") or get("attribution", ""),
        }
    if isinstance(value, dict):
        return {
            "url": value.get("url", ""),
            "min_zoom": value.get("min_zoom", 1),
            "max_zoom": value.get("max_zoom", 19),
            # The same order as for a TileProvider above: the SDK's copyright line shows HTML (links).
            "attribution": value.get("html_attribution", "") or value.get("attribution", ""),
        }
    raise TypeError(
        "basemap expects a URL template string, a dict with a 'url' key, or an "
        f"xyzservices.TileProvider-like object (with build_url()/get()), got {type(value).__name__}"
    )

###############################################################################
#
# Copyright (c) 2026 HERE Europe B.V.
#
# SPDX-License-Identifier: MIT
# License-Filename: LICENSE
#
###############################################################################

"""The icon of a ``Marker``: an image URL, a ``data:`` URL, SVG markup or a local file."""

import base64
import mimetypes
import re
from os import PathLike
from pathlib import Path

# The outline of the pin: 25 x 41 px, its tip at (12.5, 40.5), the size and shape of the marker of Leaflet (ipyleaflet).
_PIN_PATH = "M12.5 0.5C5.9 0.5 0.5 5.9 0.5 12.5c0 9.4 12 28 12 28s12-18.6 12-28C24.5 5.9 19.1 0.5 12.5 0.5z"
# The pin, and its shadow: the same outline, blurred, laid down to the north-east behind it, in one 41 x 41 image.
_PIN_SVG = (
    '<svg xmlns="http://www.w3.org/2000/svg" width="41" height="41" viewBox="0 0 41 41">'
    '<defs><filter id="b" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="1.5"/></filter>'
    "</defs>"
    '<g transform="translate(12.5 40.5) skewX(-45) scale(1 0.45) translate(-12.5 -40.5)" filter="url(#b)">'
    f'<path d="{_PIN_PATH}" fill="rgba(0,0,0,0.35)"/></g>'
    f'<path d="{_PIN_PATH}" fill="{{color}}" stroke="rgba(0,0,0,0.25)"/>'
    '<circle cx="12.5" cy="12.5" r="5" fill="#fff"/></svg>'
)
# The colors pin() takes: #rgb, #rgba, #rrggbb, #rrggbbaa, a name, rgb(...) or rgba(...). Nothing else goes in the SVG.
_COLOR = re.compile(r"#(?:[0-9a-fA-F]{3,4}|[0-9a-fA-F]{6}|[0-9a-fA-F]{8})|[a-zA-Z]+|rgba?\([0-9.,%\s]+\)")


class Icon:
    """A marker icon wrapper.

    Parameters
    ----------
    bitmap : str or path-like
        Browser-consumable icon content: an absolute/servable URL, a ``data:``
        URL, inline SVG markup, or a local file as a path-like object (such as
        ``pathlib.Path``), converted to a ``data:`` URL on the Python side. A
        ``str`` is used as it is: give a path as a ``Path``, or use ``from_file``.
    height : float, optional
        Height of the icon in pixels. When omitted, preserve the image or SVG's
        intrinsic size.
    width : float, optional
        Width of the icon in pixels. When omitted, preserve the image or SVG's
        intrinsic size.
    anchor : dict, optional
        The anchor point in pixels, the default is bottom-center.
    """

    def __init__(
        self,
        bitmap: str | PathLike[str] = "",
        height: float | None = None,
        width: float | None = None,
        anchor: dict | None = None,
    ) -> None:
        self.bitmap = self._normalize_bitmap(bitmap)
        self.height = height
        self.width = width
        self.anchor = anchor

    @classmethod
    def from_file(
        cls,
        path: str | PathLike[str],
        *,
        height: float | None = None,
        width: float | None = None,
        anchor: dict | None = None,
    ) -> "Icon":
        """An icon of the local image file ``path`` (a ``str`` or a ``Path``), embedded as a ``data:`` URL."""
        return cls(bitmap=Path(path), height=height, width=width, anchor=anchor)

    @classmethod
    def pin(cls, color: str = "#2a81cb") -> "Icon":
        """A pin with its shadow, like the markers of Leaflet and ipyleaflet: 25 x 41 px, its tip on the location.

        ``color`` fills the pin (Leaflet's blue by default): ``#rgb``, ``#rrggbb`` (with or without alpha), a CSS
        color name, ``rgb(...)`` or ``rgba(...)``. The icon is an inline SVG: it needs no network.
        """
        if not isinstance(color, str) or not _COLOR.fullmatch(color.strip()):
            raise ValueError(f"pin color must be #rgb, #rrggbb, a color name, rgb(...) or rgba(...), got {color!r}")
        return cls(_PIN_SVG.format(color=color.strip()), width=41, height=41, anchor={"x": 12, "y": 41})

    @staticmethod
    def _normalize_bitmap(bitmap: str | PathLike[str]) -> str:
        if isinstance(bitmap, PathLike):
            return Icon._file_to_data_url(Path(bitmap))
        if isinstance(bitmap, str):
            if bitmap.lstrip().startswith("<svg"):
                return bitmap
            if "://" in bitmap or bitmap.startswith(("data:", "/", "emfs:")):
                return bitmap
            return bitmap
        raise TypeError("bitmap expects a string URL/SVG or a path-like object")

    @staticmethod
    def _file_to_data_url(path: Path) -> str:
        mime_type, _ = mimetypes.guess_type(path.name)
        if mime_type is None:
            mime_type = "application/octet-stream"
        encoded = base64.b64encode(path.read_bytes()).decode("ascii")
        return f"data:{mime_type};base64,{encoded}"

    def __str__(self) -> str:
        return self.bitmap

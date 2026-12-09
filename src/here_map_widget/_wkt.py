###############################################################################
#
# Copyright (c) 2026 HERE Europe B.V.
#
# SPDX-License-Identifier: MIT
# License-Filename: LICENSE
#
###############################################################################

"""Reading WKT (Well-Known Text) into points, lines and polygons, with no dependency.

WKT gives coordinates as ``x y`` (longitude, then latitude); the parts returned here are ``[lat, lng]``, the order of
the map objects. A third or fourth coordinate (Z, M) is read and dropped. An EWKT ``SRID=4326;`` prefix is accepted;
any other SRID is refused, since the map draws WGS 84 coordinates only.
"""

import re

_TOKEN = re.compile(r"\s*(?:([A-Za-z]+)|([-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?)|([(),]))")
_SRID = re.compile(r"^\s*SRID=(\d+)\s*;", re.IGNORECASE)
_DIMENSIONS = {"Z", "M", "ZM"}

Part = tuple[str, list]  # ("point", [lat, lng]), ("line", [[lat, lng], ...]) or ("polygon", [ring, ...])


def _tokens(text: str) -> list[str]:
    tokens, position = [], 0
    text = text.rstrip()
    while position < len(text):
        match = _TOKEN.match(text, position)
        if not match or match.end() == position:
            raise ValueError(f"not WKT: unexpected {text[position : position + 20].strip()!r}")
        tokens.append(next(group for group in match.groups() if group is not None))
        position = match.end()
    return tokens


class _Reader:
    def __init__(self, tokens: list[str]) -> None:
        self.tokens = tokens
        self.index = 0

    def peek(self) -> str | None:
        return self.tokens[self.index] if self.index < len(self.tokens) else None

    def take(self, expected: str | None = None) -> str:
        token = self.peek()
        if token is None or (expected is not None and token.upper() != expected):
            raise ValueError(f"not WKT: expected {expected or 'more'}, found {token!r}")
        self.index += 1
        return token

    def is_empty(self) -> bool:
        """Reads the dimension tag and EMPTY that may follow a type name; True for EMPTY."""
        if (self.peek() or "").upper() in _DIMENSIONS:
            self.take()
        if (self.peek() or "").upper() == "EMPTY":
            self.take()
            return True
        return False

    def listed(self, read_item) -> list:
        """``( item, item, ... )``"""
        self.take("(")
        items = [read_item()]
        while self.peek() == ",":
            self.take(",")
            items.append(read_item())
        self.take(")")
        return items

    def coordinate(self) -> list[float]:
        numbers = []
        while self.peek() not in (None, ",", ")", "("):
            numbers.append(float(self.take()))
        if not 2 <= len(numbers) <= 4:
            raise ValueError(f"not WKT: a coordinate has {len(numbers)} numbers")
        lng, lat = numbers[0], numbers[1]
        return [lat, lng]

    def coordinates(self) -> list[list[float]]:
        return self.listed(self.coordinate)

    def ring(self) -> list[list[float]]:
        points = self.coordinates()
        if len(points) > 1 and points[0] == points[-1]:
            points = points[:-1]  # the map closes a polygon itself
        if len(points) < 3:
            raise ValueError("not WKT: a polygon ring needs at least 3 distinct points")
        return points

    def multipoint_member(self) -> list[float]:
        # MULTIPOINT ((1 2), (3 4)) and MULTIPOINT (1 2, 3 4) are both valid WKT.
        if self.peek() == "(":
            return self.listed(self.coordinate)[0]
        return self.coordinate()

    def geometry(self) -> list[Part]:
        kind = self.take().upper()
        if self.is_empty():
            return []
        readers = {
            "POINT": lambda: [("point", self.listed(self.coordinate)[0])],
            "LINESTRING": lambda: [("line", self.coordinates())],
            "POLYGON": lambda: [("polygon", self.listed(self.ring))],
            "MULTIPOINT": lambda: [("point", p) for p in self.listed(self.multipoint_member)],
            "MULTILINESTRING": lambda: [("line", line) for line in self.listed(self.coordinates)],
            "MULTIPOLYGON": lambda: [("polygon", rings) for rings in self.listed(lambda: self.listed(self.ring))],
            "GEOMETRYCOLLECTION": lambda: [part for parts in self.listed(self.geometry) for part in parts],
        }
        if kind not in readers:
            raise ValueError(f"not WKT, or a geometry type the map cannot draw: {kind}")
        return readers[kind]()


def parse_wkt(text: str) -> list[Part]:
    """The parts of the WKT geometry ``text``: ``("point", [lat, lng])``, ``("line", points)`` and
    ``("polygon", rings)``, where ``rings[0]`` is the outer ring and the others are holes. Raises ``ValueError``."""
    srid = _SRID.match(text)
    if srid:
        if srid.group(1) != "4326":
            raise ValueError(f"SRID={srid.group(1)}: only WGS 84 (SRID=4326) coordinates can be drawn")
        text = text[srid.end() :]
    if not text.strip():
        return []
    reader = _Reader(_tokens(text))
    parts = reader.geometry()
    if reader.peek() is not None:
        raise ValueError(f"not WKT: unexpected {reader.peek()!r} after the geometry")
    return parts

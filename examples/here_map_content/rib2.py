###############################################################################
#
# Copyright (c) 2026 HERE Europe B.V.
#
# SPDX-License-Identifier: MIT
# License-Filename: LICENSE
#
###############################################################################

"""Read the partitions of HERE Map Content (catalog ``rib-2``) for the notebooks of this folder.

The catalog is read over the REST APIs of the HERE platform with an OAuth token, which ``Credentials`` gets from
the ``here.access.key.id`` and ``here.access.key.secret`` of the credentials file. Its partitions are protobuf: the
message classes are built at run time from the descriptor set (``META-INF/layer.fds``) that the layer's schema
bundle ships, so neither ``protoc`` nor generated code is needed, only the ``protobuf`` package (the ``hmc`` extra).

The layers are tiled at HERE tile level 12 (about 9 km). ``sections.py`` turns the ``buildings`` layer into GeoJSON,
and ``ribbons.py`` the road layers.

HERE platform documentation (public pages; the HERE Map Content ones need a HERE account sign-in):

- HERE Map Content, the catalog and its layers: https://docs.here.com/map-content/docs/introduction
- The catalog in the platform portal: https://platform.here.com/data/hrn:here:data::olp-here:rib-2
- OAuth 2.0 tokens: https://docs.here.com/identity-and-access-management/reference/introduction-to-oauth-20
- HEREtile, the tiling scheme of the partitions: https://docs.here.com/intro-to-mapping-concepts/docs/here-tiling-scheme
- Data API, one page per call made here:
  - API Lookup (the base URL of each API): https://docs.here.com/data-api/reference/api-lookup-service-v1-resourceapilist
  - Config (layers, schema HRN): https://docs.here.com/data-api/reference/config-api-v1-getcatalog
  - Metadata (latest version): https://docs.here.com/data-api/reference/metadata-api-v1-latestversion
  - Query (partition to data handle): https://docs.here.com/data-api/reference/query-api-v1-getpartitionsbyid
  - Blob (partition data): https://docs.here.com/data-api/reference/blob-api-v1-getblob

The schema bundle comes from the artifact service (``ARTIFACT`` below), which the public Data API reference does not
cover.

Every host this module calls or links to is a public HERE domain. Keep it that way: this file goes to the public
GitHub copy, and ``tests/test_here_map_content_hosts.py`` fails on any other host.
"""

from __future__ import annotations

import gzip
import io
import json
import sys
import zipfile

from google.protobuf import descriptor_pb2, descriptor_pool, message_factory

from here_map_widget.auth import Credentials
from here_map_widget.http import HTTPSession

CATALOG = "hrn:here:data::olp-here:rib-2"
LOOKUP = "https://api-lookup.data.api.platform.here.com/lookup/v1/resources/"
CONFIG = "https://config.data.api.platform.here.com/config/v1/catalogs/"
ARTIFACT = "https://artifact.api.platform.here.com/v1/artifact/"
TILE_LEVEL = 12

Bbox = tuple[float, float, float, float]  # west, south, east, north


def tile_ids(bbox: Bbox, level: int = TILE_LEVEL) -> list[int]:
    """The HERE tile ids of the tiles of ``level`` that ``bbox`` meets."""
    west, south, east, north = bbox
    size = 360 / 2**level

    def column(lng):
        return min(int((lng + 180) // size), 2**level - 1)

    def row(lat):
        return min(int((lat + 90) // size), 2 ** (level - 1) - 1)

    return [
        _tile_id(x, y, level) for y in range(row(south), row(north) + 1) for x in range(column(west), column(east) + 1)
    ]


def _tile_id(x: int, y: int, level: int) -> int:
    """A leading 1 bit, then the bits of the row and the column interleaved (row first)."""
    tile = 1
    for bit in range(level - 1, -1, -1):
        tile = (tile << 2) | (((y >> bit) & 1) << 1) | ((x >> bit) & 1)
    return tile


class HereMapContent:
    """The layers of HERE Map Content, read with the OAuth token of ``credentials``."""

    def __init__(self, credentials: Credentials | None = None, catalog: str = CATALOG):
        self.credentials = credentials or Credentials()
        self.catalog = catalog
        self._apis: dict[str, str] = {}
        self._layers: dict[str, dict] = {}
        self._version: int | None = None

    async def _token(self) -> str:
        token = await self.credentials.atoken if sys.platform == "emscripten" else self.credentials.token
        if not token:
            raise RuntimeError("No OAuth token: the credentials file needs here.access.key.id and .secret")
        return token

    async def _get(self, url: str, *, raw: bool = False):
        headers = {"Authorization": f"Bearer {await self._token()}"}
        async with HTTPSession() as session, session.get(url, headers=headers) as response:
            response.raise_for_status()
            return await response.read() if raw else await response.json()

    async def _api(self, name: str) -> str:
        if not self._apis:
            apis = await self._get(f"{LOOKUP}{self.catalog}/apis")
            self._apis = {api["api"]: api["baseURL"] for api in apis}
        return self._apis[name]

    async def version(self) -> int:
        """The latest version of the catalog."""
        if self._version is None:
            latest = await self._get(f"{await self._api('metadata')}/versions/latest?startVersion=-1")
            self._version = latest["version"]
        return self._version

    async def layer(self, layer_id: str) -> dict:
        """The configuration of a layer: its partitioning, content type and schema HRN."""
        if not self._layers:
            config = await self._get(CONFIG + self.catalog)
            self._layers = {layer["id"]: layer for layer in config["layers"]}
        return self._layers[layer_id]

    async def message_class(self, layer_id: str, name: str | None = None) -> type:
        """The protobuf class of a layer's partitions (or of another message ``name`` of its schema)."""
        schema = (await self.layer(layer_id))["schema"]["hrn"]  # hrn:here:schema:::<group>:<artifact>:<version>
        group, artifact, version = schema.split(":")[5:8]
        bundle = f"{artifact}_ds"
        url = f"{ARTIFACT}hrn:here:artifact::olp-here:{group}:{bundle}:{version}/{bundle}-{version}.zip"
        with zipfile.ZipFile(io.BytesIO(await self._get(url, raw=True))) as archive:
            descriptors = descriptor_pb2.FileDescriptorSet.FromString(archive.read("META-INF/layer.fds"))
            if name is None:
                name = json.loads(archive.read("META-INF/layer.manifest.json"))["main"]["message"]
        pool = descriptor_pool.DescriptorPool()
        for file in descriptors.file:
            pool.Add(file)
        return message_factory.GetMessageClass(pool.FindMessageTypeByName(name))

    async def partition(self, layer_id: str, partition: int | str, message_class: type):
        """One partition of a layer, decoded; ``None`` when the layer has no data there."""
        query = await self._api("query")
        found = await self._get(
            f"{query}/layers/{layer_id}/partitions?partition={partition}&version={await self.version()}"
        )
        if not found.get("partitions"):
            return None
        handle = found["partitions"][0]["dataHandle"]
        data = await self._get(f"{await self._api('blob')}/layers/{layer_id}/data/{handle}", raw=True)
        if data[:2] == b"\x1f\x8b":  # gzip, when the HTTP client has not already unpacked it
            data = gzip.decompress(data)
        return message_class.FromString(data)


def inside(point: tuple[float, float], bbox: Bbox) -> bool:
    """Whether ``(lng, lat)`` is in ``bbox``."""
    west, south, east, north = bbox
    return west <= point[0] <= east and south <= point[1] <= north

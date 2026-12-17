###############################################################################
#
# Copyright (c) 2026 HERE Europe B.V.
#
# SPDX-License-Identifier: MIT
# License-Filename: LICENSE
#
###############################################################################

"""Read an Overture Maps extract over plain HTTPS, so overture_maps.ipynb also runs in JupyterLite.

`overturemaps` reads the public S3 bucket through pyarrow's `S3FileSystem`, which the browser build
of pyarrow does not have, so `import overturemaps` fails there. The bucket allows cross-origin
range requests, so this module reads the same GeoParquet files itself: it lists the files of one
theme/type, reads each file's footer, keeps only the row groups whose bounding-box statistics meet
the requested box, and reads just those. In the browser the requests are synchronous XHRs, which a
worker kernel (xeus-python, Pyodide) is allowed to make; elsewhere they are plain `urllib` calls.

Every file of the type is opened for its footer, because the files carry no location in their names
(about 560 MB of footers for the buildings). `geodataframe` does that one file after the other;
`await geodataframe_async(...)` fetches the footers 16 at a time, which is what makes the buildings
practical in the browser.
"""

from __future__ import annotations

import asyncio
import gc
import io
import sys
import time
import urllib.request
import xml.etree.ElementTree as ET

BUCKET = "https://overturemaps-us-west-2.s3.us-west-2.amazonaws.com"
THEMES = {"place": "places", "segment": "transportation", "building": "buildings"}
_TAIL = 256 * 1024  # a footer is usually below this: fetch the end of the file in one request


def _browser_fetch(url, byte_range):
    import js

    xhr = js.XMLHttpRequest.new()
    xhr.open("GET", url, False)
    if byte_range:
        xhr.setRequestHeader("Range", byte_range)
    xhr.responseType = "arraybuffer"
    xhr.send()
    if xhr.status not in (200, 206):
        raise OSError(f"{url}: HTTP {xhr.status}")
    return bytes(js.Uint8Array.new(xhr.response).to_py()), xhr.getResponseHeader("Content-Range")


def _desktop_fetch(url, byte_range):
    request = urllib.request.Request(url, headers={"Range": byte_range} if byte_range else {})
    with urllib.request.urlopen(request, timeout=60) as response:
        return response.read(), response.headers.get("Content-Range")


_fetch = _browser_fetch if sys.platform == "emscripten" else _desktop_fetch


def _get(url, byte_range=None, attempts=4):
    """``(bytes, Content-Range)``; a transient network error is retried, S3 sheds load now and then."""
    for attempt in range(1, attempts + 1):
        try:
            return _fetch(url, byte_range)
        except Exception:
            if attempt == attempts:
                raise
            time.sleep(attempt)


class _RangeFile(io.RawIOBase):
    """A read-only, seekable file over HTTP range requests. One request gets the end of the file,
    where the Parquet footer is, and also tells the size."""

    def __init__(self, url, tail=None, size=None):
        self.url, self.pos = url, 0
        if tail is None:
            tail, content_range = _get(url, f"bytes=-{_TAIL}")
            size = int(content_range.rsplit("/", 1)[1]) if content_range else len(tail)
        self._tail, self.size = tail, size
        self._tail_start = self.size - len(self._tail)
        self.fetched = len(self._tail)

    def readable(self):
        return True

    def seekable(self):
        return True

    def tell(self):
        return self.pos

    def seek(self, offset, whence=0):
        self.pos = {0: offset, 1: self.pos + offset, 2: self.size + offset}[whence]
        return self.pos

    def read(self, n=-1):
        if n < 0 or self.pos + n > self.size:
            n = self.size - self.pos
        if n <= 0:
            return b""
        start = self.pos
        if start >= self._tail_start:
            data = self._tail[start - self._tail_start : start - self._tail_start + n]
        else:
            data = _get(self.url, f"bytes={start}-{start + n - 1}")[0]
            self.fetched += len(data)
        self.pos += n
        return data

    def readinto(self, buffer):
        data = self.read(len(buffer))
        buffer[: len(data)] = data
        return len(data)


def _list(prefix, delimiter=None):
    url = f"{BUCKET}/?list-type=2&prefix={prefix}" + (f"&delimiter={delimiter}" if delimiter else "")
    root = ET.fromstring(_get(url)[0])
    ns = {"s": root.tag.split("}")[0][1:]}
    return (
        [e.text for e in root.findall("s:Contents/s:Key", ns)],
        [e.text for e in root.findall("s:CommonPrefixes/s:Prefix", ns)],
    )


def latest_release():
    """The newest release prefix of the bucket, for example ``release/2026-11-18.0/``."""
    return max(_list("release/", "/")[1])


def _row_groups(meta, bbox):
    """Indexes of the row groups whose bounding-box statistics meet ``bbox``."""
    xmin, ymin, xmax, ymax = bbox
    paths = [meta.schema.column(i).path for i in range(meta.num_columns)]
    stat_columns = {name: paths.index(f"bbox.{name}") for name in ("xmin", "xmax", "ymin", "ymax")}
    keep = []
    for group in range(meta.num_row_groups):
        stats = {name: meta.row_group(group).column(i).statistics for name, i in stat_columns.items()}
        if any(s is None or not s.has_min_max for s in stats.values()) or (
            stats["xmin"].min <= xmax
            and stats["xmax"].max >= xmin
            and stats["ymin"].min <= ymax
            and stats["ymax"].max >= ymin
        ):
            keep.append(group)
    return keep


def _read_rows(parquet, keep, columns, bbox):
    """The rows of the row groups ``keep`` that are inside ``bbox``, with ``columns``."""
    import pyarrow.compute as pc

    xmin, ymin, xmax, ymax = bbox
    table = parquet.read_row_groups(keep, columns=[*columns, "bbox"])
    box = table.column("bbox")
    inside = pc.and_(
        pc.and_(
            pc.less_equal(pc.struct_field(box, "xmin"), xmax),
            pc.greater_equal(pc.struct_field(box, "xmax"), xmin),
        ),
        pc.and_(
            pc.less_equal(pc.struct_field(box, "ymin"), ymax),
            pc.greater_equal(pc.struct_field(box, "ymax"), ymin),
        ),
    )
    return table.filter(inside).drop_columns(["bbox"])


def _parquet(remote):
    import pyarrow as pa
    import pyarrow.parquet as pq

    return pq.ParquetFile(pa.PythonFile(remote, mode="r"))


def _assemble(tables):
    import geopandas
    import pandas
    import pyarrow as pa

    if not tables:
        return geopandas.GeoDataFrame({"geometry": []}, geometry="geometry", crs="EPSG:4326")
    table = pa.concat_tables(tables)
    # Plain Python values (to_pylist), not to_pandas: nested columns such as `names` would otherwise hold
    # numpy arrays, which the browser kernels cannot send to the map.
    frame = pandas.DataFrame(
        {name: table.column(name).to_pylist() for name in table.column_names if name != "geometry"}
    )
    geometry = geopandas.GeoSeries.from_wkb(table.column("geometry").to_pylist(), crs="EPSG:4326")
    return geopandas.GeoDataFrame(frame, geometry=geometry)


def _keys(overture_type, release):
    return _list(f"{release or latest_release()}theme={THEMES[overture_type]}/type={overture_type}/")[0]


def geodataframe(overture_type, bbox, columns=("id", "names", "geometry"), release=None, progress=print):
    """A GeoDataFrame of the features of one Overture type inside ``bbox`` = (xmin, ymin, xmax, ymax)."""
    keys = _keys(overture_type, release)
    tables, fetched = [], 0
    for number, key in enumerate(keys, 1):
        remote = _RangeFile(f"{BUCKET}/{key}")
        parquet = _parquet(remote)
        keep = _row_groups(parquet.metadata, bbox)
        if keep:
            tables.append(_read_rows(parquet, keep, columns, bbox))
        fetched += remote.fetched
        if progress:
            progress(f"file {number}/{len(keys)}: {fetched / 1e6:.0f} MB read")
    return _assemble(tables)


async def _afetch(url, byte_range):
    try:  # Pyodide: its own fetch copies the body straight into Python bytes
        from pyodide.http import pyfetch
    except ImportError:  # xeus-python
        pyfetch = None
    if pyfetch is not None:
        response = await pyfetch(url, headers={"Range": byte_range})
        if response.status not in (200, 206):
            raise OSError(f"{url}: HTTP {response.status}")
        headers = {name.lower(): value for name, value in response.headers.items()}
        return await response.bytes(), headers.get("content-range")

    import js

    headers = js.Object.new()
    headers.Range = byte_range
    init = js.Object.new()
    init.headers = headers
    response = await js.fetch(url, init)
    if response.status not in (200, 206):
        raise OSError(f"{url}: HTTP {response.status}")
    buffer = await response.arrayBuffer()
    return bytes(js.Uint8Array.new(buffer).to_py()), response.headers.get("Content-Range")


async def _aget(url, byte_range, attempts=4):
    for attempt in range(1, attempts + 1):
        try:
            return await _afetch(url, byte_range)
        except Exception:
            if attempt == attempts:
                raise
            await asyncio.sleep(attempt)


async def _footer(key):
    """A `_RangeFile` whose cached tail is exactly the Parquet footer: the last 64 KB say how long it is."""
    url = f"{BUCKET}/{key}"
    tail, content_range = await _aget(url, "bytes=-65536")
    size = int(content_range.rsplit("/", 1)[1]) if content_range else len(tail)
    footer = int.from_bytes(tail[-8:-4], "little") + 8  # footer, its length, the PAR1 magic
    if footer > len(tail):
        head, _ = await _aget(url, f"bytes={size - footer}-{size - len(tail) - 1}")
        tail = head + tail
    return _RangeFile(url, tail=tail, size=size)


async def geodataframe_async(
    overture_type, bbox, columns=("id", "names", "geometry"), release=None, progress=print, concurrency=16
):
    """`geodataframe`, with the footers of all files fetched ``concurrency`` at a time (browser only)."""
    keys = _keys(overture_type, release)
    gate = asyncio.Semaphore(concurrency)
    state = {"done": 0, "fetched": 0}

    async def scan(key):
        async with gate:
            remote = await _footer(key)
        keep = _row_groups(_parquet(remote).metadata, bbox)  # parsed here, so the footer bytes are freed at once
        state["done"] += 1
        state["fetched"] += remote.fetched
        del remote
        if state["done"] % 16 == 0:
            gc.collect()  # the footers and their parsed metadata add up to GBs otherwise: the wasm heap cannot shrink
        if progress and (state["done"] % 64 == 0 or state["done"] == len(keys)):
            progress(f"footer {state['done']}/{len(keys)}: {state['fetched'] / 1e6:.0f} MB read")
        return key, keep

    tables = []
    for key, keep in await asyncio.gather(*(scan(key) for key in keys)):
        if keep:
            parquet = _parquet(_RangeFile(f"{BUCKET}/{key}"))
            tables.append(_read_rows(parquet, keep, columns, bbox))
    return _assemble(tables)

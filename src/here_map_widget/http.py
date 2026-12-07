###############################################################################
#
# Copyright (c) 2023 HERE Europe B.V.
#
# SPDX-License-Identifier: MIT
# License-Filename: LICENSE
#
###############################################################################

"""HTTP session abstraction.

At runtime we choose between:
- the browser/pyodide implementation in ``lite.HTTPSession`` when a JS runtime
  is actually available (Pyodide / JupyterLite),
- the standard aiohttp ``ClientSession`` everywhere else (classic CPython,
  JupyterLab, notebooks, etc.).

This prevents importing the browser transport in regular notebooks where the
``js`` module is not available and where ``lite`` would otherwise raise
HTTPConnectionError("js module unavailable; lite.py requires a browser runtime").
"""

IS_BROWSER_RUNTIME = False
try:  # pragma: no cover
    import js  # type: ignore[attr-defined]

    _ = js.Object
except (ImportError, AttributeError):  # pragma: no cover
    js = None  # type: ignore[assignment]
else:  # pragma: no cover
    IS_BROWSER_RUNTIME = True

if IS_BROWSER_RUNTIME:
    from .lite import HTTPConnectionError, HTTPResponseError, HTTPSession
else:  # Fallback to aiohttp, a python asyncio client
    from aiohttp import (
        ClientConnectorError as HTTPConnectionError,
        ClientResponseError as HTTPResponseError,
        ClientSession as HTTPSession,
    )

__all__ = ["IS_BROWSER_RUNTIME", "HTTPConnectionError", "HTTPResponseError", "HTTPSession", "fetch"]


async def fetch(url: str) -> str:
    """Fetch text content from a URL with a single async call.

    Replaces the boilerplate:
        async with HTTPSession() as session:
            async with session.get(url) as response:
                data = await response.text()

    :param url: The URL to fetch
    :return: Response text content
    """
    async with HTTPSession() as session, session.get(url) as response:
        return await response.text()

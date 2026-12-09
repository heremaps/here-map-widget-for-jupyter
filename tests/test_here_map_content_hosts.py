###############################################################################
#
# Copyright (c) 2026 HERE Europe B.V.
#
# SPDX-License-Identifier: MIT
# License-Filename: LICENSE
#
###############################################################################

"""The HERE Map Content example calls and links to public HERE hosts only.

It talks to the HERE platform, whose internal mirrors and tools must not show up in the public GitHub copy: every
URL in the module and its notebook has to be on one of the public hosts below.
"""

import re
from pathlib import Path
from urllib.parse import urlparse

import pytest

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"
FILES = (
    "here_map_content/rib2.py",
    "here_map_content/buildings.ipynb",
    "here_map_content/roads.ipynb",
    "here_map_content/buildings_lifted.ipynb",
    "here_map_content/ground.py",
)
PUBLIC_HOSTS = (
    "api-lookup.data.api.platform.here.com",
    "config.data.api.platform.here.com",
    "artifact.api.platform.here.com",
    "platform.here.com",
    "docs.here.com",
    "maps.hereapi.com",  # the elevation tiles of ground.py, and the map tiles of the deck.gl notebook
)
URL = re.compile(r"https?://[^\s\"'`)<>\]\\]+")


@pytest.mark.parametrize("name", FILES)
def test_only_public_here_hosts(name):
    urls = URL.findall((EXAMPLES / name).read_text(encoding="utf-8"))
    assert urls, f"{name} has no URL: the pattern is out of date"
    other = sorted({url for url in urls if urlparse(url).hostname not in PUBLIC_HOSTS})
    assert not other, f"{name} links to hosts that are not in PUBLIC_HOSTS: {other}"

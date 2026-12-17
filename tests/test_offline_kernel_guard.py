###############################################################################
#
# Copyright (c) 2026 HERE Europe B.V.
#
# SPDX-License-Identifier: MIT
# License-Filename: LICENSE
#
###############################################################################

"""The guard that the offline browser tests put in their kernel (tests/browser/offline_kernel/sitecustomize.py).

Run in a Python of its own, as the kernel runs it: the folder on the PYTHONPATH, the log file in the environment.
"""

import json
import os
import subprocess
import sys
from pathlib import Path

GUARD_DIR = Path(__file__).resolve().parent / "browser" / "offline_kernel"

PROBE = """
import asyncio, json, socket, urllib.request

if __import__("os").environ.get("ONLY_SAY_WHO_PATCHED"):
    print(json.dumps({"getaddrinfo": socket.getaddrinfo.__module__, "connect": getattr(socket.socket.connect, "__module__", None)}))
    raise SystemExit

def attempt(action):
    try:
        action()
        return "ok"
    except OSError as error:
        return type(error).__name__

server = socket.socket()
server.bind(("127.0.0.1", 0))
server.listen()
local = server.getsockname()

async def connect(host, port):
    reader, writer = await asyncio.open_connection(host, port)
    writer.close()

print(json.dumps({
    "urllib": attempt(lambda: urllib.request.urlopen("https://example.com", timeout=5)),
    "lookup": attempt(lambda: socket.getaddrinfo("example.com", 443)),
    "address": attempt(lambda: socket.create_connection(("93.184.215.14", 80), timeout=5)),
    "connect_ex": attempt(lambda: socket.socket().connect_ex(("93.184.215.14", 80))),
    "asyncio": attempt(lambda: asyncio.run(connect("example.com", 443))),
    "loopback": attempt(lambda: socket.create_connection(local, timeout=5).close()),
    "localhost": attempt(lambda: socket.getaddrinfo("localhost", local[1])),
}))
"""


def _run(tmp_path, guarded: bool, **extra: str):
    log = tmp_path / "kernel.log"
    env = {key: value for key, value in os.environ.items() if key != "PYTHONPATH"} | extra
    if guarded:
        env.update(PYTHONPATH=str(GUARD_DIR), HERE_MAP_OFFLINE_KERNEL_LOG=str(log))
    result = subprocess.run(
        [sys.executable, "-c", PROBE], check=False, env=env, capture_output=True, text=True, timeout=60
    )
    assert result.returncode == 0, result.stderr
    return json.loads(result.stdout), (log.read_text().split() if log.exists() else [])


def test_the_guard_refuses_hosts_outside_the_machine_and_lists_them(tmp_path):
    report, logged = _run(tmp_path, guarded=True)

    urllib_error = report.pop("urllib")
    assert urllib_error == "URLError"  # urllib wraps the refusal
    assert report == {
        "lookup": "ConnectionRefusedError",
        "address": "ConnectionRefusedError",
        "connect_ex": "ConnectionRefusedError",
        "asyncio": "ConnectionRefusedError",
        "loopback": "ok",
        "localhost": "ok",
    }
    assert logged == ["example.com:443", "example.com:443", "93.184.215.14:80", "93.184.215.14:80", "example.com:443"]


def test_without_the_folder_on_the_path_nothing_is_patched(tmp_path):
    # As in a kernel of the online and record modes. Checked without a request, so that it needs no network.
    assert _run(tmp_path, guarded=False, ONLY_SAY_WHO_PATCHED="1")[0] == {"getaddrinfo": "socket", "connect": None}
    assert _run(tmp_path, guarded=True, ONLY_SAY_WHO_PATCHED="1")[0] == {
        "getaddrinfo": "sitecustomize",
        "connect": "sitecustomize",
    }

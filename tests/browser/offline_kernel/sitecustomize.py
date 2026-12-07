###############################################################################
#
# Copyright (c) 2026 HERE Europe B.V.
#
# SPDX-License-Identifier: MIT
# License-Filename: LICENSE
#
###############################################################################

"""The network of the test kernel in offline mode (``BROWSER_TEST_MODE=offline``): loopback only.

``tests/browser/conftest.py`` puts this folder on the ``PYTHONPATH`` of the test kernel, in offline mode only, so
Python imports this file when the kernel starts. A connection or a name lookup for a host outside the machine is
refused with ``ConnectionRefusedError``, and its host and port are appended to the file named by
``HERE_MAP_OFFLINE_KERNEL_LOG``: the test that made it then fails at teardown, as for a request of the page. The
kernel's own connections (ZeroMQ, in C) and the JupyterLab server are not affected.
"""

import ipaddress
import os
import socket

_LOG = os.environ.get("HERE_MAP_OFFLINE_KERNEL_LOG", "")
_LOCAL_NAMES = {"localhost", "localhost.localdomain", "ip6-localhost", ""}


def _is_local(host) -> bool:
    if not isinstance(host, str):
        return False
    if host.lower() in _LOCAL_NAMES:
        return True
    try:
        return ipaddress.ip_address(host.split("%")[0]).is_loopback
    except ValueError:
        return False


def _refuse(host, port):
    if _LOG:
        with open(_LOG, "a", encoding="utf-8") as log:
            log.write(f"{host}:{port}\n")
    raise ConnectionRefusedError(f"offline test: the kernel may not reach {host}:{port}")


_getaddrinfo = socket.getaddrinfo
_connect = socket.socket.connect
_connect_ex = socket.socket.connect_ex


def getaddrinfo(host, port, *args, **kwargs):
    if isinstance(host, bytes):
        host = host.decode("idna")
    if host is not None and not _is_local(host):
        _refuse(host, port)
    return _getaddrinfo(host, port, *args, **kwargs)


def _checked(address, family):
    if family in (socket.AF_INET, socket.AF_INET6) and not _is_local(address[0]):
        _refuse(address[0], address[1])


def connect(self, address):
    _checked(address, self.family)
    return _connect(self, address)


def connect_ex(self, address):
    _checked(address, self.family)
    return _connect_ex(self, address)


socket.getaddrinfo = getaddrinfo
socket.socket.connect = connect
socket.socket.connect_ex = connect_ex

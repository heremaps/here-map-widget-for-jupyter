#!/usr/bin/env python3

###############################################################################
#
# Copyright (c) 2026 HERE Europe B.V.
#
# SPDX-License-Identifier: MIT
# License-Filename: LICENSE
#
###############################################################################

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

PLACEHOLDER_ONLY_FILES = (
    Path("examples/credentials.properties.txt"),
    Path("examples/migration/credentials.properties.txt"),
    Path("examples/here_search_logs/credentials.txt"),  # AWS keys, in the format of ~/.aws/credentials
)

SECRET_KEYS = {
    "here.api.key",
    "apikey",
    "here.access.key.id",
    "here.access.key.secret",
    "aws_access_key_id",
    "aws_secret_access_key",
    "aws_session_token",
}
TOKEN_ENDPOINT_KEY = "here.token.endpoint.url"

CREDENTIAL_PATHS = (
    "credentials.properties.txt",
    "credentials.properties",
    ".credentials.properties",
)

ENV_VARS = (
    "HERE_API_KEY",
    "API_KEY",
    "LS_API_KEY",
    "HERE_ACCESS_KEY_ID",
    "HERE_ACCESS_KEY_SECRET",
)


def fail(message: str) -> None:
    print(message, file=sys.stderr)
    raise SystemExit(1)


def parse_line(line: str) -> tuple[str, str] | None:
    stripped = line.strip()
    if not stripped or stripped.startswith(("#", "[")):  # a comment, or the [default] section of an AWS file
        return None
    if "=" not in line:
        return ("", stripped)
    key, value = line.split("=", 1)
    return key.strip(), value.strip()


def check_placeholder_file(path: Path, text: str | None = None) -> None:
    """Fails unless ``path`` holds placeholders only. ``text``, if given, is checked instead of the file on disk (the
    version of it that is staged for a commit)."""
    if text is None:
        if not path.is_file():
            return
        text = path.read_text(encoding="utf-8")
    for raw in text.splitlines():
        parsed = parse_line(raw)
        if parsed is None:
            continue
        key, value = parsed
        if key in SECRET_KEYS:
            if value != "...":
                fail(f"error: {path} must only contain placeholder values ('...'):")
        elif key == TOKEN_ENDPOINT_KEY:
            if not value or value == "...":
                fail(f"error: {path} has an invalid {TOKEN_ENDPOINT_KEY} value:\n{raw}")
        else:
            fail(f"error: {path} contains an unsupported credential line:\n{raw}")


def candidate_files() -> list[Path]:
    cwd = Path.cwd()
    home = Path.home()
    result: list[Path] = []
    for base in (cwd, home, home / ".here", Path("/drive")):
        for name in CREDENTIAL_PATHS:
            result.append(base / name)
    return result


def run_discovery() -> int:
    found = False
    for path in candidate_files():
        if path.is_file():
            print(f"FOUND: {path}")
            found = True
    for var in ENV_VARS:
        value = os.getenv(var, "")
        if value and value != "...":
            print(f"FOUND ENV: {var}")
            found = True
    if not found:
        print("No credentials found.")
        return 1
    return 0


# The secrets a CI job may hold while it builds the sites: none of them may end up in what is published.
SITE_SECRET_VARS = (*ENV_VARS, "XYZ_TOKEN")
SHORTEST_SECRET = 8  # shorter values (such as "..." or an empty variable) would match by chance


def _site_files(root: Path):
    """``(name, bytes)`` of every file under ``root``, and of the files inside its tar, gzip and zip archives (the
    xeus kernel packages, the Pyodide wheels)."""
    for path in sorted(p for p in root.rglob("*") if p.is_file()):
        data = path.read_bytes()
        yield str(path), data
        yield from _archive_members(str(path), data)


def _archive_members(name: str, data: bytes):
    import gzip
    import io
    import tarfile
    import zipfile

    if zipfile.is_zipfile(io.BytesIO(data)):
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            for member in archive.infolist():
                if not member.is_dir():
                    yield f"{name}!{member.filename}", archive.read(member)
        return
    try:
        with tarfile.open(fileobj=io.BytesIO(data)) as archive:
            for member in archive.getmembers():
                extracted = archive.extractfile(member) if member.isfile() else None
                if extracted is not None:
                    yield f"{name}!{member.name}", extracted.read()
        return
    except tarfile.TarError:
        pass
    if data[:2] == b"\x1f\x8b":
        try:
            yield f"{name}!", gzip.decompress(data)
        except OSError:
            pass


def check_site(root: Path) -> None:
    """Fails when the site under ``root`` ships a credentials file that is not a placeholder, or holds the value of a
    secret set in this environment (``SITE_SECRET_VARS``). The values are never printed."""
    if not root.is_dir():
        fail(f"error: no site at {root}")
    secrets = {var: os.environ[var].encode() for var in SITE_SECRET_VARS if len(os.getenv(var, "")) >= SHORTEST_SECRET}
    for path in sorted(p for p in root.rglob("*") if p.name in CREDENTIAL_PATHS):
        check_placeholder_file(path)
    leaks = sorted(
        {f"{name}: {var}" for name, data in _site_files(root) for var, value in secrets.items() if value in data}
    )
    if leaks:
        fail("error: the site holds the value of a secret:\n" + "\n".join(leaks))
    print(f"{root}: no credential, {len(secrets)} secret(s) of the environment looked for")


def check_staged() -> None:
    """The placeholder check on the staged version of each placeholder file: what the commit takes, whatever the
    working file holds now."""
    import subprocess

    for path in PLACEHOLDER_ONLY_FILES:
        staged = subprocess.run(["git", "show", f":{path.as_posix()}"], check=False, capture_output=True, text=True)
        if staged.returncode == 0:  # not in the index: nothing to commit
            check_placeholder_file(path, staged.stdout)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--placeholder-only", action="store_true")
    parser.add_argument("--staged", action="store_true", help="with --placeholder-only: check the staged versions")
    parser.add_argument("--site", type=Path, help="a built site (JupyterLite, docs) to scan before it is published")
    args = parser.parse_args()
    if args.site:
        check_site(args.site)
        return 0
    if args.placeholder_only and args.staged:
        check_staged()
        return 0
    if args.placeholder_only:
        for path in PLACEHOLDER_ONLY_FILES:
            check_placeholder_file(path)
        return 0
    return run_discovery()


if __name__ == "__main__":
    raise SystemExit(main())

###############################################################################
#
# Copyright (c) 2026 HERE Europe B.V.
#
# SPDX-License-Identifier: MIT
# License-Filename: LICENSE
#
###############################################################################

"""The credential files of the repository hold placeholders only (scripts/check_credentials.py, run by the pre-commit
hook and by CI)."""

import pytest

from scripts.check_credentials import PLACEHOLDER_ONLY_FILES, check_placeholder_file

AWS_TEMPLATE = "[default]\naws_access_key_id = ...\naws_secret_access_key = ...\n"


def test_the_tracked_placeholder_files_hold_placeholders_only():
    for path in PLACEHOLDER_ONLY_FILES:
        check_placeholder_file(path)


def test_an_aws_credentials_template_passes(tmp_path):
    path = tmp_path / "credentials.txt"
    path.write_text(AWS_TEMPLATE, encoding="utf-8")
    check_placeholder_file(path)


@pytest.mark.parametrize(
    "line",
    [
        "aws_access_key_id = AKIAFAKEFAKEFAKEFAKE",
        "aws_secret_access_key = not-a-real-secret",
        "aws_session_token = not-a-real-token",
    ],
)
def test_an_aws_key_in_a_placeholder_file_is_refused(tmp_path, line):
    path = tmp_path / "credentials.txt"
    path.write_text(AWS_TEMPLATE + line + "\n", encoding="utf-8")
    with pytest.raises(SystemExit):
        check_placeholder_file(path)


def _site(tmp_path, files):
    import io
    import tarfile
    import zipfile

    root = tmp_path / "public"
    for name, content in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        if name.endswith(".tar.gz"):
            buffer = io.BytesIO()
            with tarfile.open(fileobj=buffer, mode="w:gz") as archive:
                info = tarfile.TarInfo("lib/python3.13/site-packages/x.py")
                info.size = len(content)
                archive.addfile(info, io.BytesIO(content))
            path.write_bytes(buffer.getvalue())
        elif name.endswith(".whl"):
            with zipfile.ZipFile(path, "w") as archive:
                archive.writestr("x/y.py", content)
        else:
            path.write_bytes(content)
    return root


SECRET = "not-a-real-key-0123456789"


@pytest.mark.parametrize(
    "files",
    [
        {"xeus/files/demo.ipynb": f'"api_key": "{SECRET}"'.encode()},
        {"xeus/xeus-kernels/kernel_packages/mount_0.tar.gz": f"KEY = '{SECRET}'".encode()},
        {"pyodide/pypi/here_map_widget-3-py3-none-any.whl": SECRET.encode()},
    ],
    ids=["file", "tar.gz", "wheel"],
)
def test_a_site_holding_the_value_of_a_secret_of_the_environment_is_refused(tmp_path, monkeypatch, capsys, files):
    from scripts.check_credentials import check_site

    monkeypatch.setenv("LS_API_KEY", SECRET)
    with pytest.raises(SystemExit):
        check_site(_site(tmp_path, files))
    assert "LS_API_KEY" in capsys.readouterr().err
    assert SECRET not in capsys.readouterr().err


def test_a_clean_site_passes_and_a_shipped_credentials_file_must_hold_placeholders(tmp_path, monkeypatch):
    from scripts.check_credentials import check_site

    monkeypatch.setenv("LS_API_KEY", SECRET)
    monkeypatch.setenv("XYZ_TOKEN", "")
    template = b"here.api.key=...\nhere.token.endpoint.url=https://account.api.here.com/oauth2/token\n"
    check_site(_site(tmp_path, {"xeus/files/credentials.properties.txt": template, "docs/index.html": b"<html>"}))
    leaked = _site(tmp_path / "b", {"xeus/files/credentials.properties.txt": b"here.api.key=abc\n"})
    with pytest.raises(SystemExit):
        check_site(leaked)


def test_the_hook_checks_what_is_staged_not_what_is_in_the_working_file(tmp_path, monkeypatch):
    # A real value staged, then the working file put back to placeholders: the commit would take the real value.
    import subprocess

    from scripts.check_credentials import PLACEHOLDER_ONLY_FILES, check_staged

    path = PLACEHOLDER_ONLY_FILES[0]
    run = lambda *args: subprocess.run(["git", *args], cwd=tmp_path, check=True, capture_output=True)
    run("init", "-q")
    (tmp_path / path).parent.mkdir(parents=True)
    template = "here.api.key=...\nhere.token.endpoint.url=https://account.api.here.com/oauth2/token\n"
    (tmp_path / path).write_text("here.api.key=a-real-looking-key\n")
    run("add", path.as_posix())
    (tmp_path / path).write_text(template)
    monkeypatch.chdir(tmp_path)
    with pytest.raises(SystemExit):
        check_staged()
    run("add", path.as_posix())  # the placeholders staged: the commit is fine
    check_staged()

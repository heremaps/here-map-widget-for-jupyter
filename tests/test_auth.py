###############################################################################
#
# Copyright (c) 2026 HERE Europe B.V.
#
# SPDX-License-Identifier: MIT
# License-Filename: LICENSE
#
###############################################################################

import asyncio
import json
from unittest.mock import MagicMock, patch

import pytest

from here_map_widget.auth import Credentials

_HERE_CREDENTIAL_VARS = (
    "HERE_ACCESS_KEY_ID",
    "HERE_ACCESS_KEY_SECRET",
    "HERE_TOKEN_ENDPOINT_URL",
    "HERE_TOKEN_SCOPE",
)


def _clear_here_env(monkeypatch):
    """Remove HERE credential env vars so file-based or API_KEY credentials take precedence."""
    for var in _HERE_CREDENTIAL_VARS:
        monkeypatch.delenv(var, raising=False)


def _make_creds_file(tmp_path, monkeypatch, content):
    """Write a credentials file to tmp_path and fully isolate the search paths."""
    f = tmp_path / "credentials.properties"
    f.write_text(content)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("HOME", str(tmp_path))

    import here_map_widget.auth as auth_module

    class _PatchedPath(type(tmp_path)):
        @classmethod
        def home(cls):
            return tmp_path

    monkeypatch.setattr(auth_module, "Path", _PatchedPath)
    _clear_here_env(monkeypatch)
    return f


@pytest.fixture()
def creds_file_with_scope(tmp_path, monkeypatch):
    return _make_creds_file(
        tmp_path,
        monkeypatch,
        (
            "here.access.key.id=dummy_id\n"
            "here.access.key.secret=dummy_secret\n"
            "here.token.endpoint.url=https://example.com/oauth2/token\n"
            "here.token.scope=hrn:here:authorization::project/1234:read\n"
        ),
    )


@pytest.fixture()
def creds_file_no_scope(tmp_path, monkeypatch):
    return _make_creds_file(
        tmp_path,
        monkeypatch,
        (
            "here.access.key.id=dummy_id\n"
            "here.access.key.secret=dummy_secret\n"
            "here.token.endpoint.url=https://example.com/oauth2/token\n"
        ),
    )


def _mock_https_connection(expected_status=200, token_payload=None, capture=None):
    if token_payload is None:
        token_payload = {"accessToken": "abc", "expiresIn": 3600}
    mock_conn = MagicMock()
    mock_resp = MagicMock()
    mock_resp.status = expected_status
    mock_resp.read.return_value = json.dumps(token_payload).encode()

    def request(method, path, body=None, headers=None):
        if capture is not None:
            capture["method"] = method
            capture["path"] = path
            capture["body"] = body
            capture["headers"] = headers

    mock_conn.request.side_effect = request
    mock_conn.getresponse.return_value = mock_resp
    return mock_conn


@patch("here_map_widget.auth.http.client.HTTPSConnection")
def test_token_scope_included(mock_https, creds_file_with_scope):
    capture = {}
    mock_https.return_value = _mock_https_connection(capture=capture)

    creds = Credentials()
    token = creds.token

    sent_body = json.loads(capture["body"])
    assert sent_body["scope"] == "hrn:here:authorization::project/1234:read"
    assert sent_body["clientId"] == "dummy_id"
    assert token == "abc"


@patch("here_map_widget.auth.http.client.HTTPSConnection")
def test_token_scope_optional(mock_https, creds_file_no_scope):
    capture = {}
    mock_https.return_value = _mock_https_connection(capture=capture)

    creds = Credentials()
    token = creds.token

    sent_body = json.loads(capture["body"])
    assert "scope" not in sent_body
    assert sent_body["clientId"] == "dummy_id"
    assert token == "abc"


@patch("here_map_widget.auth.http.client.HTTPSConnection")
def test_token_raises_runtime_error_on_non_200(mock_https, creds_file_no_scope):
    mock_https.return_value = _mock_https_connection(expected_status=401, token_payload={"error": "unauthorized"})
    creds = Credentials()
    with pytest.raises(RuntimeError, match="Token request failed 401"):
        _ = creds.token


@patch("here_map_widget.auth.http.client.HTTPSConnection")
def test_expires_caching(mock_https, creds_file_no_scope):
    mock_https.return_value = _mock_https_connection(token_payload={"accessToken": "abc", "expiresIn": 7200})
    creds = Credentials()
    token1 = creds.token
    token2 = creds.token
    assert token1 == token2 == "abc"
    mock_https.return_value.request.assert_called_once()


@patch("here_map_widget.auth.http.client.HTTPSConnection")
def test_schedule_refresh_called(mock_https, creds_file_no_scope):
    mock_https.return_value = _mock_https_connection(token_payload={"accessToken": "abc", "expiresIn": 3600})
    creds = Credentials()
    token = creds.token
    assert token == "abc"
    assert creds._expires is not None
    assert creds._refresh_handle is not None or creds._refresh_timer is not None


@patch("here_map_widget.auth.http.client.HTTPSConnection")
def test_the_refresh_timer_gets_a_function_that_fetches_a_new_token_when_it_fires(mock_https, creds_file_no_scope):
    # Without an event loop the refresh is a threading.Timer: it must be given something to call, not the token string.
    mock_https.return_value = _mock_https_connection(token_payload={"accessToken": "abc", "expiresIn": 3600})
    creds = Credentials()
    assert creds.token == "abc"
    timer = creds._refresh_timer
    assert timer is not None
    timer.cancel()
    assert callable(timer.function)
    creds._expires = None  # as when the timer fires, 30 minutes before the token expires
    mock_https.return_value = _mock_https_connection(token_payload={"accessToken": "def", "expiresIn": 3600})
    timer.function()
    assert creds._token == "def"
    creds._cancel_refresh()


@pytest.mark.asyncio
@patch("here_map_widget.auth.http.client.HTTPSConnection")
async def test_inside_an_event_loop_the_refresh_runs_the_token_property_in_an_executor(mock_https, creds_file_no_scope):
    mock_https.return_value = _mock_https_connection(token_payload={"accessToken": "abc", "expiresIn": 3600})
    creds = Credentials()
    assert creds.token == "abc"
    handle = creds._refresh_handle
    assert handle is not None
    refresh = handle._callback  # what the loop calls when the delay is over
    handle.cancel()
    creds._expires = None
    mock_https.return_value = _mock_https_connection(token_payload={"accessToken": "def", "expiresIn": 3600})
    loop = asyncio.get_running_loop()
    given = []
    run_in_executor = loop.run_in_executor
    loop.run_in_executor = lambda executor, func, *args: given.append(func) or run_in_executor(executor, func, *args)
    try:
        refresh()
        await asyncio.sleep(0.2)
    finally:
        loop.run_in_executor = run_in_executor
    assert len(given) == 1 and callable(given[0])  # the fetch runs in the executor, not in the loop's thread
    assert creds._token == "def"
    creds._cancel_refresh()


@patch("here_map_widget.auth.http.client.HTTPSConnection")
def test_schedule_refresh_not_called_when_cached(mock_https, creds_file_no_scope):
    mock_https.return_value = _mock_https_connection(token_payload={"accessToken": "abc", "expiresIn": 7200})
    creds = Credentials()
    token1 = creds.token
    expires_after_first = creds._expires
    token2 = creds.token
    assert token1 == token2 == "abc"
    assert creds._expires == expires_after_first
    mock_https.return_value.request.assert_called_once()


def test_token_returns_none_without_credentials(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("HOME", str(tmp_path))
    _clear_here_env(monkeypatch)
    creds = Credentials()
    assert creds.token is None


def test_api_key_from_env(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("HOME", str(tmp_path))
    _clear_here_env(monkeypatch)
    monkeypatch.setenv("HERE_API_KEY", "test_key_123")
    creds = Credentials()
    assert creds.api_key == "test_key_123"


def test_api_key_from_ls_api_key_env(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("HOME", str(tmp_path))
    _clear_here_env(monkeypatch)
    monkeypatch.delenv("HERE_API_KEY", raising=False)
    monkeypatch.delenv("API_KEY", raising=False)
    monkeypatch.setenv("LS_API_KEY", "ls_key_789")
    creds = Credentials()
    assert creds.api_key == "ls_key_789"


def test_ls_api_key_is_lowest_priority(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("HOME", str(tmp_path))
    _clear_here_env(monkeypatch)
    monkeypatch.setenv("LS_API_KEY", "ls_key_789")
    monkeypatch.setenv("HERE_API_KEY", "here_key_123")
    creds = Credentials()
    assert creds.api_key == "here_key_123"


def test_api_key_from_file(tmp_path, monkeypatch):
    _make_creds_file(tmp_path, monkeypatch, "here.api.key=file_key_456\n")
    creds = Credentials()
    assert creds.api_key == "file_key_456"


TEMPLATE = (
    "here.token.endpoint.url=https://account.api.here.com/oauth2/token\n"
    "here.access.key.id=...\nhere.access.key.secret=...\nhere.api.key=...\n"
)


@pytest.mark.parametrize("file", [None, TEMPLATE], ids=["no file", "the placeholder template"])
def test_oauth_values_in_the_environment_are_used_when_no_file_gives_them(tmp_path, monkeypatch, file):
    _make_creds_file(tmp_path, monkeypatch, file or "")
    if file is None:
        (tmp_path / "credentials.properties").unlink()
    monkeypatch.setenv("HERE_ACCESS_KEY_ID", "env-id")
    monkeypatch.setenv("HERE_ACCESS_KEY_SECRET", "env-secret")
    creds = Credentials()
    assert (creds._access_key_id, creds._access_key_secret) == ("env-id", "env-secret")
    assert creds._url == Credentials.default_auth_url


def test_a_file_with_oauth_values_and_the_key_left_as_placeholder_keeps_its_oauth_values(tmp_path, monkeypatch):
    _make_creds_file(
        tmp_path,
        monkeypatch,
        "here.access.key.id=file-id\nhere.access.key.secret=file-secret\nhere.api.key=...\n"
        "here.token.endpoint.url=https://example.com/oauth2/token\n",
    )
    for var in ("HERE_API_KEY", "API_KEY", "LS_API_KEY"):
        monkeypatch.delenv(var, raising=False)
    creds = Credentials()
    assert (creds._access_key_id, creds._access_key_secret, creds._url) == (
        "file-id",
        "file-secret",
        "https://example.com/oauth2/token",
    )
    assert creds.api_key is None

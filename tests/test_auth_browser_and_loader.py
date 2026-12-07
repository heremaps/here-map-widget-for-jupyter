###############################################################################
#
# Copyright (c) 2026 HERE Europe B.V.
#
# SPDX-License-Identifier: MIT
# License-Filename: LICENSE
#
###############################################################################

"""The browser side of ``Credentials`` (the token fetched with ``pyfetch``, the config a CredentialsLoader hands over)
and the CredentialsLoader widget's reading of a dropped file. No network: the fetches are fakes."""

import json
import subprocess
from pathlib import Path

import pytest

from here_map_widget import lite
from here_map_widget.auth import Credentials
from here_map_widget.credentials import CredentialsLoader

FULL = {
    "here.token.endpoint.url": "https://account.example/oauth2/token",
    "here.access.key.id": "an-id",
    "here.access.key.secret": "a-secret",
    "here.api.key": "a-key",
}


KEY_ONLY = {
    "here.token.endpoint.url": "",
    "here.access.key.id": "",
    "here.access.key.secret": "",
    "here.api.key": "a-key",
}
DEFAULT_URL = "https://account.api.here.com/oauth2/token"

# One case per rule of hasValidActiveConfig (credentials_loader_logic.js): what the file says, and the config.
CASES = {
    "key only": ("here.api.key=a-key", KEY_ONLY),
    "old key name": ("apikey=a-key", KEY_ONLY),
    "key and oauth, no endpoint": (
        "here.api.key=a-key\nhere.access.key.id=an-id\nhere.access.key.secret=a-secret",
        {**FULL, "here.token.endpoint.url": DEFAULT_URL},
    ),
    "all four": ("\n".join(f"{k}={v}" for k, v in FULL.items()), FULL),
    "no key": ("here.access.key.id=an-id\nhere.access.key.secret=a-secret", {}),
    "half of oauth": ("here.api.key=a-key\nhere.access.key.id=an-id", {}),
    "endpoint without oauth": ("here.api.key=a-key\nhere.token.endpoint.url=https://account.example/oauth2/token", {}),
    "placeholder secret": ("here.api.key=a-key\nhere.access.key.id=an-id\nhere.access.key.secret=...", {}),
    "template": ("\n".join(f"{k}=..." for k in FULL), {}),
}


@pytest.fixture()
def nothing_found(tmp_path, monkeypatch):
    """Credentials() with no file and no variable to read."""
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("HOME", str(tmp_path))
    for var in ("HERE_API_KEY", "API_KEY", "LS_API_KEY", "HERE_ACCESS_KEY_ID", "HERE_ACCESS_KEY_SECRET"):
        monkeypatch.delenv(var, raising=False)
    import here_map_widget.auth as auth_module

    class _Home(type(tmp_path)):
        @classmethod
        def home(cls):
            return tmp_path

    monkeypatch.setattr(auth_module, "Path", _Home)


class _Response:
    def __init__(self, status, payload):
        self.status, self._payload = status, payload

    async def json(self):
        return self._payload

    async def text(self):
        return json.dumps(self._payload)


def _fake_fetch(monkeypatch, *responses):
    calls = []

    async def pyfetch(url, **options):
        calls.append((url, options))
        return responses[len(calls) - 1]

    monkeypatch.setattr(lite, "pyfetch", pyfetch)
    monkeypatch.setattr("sys.platform", "emscripten")
    return calls


# Credentials.active_config / apply_active_config: what a CredentialsLoader hands over ----------------------------


def test_the_active_config_is_given_once_there_is_a_key(nothing_found):
    credentials = Credentials()
    assert credentials.active_config == {}
    credentials.apply_active_config(FULL)
    assert credentials.active_config == FULL
    assert credentials.api_key == "a-key"


def test_a_config_with_only_a_key_sets_the_key_and_no_oauth(nothing_found):
    credentials = Credentials()
    credentials.apply_active_config({"apikey": "only-a-key", "here.access.key.id": "..."})
    assert credentials.api_key == "only-a-key"
    assert credentials.token is None  # no secret: no OAuth
    credentials.apply_active_config({**FULL, "here.access.key.secret": "..."})  # a placeholder is not a secret
    assert credentials.active_config == {**KEY_ONLY, "here.api.key": "a-key"}  # the key alone is a config


def test_new_oauth_values_drop_the_cached_token_and_the_same_ones_keep_it(nothing_found):
    credentials = Credentials()
    credentials.apply_active_config(FULL)
    credentials._token, credentials._expires = "cached", "later"
    credentials.apply_active_config(FULL)
    assert (credentials._token, credentials._expires) == ("cached", "later")
    credentials.apply_active_config({**FULL, "here.access.key.secret": "another-secret"})
    assert (credentials._token, credentials._expires) == (None, None)


# Credentials.atoken: the browser (Pyodide, JupyterLite) fetches the token with pyfetch --------------------------


@pytest.mark.asyncio
async def test_in_the_browser_the_token_is_fetched_with_pyfetch_once_and_then_cached(nothing_found, monkeypatch):
    calls = _fake_fetch(monkeypatch, _Response(200, {"accessToken": "tok", "expiresIn": 3600}))
    credentials = Credentials()
    credentials.apply_active_config(FULL)
    assert await credentials.atoken == "tok"
    assert await credentials.atoken == "tok"
    assert len(calls) == 1
    url, options = calls[0]
    assert url == FULL["here.token.endpoint.url"]
    assert options["method"] == "POST" and options["headers"]["Authorization"].startswith("OAuth ")
    assert json.loads(options["body"])["grantType"] == "client_credentials"
    credentials._cancel_refresh()


@pytest.mark.asyncio
async def test_a_refused_token_request_in_the_browser_says_why(nothing_found, monkeypatch):
    _fake_fetch(monkeypatch, _Response(401, {"error": "invalid_client"}))
    credentials = Credentials()
    credentials.apply_active_config(FULL)
    with pytest.raises(RuntimeError, match="Token request failed 401.*invalid_client"):
        await credentials.atoken


@pytest.mark.asyncio
async def test_the_async_token_is_none_without_a_secret_and_refused_outside_the_browser(nothing_found):
    credentials = Credentials()
    assert await credentials.atoken is None
    credentials.apply_active_config(FULL)
    with pytest.raises(RuntimeError, match="Pyodide"):
        await credentials.atoken


def test_a_refused_token_request_outside_the_browser_says_why(nothing_found, monkeypatch):
    class _Connection:
        def __init__(self, host):
            pass

        def request(self, *args, **kwargs):
            pass

        def getresponse(self):
            class _Answer:
                status = 403

                def read(self):
                    return b'{"error": "forbidden"}'

            return _Answer()

    monkeypatch.setattr("here_map_widget.auth.http.client.HTTPSConnection", _Connection)
    credentials = Credentials()
    credentials.apply_active_config(FULL)
    with pytest.raises(RuntimeError, match="Token request failed 403.*forbidden"):
        _ = credentials.token


# CredentialsLoader: the file dropped on the widget -------------------------------------------------------------


def _drop(loader, text):
    loader._raw_text_sync = text


def test_a_dropped_credentials_file_becomes_the_active_config():
    loader = CredentialsLoader()
    _drop(loader, "\n".join(f"{k}={v}" for k, v in FULL.items()))
    assert loader.active_config == FULL
    assert loader._flash_error == 0


def test_apikey_is_read_as_here_api_key():
    loader = CredentialsLoader()
    lines = [f"{k}={v}" for k, v in FULL.items() if k != "here.api.key"] + ["apikey=old-name"]
    _drop(loader, "\n".join(lines))
    assert loader.active_config["here.api.key"] == "old-name"


@pytest.mark.parametrize(
    "text",
    [
        "here.access.key.id=an-id\n",  # no API key, half of OAuth
        "\n".join(f"{k}=..." for k in FULL),  # an unfilled template
        "[section\nbroken",  # not a properties file
    ],
    ids=["incomplete", "template", "unreadable"],
)
def test_a_dropped_file_that_is_not_complete_flashes_and_changes_nothing(text):
    loader = CredentialsLoader()
    _drop(loader, text)
    assert loader._flash_error == 1
    assert loader.active_config == {}


def test_clearing_the_dropped_text_changes_nothing():
    loader = CredentialsLoader()
    _drop(loader, "\n".join(f"{k}={v}" for k, v in FULL.items()))
    _drop(loader, "")
    assert loader.active_config == FULL
    assert loader._flash_error == 0


@pytest.mark.parametrize("text, config", CASES.values(), ids=CASES.keys())
def test_a_dropped_file_gives_the_config_the_rule_says(text, config):
    loader = CredentialsLoader()
    _drop(loader, text)
    assert loader.active_config == config
    assert loader._flash_error == (0 if config else 1)


def test_the_frontend_and_python_accept_the_same_files():
    """The frontend checks a file before it hands it to Python: both must say yes and no to the same files."""
    logic = Path(__file__).parent.parent / "src/here_map_widget/js/credentials_loader_logic.js"
    script = f"const l = require({json.dumps(str(logic))}); const cases = {json.dumps([t for t, _ in CASES.values()])};"
    script += "console.log(JSON.stringify(cases.map((t) => l.isValidCredentials(t))));"
    frontend = json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout)
    python = [bool(Credentials.checked_config(Credentials.parse_properties_text(t))) for t, _ in CASES.values()]
    assert frontend == python == [bool(config) for _, config in CASES.values()]


def test_a_file_with_both_key_names_gives_here_api_key_as_the_loader_and_the_frontend_do(nothing_found, tmp_path):
    (tmp_path / "credentials.properties").write_text("apikey=old-name\nhere.api.key=new-name\n")
    assert Credentials().api_key == "new-name"
    assert (
        Credentials.checked_config(Credentials.parse_properties_text("apikey=old-name\nhere.api.key=new-name"))[
            "here.api.key"
        ]
        == "new-name"
    )

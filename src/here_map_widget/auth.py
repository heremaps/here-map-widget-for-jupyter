# Copyright (C) 2019-2024 HERE Europe B.V.
# SPDX-License-Identifier: MIT

import asyncio
import base64
import hashlib
import hmac
import http.client
import json
import os
import sys
import time
import urllib.parse
import uuid
from collections.abc import Mapping
from configparser import ConfigParser
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    import threading


class Credentials:
    """Credential and token provider for HERE API requests.

    The class resolves credentials from environment variables and/or local
    credentials files, then exposes either an API key or OAuth access token.
    Token values are cached and refreshed before expiration.

    The API key and the OAuth credentials are looked up separately, as the Credentials page of the documentation
    says: the API key never comes from the OAuth credentials.

    :ivar str default_auth_url: Default OAuth token endpoint.
    """

    default_auth_url = "https://account.api.here.com/oauth2/token"

    @staticmethod
    def is_unset_value(value: str | None) -> bool:
        """True if a credential value is missing or still the file's unfilled "..." placeholder."""
        return not value or value == "..."

    @staticmethod
    def parse_properties_text(raw: str) -> dict[str, str]:
        """Parse "key = value" .properties text into a lowercase-keyed dict.

        Shared by ``_config`` (reading a local credentials file) and
        ``CredentialsLoader`` (a browser-uploaded file), so both go through
        the exact same parsing rules instead of keeping separate copies that
        can drift out of sync.
        """
        config = ConfigParser()
        config.read_string("[DEFAULT]\n" + raw)
        return dict(config["DEFAULT"])

    def __init__(self) -> None:
        self._api_key: str | None = None
        self._token: str | None = None
        self._expires: datetime | None = None
        self._access_key_id: str | None = None
        self._access_key_secret: str | None = None
        self._url: str | None = None
        self._scope: str | None = None
        self._refresh_handle: asyncio.TimerHandle | None = None
        self._refresh_timer: threading.Timer | None = None
        self._config()

    @property
    async def atoken(self) -> str | None:
        """Return an OAuth access token using the async transport.

        This path is intended for browser runtimes (Pyodide/JupyterLite).
        The token is cached in memory and refreshed when close to expiry.

        :return: OAuth access token, or ``None`` when OAuth credentials are unavailable.
        :rtype: str | None
        """
        if not self._access_key_secret:
            return None
        now = datetime.now(UTC)
        if self._expires is None or self._expires < now + timedelta(seconds=1800):
            token_dict = await self._aretrieve_token()
            self._token = token_dict.get("accessToken") or token_dict.get("access_token")
            expires_in = token_dict.get("expiresIn") or token_dict.get("expires_in")
            seconds = int(expires_in)
            self._expires = now + timedelta(seconds=seconds)
            self._schedule_refresh(seconds, use_async=True)
        return self._token

    @property
    def token(self) -> str | None:
        """Return an OAuth access token using the synchronous transport.

        This path is intended for standard CPython runtimes.
        The token is cached in memory and refreshed when close to expiry.

        :return: OAuth access token, or ``None`` when OAuth credentials are unavailable.
        :rtype: str | None
        """
        if not self._access_key_secret:
            return None
        now = datetime.now(UTC)
        if self._expires is None or self._expires < now + timedelta(seconds=1800):
            token_dict = self._retrieve_token()
            self._token = token_dict.get("accessToken") or token_dict.get("access_token")
            expires_in = token_dict.get("expiresIn") or token_dict.get("expires_in")
            seconds = int(expires_in)
            self._expires = now + timedelta(seconds=seconds)
            self._schedule_refresh(seconds, use_async=False)
        return self._token

    @property
    def api_key(self) -> str | None:
        """The HERE API key found, or ``None``: the only credential ``Map`` uses."""
        return self._api_key

    @classmethod
    def checked_config(cls, values: Mapping[str, str]) -> dict[str, str]:
        """The credentials-loader config of ``values``, or ``{}`` when they do not make one.

        The rule of ``hasValidActiveConfig`` in ``credentials_loader_logic.js``: the API key (``here.api.key`` or
        ``apikey``) is required; the OAuth id and secret come both or not at all, and a token endpoint only with them.
        Given the OAuth values without an endpoint, the config has the default one. A ``...`` placeholder is no value.
        """

        def given(key: str) -> str:
            value = values.get(key) or ""
            return "" if cls.is_unset_value(value) else value

        api_key = given("here.api.key") or given("apikey")
        key_id, secret, url = (
            given("here.access.key.id"),
            given("here.access.key.secret"),
            given("here.token.endpoint.url"),
        )
        if not api_key or bool(key_id) != bool(secret) or (url and not key_id):
            return {}
        return {
            "here.token.endpoint.url": (url or cls.default_auth_url) if key_id else "",
            "here.access.key.id": key_id,
            "here.access.key.secret": secret,
            "here.api.key": api_key,
        }

    @property
    def active_config(self) -> dict[str, str]:
        """The credentials-loader config of what was found (see ``checked_config``), or ``{}``."""
        return self.checked_config(
            {
                "here.token.endpoint.url": self._url or "",
                "here.access.key.id": self._access_key_id or "",
                "here.access.key.secret": self._access_key_secret or "",
                "here.api.key": self._api_key or "",
            }
        )

    def apply_active_config(self, active_config: Mapping[str, str]) -> None:
        """Update credentials from a validated credentials-loader config mapping."""
        file_config = {str(k).lower(): str(v) for k, v in active_config.items()}
        url = file_config.get("here.token.endpoint.url") or self.default_auth_url
        access_key_id = file_config.get("here.access.key.id")
        access_key_secret = file_config.get("here.access.key.secret")
        scope = file_config.get("here.token.scope")
        api_key = file_config.get("here.api.key") or file_config.get("apikey")

        if not self.is_unset_value(api_key):
            self._api_key = api_key

        if not (url and access_key_id and access_key_secret):
            return
        if self.is_unset_value(access_key_id) or self.is_unset_value(access_key_secret):
            return

        changed = (
            self._url != url
            or self._access_key_id != access_key_id
            or self._access_key_secret != access_key_secret
            or self._scope != scope
        )
        self._url = url
        self._access_key_id = access_key_id
        self._access_key_secret = access_key_secret
        self._scope = scope
        if changed:
            self._cancel_refresh()
            self._token = None
            self._expires = None

    def _config(self) -> None:
        """Load configuration from environment variables or credentials file.

        Credentials files are searched across several directories
        (JupyterLite ``/drive``, current working directory, user home,
        ``~/.here/``) and under several conventional names.
        """
        filenames = ["credentials.properties.txt", "credentials.properties", ".credentials.properties"]
        search_dirs = [
            Path("/drive"),
            Path.cwd(),
            Path(""),
            Path.home(),
            Path(os.environ.get("HOME", "")) / ".here",
        ]
        search_dirs.extend(Path.cwd().parents[:2])
        paths = [d / fname for d in search_dirs for fname in filenames]
        # The first file with a real key gives the key, the first with real OAuth values gives those; a placeholder
        # ("...", as in an unfilled template) counts as missing. What no file gives comes from the environment.
        for path in paths:
            if not path.exists():
                continue
            file_config = self.parse_properties_text(path.read_text())
            api_key = file_config.get("here.api.key") or file_config.get("apikey")
            if self._api_key is None and not self.is_unset_value(api_key):
                self._api_key = api_key
            if self._take_oauth(file_config):
                break
        if self._api_key is None:
            self._api_key = os.getenv("HERE_API_KEY") or os.getenv("API_KEY") or os.getenv("LS_API_KEY") or None
        if self._access_key_secret is None:
            self._take_oauth({})

    def _take_oauth(self, file_config: Mapping[str, str]) -> bool:
        """Takes the OAuth values of ``file_config``, each one completed from its environment variable when the file
        does not give it. Returns whether they were all there."""

        def value(key: str, variable: str) -> str | None:
            given = file_config.get(key)
            return os.getenv(variable) if self.is_unset_value(given) else given

        access_key_id = value("here.access.key.id", "HERE_ACCESS_KEY_ID")
        access_key_secret = value("here.access.key.secret", "HERE_ACCESS_KEY_SECRET")
        if self.is_unset_value(access_key_id) or self.is_unset_value(access_key_secret):
            return False
        self._url = (
            os.getenv("HERE_TOKEN_ENDPOINT_URL") or file_config.get("here.token.endpoint.url") or self.default_auth_url
        )
        self._access_key_id = access_key_id
        self._access_key_secret = access_key_secret
        self._scope = value("here.token.scope", "HERE_TOKEN_SCOPE")
        return True

    def _signature(self, url: str) -> dict[str, str]:
        oauth_nonce = uuid.uuid4().hex
        oauth_timestamp = str(int(time.time()))
        oauth_signature_method = "HMAC-SHA256"
        oauth_version = "1.0"
        params = {
            "oauth_consumer_key": self._access_key_id,
            "oauth_nonce": oauth_nonce,
            "oauth_signature_method": oauth_signature_method,
            "oauth_timestamp": oauth_timestamp,
            "oauth_version": oauth_version,
        }
        sorted_items = sorted(params.items())
        encoded_params = "&".join(
            f"{urllib.parse.quote(str(k), safe='')}={urllib.parse.quote(str(v), safe='')}" for k, v in sorted_items
        )
        base_string = "&".join(["POST", urllib.parse.quote(url, safe=""), urllib.parse.quote(encoded_params, safe="")])
        signing_key = f"{self._access_key_secret}&"
        digest = hmac.new(signing_key.encode(), base_string.encode(), hashlib.sha256).digest()
        signature = base64.b64encode(digest).decode()
        params["oauth_signature"] = signature
        return params

    def _build_auth_and_body(self) -> tuple[str, dict[str, str]]:
        params = self._signature(self._url)
        auth_header = "OAuth " + ", ".join(f'{k}="{urllib.parse.quote(str(v))}"' for k, v in params.items())
        body = {
            "grantType": "client_credentials",
            "clientId": self._access_key_id,
            "clientSecret": self._access_key_secret,
        }
        if self._scope:
            body["scope"] = self._scope
        return auth_header, body

    def _cancel_refresh(self) -> None:
        """Cancel any previously scheduled token refresh."""
        if self._refresh_handle is not None:
            self._refresh_handle.cancel()
            self._refresh_handle = None
        if self._refresh_timer is not None:
            self._refresh_timer.cancel()
            self._refresh_timer = None

    def _schedule_refresh(self, expires_in: int, use_async: bool = False) -> None:
        """Schedule a token refresh before expiration."""
        delay = max(expires_in - 1800, 0)
        if delay <= 0:
            return
        self._cancel_refresh()

        try:
            loop = asyncio.get_running_loop()
            if use_async:
                self._refresh_handle = loop.call_later(delay, lambda: asyncio.ensure_future(self.atoken))
            else:
                self._refresh_handle = loop.call_later(
                    delay,
                    lambda: asyncio.ensure_future(loop.run_in_executor(None, lambda: self.token)),
                )
        except RuntimeError:
            import threading

            # A function that reads the property when the timer fires, not the token read now.
            self._refresh_timer = threading.Timer(delay, lambda: self.token)
            self._refresh_timer.daemon = True
            self._refresh_timer.start()

    async def _aretrieve_token(self) -> Any:
        if sys.platform != "emscripten":
            raise RuntimeError("Async token only supported in Pyodide/emscripten.")

        from .lite import pyfetch

        auth_header, body = self._build_auth_and_body()

        # from js import JSON
        # body_json = JSON.stringify(to_js(body))
        body_json = json.dumps(body)

        resp = await pyfetch(
            self._url,
            method="POST",
            headers={"Content-Type": "application/json", "Authorization": auth_header},
            body=body_json,
            credentials="same-origin",
        )
        if not 200 <= resp.status < 300:
            text = await resp.text()
            raise RuntimeError(f"Token request failed {resp.status}: {text}")

        resp_json = await resp.json()
        resp_dict = resp_json.to_py() if hasattr(resp_json, "to_py") else resp_json
        return resp_dict

    def _retrieve_token(self) -> dict:
        auth_header, body = self._build_auth_and_body()
        body_json = json.dumps(body)
        parsed_url = urllib.parse.urlparse(self._url)
        conn = http.client.HTTPSConnection(parsed_url.netloc)
        headers = {"Content-Type": "application/json", "Authorization": auth_header}
        conn.request("POST", parsed_url.path, body=body_json, headers=headers)
        resp = conn.getresponse()
        resp_text = resp.read().decode()
        if resp.status != 200:
            raise RuntimeError(f"Token request failed {resp.status}: {resp_text}")
        token_dict = json.loads(resp_text)
        return token_dict

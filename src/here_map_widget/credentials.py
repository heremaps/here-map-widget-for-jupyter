###############################################################################
#
# Copyright (c) 2026 HERE Europe B.V.
#
# SPDX-License-Identifier: MIT
# License-Filename: LICENSE
#
###############################################################################

import configparser
import pathlib

import anywidget
import traitlets

from .auth import Credentials

_JS_DIR = pathlib.Path(__file__).parent / "js"

# credentials_loader_logic.js is prepended so the widget (and here_map.mjs's own
# credentials-file upload on its "waiting for an API key…" notice) share one
# tested implementation of the file-parsing/validation logic, rather than each
# keeping its own copy that can silently drift out of sync.
_CREDENTIALS_LOADER_ESM = (
    f"{(_JS_DIR / 'credentials_loader_logic.js').read_text()}\n{(_JS_DIR / 'credentials_loader.mjs').read_text()}"
)


class CredentialsLoader(anywidget.AnyWidget):
    _raw_text_sync = traitlets.Unicode("").tag(sync=True)
    _flash_error = traitlets.Int(0).tag(sync=True)
    active_config = traitlets.Dict({}).tag(sync=True)

    CREDENTIAL_KEYS = ("here.token.endpoint.url", "here.access.key.id", "here.access.key.secret", "here.api.key")

    _esm = _CREDENTIALS_LOADER_ESM

    _css = """
    .cred-container {
        display: inline-block;
    }
    .cred-upload-zone {
        border: 2px dashed #9c27b0;
        border-radius: 8px;
        padding: 4px 6px;
        background: #fdfaff;
        text-align: center;
        cursor: pointer;
        display: inline-block;
        line-height: 1;
        transition: all 0.2s ease;
    }
    .cred-upload-zone:hover {
        background: #f7f0fc;
        border-color: #7b1fa2;
    }
    """

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.observe(self._on_raw_text, names="_raw_text_sync")

    def _on_raw_text(self, change):
        raw = change["new"]
        if not raw:
            return
        try:
            file_config = Credentials.parse_properties_text(raw)
        except configparser.Error:
            self._flash_error += 1
            return
        # The same rule as the frontend's check of the file: an API key, with or without the OAuth values.
        result = Credentials.checked_config(file_config)
        if not result:
            self._flash_error += 1
            return
        self.active_config = result

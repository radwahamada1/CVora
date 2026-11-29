"""API keys live in Windows Credential Manager (via keyring), never in files,
settings, logs, or the database."""
from __future__ import annotations

import logging

log = logging.getLogger("cvora.secrets")
SERVICE = "CVora"


_ready = False


def _kr():
    global _ready
    import keyring
    if not _ready:
        try:
            from keyring.backends.Windows import WinVaultKeyring
            keyring.set_keyring(WinVaultKeyring())
        except Exception as e:  # not on Windows or backend missing: keep keyring's default
            log.warning("Windows credential backend unavailable: %s", e.__class__.__name__)
        _ready = True
    return keyring


def get_api_key(provider: str) -> str | None:
    try:
        return _kr().get_password(SERVICE, f"api-key:{provider}")
    except Exception as e:  # backend unavailable
        log.warning("credential store unavailable: %s", e.__class__.__name__)
        return None


def set_api_key(provider: str, key: str) -> None:
    _kr().set_password(SERVICE, f"api-key:{provider}", key.strip())


def delete_api_key(provider: str) -> None:
    try:
        _kr().delete_password(SERVICE, f"api-key:{provider}")
    except Exception:
        pass


def mask(key: str | None) -> str:
    if not key:
        return ""
    return key[:7] + "…" + key[-4:] if len(key) > 14 else "•" * 8

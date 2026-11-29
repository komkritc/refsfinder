"""Persistence for OpenAlex credentials using the app's local config file."""

import os
from pathlib import Path

from PyQt6.QtCore import QSettings

CONFIG_FILE = Path(__file__).resolve().parent / "RefsFinder.conf"

API_KEY_SETTING = "openalex_api_key"
IMPORTED_API_KEY_SETTING = "openalex_imported_api_key"
UI_TOKEN_SETTING = "openalex_ui_token"
COOKIES_SETTING = "openalex_browser_cookies"

IMPORTED_SETTINGS = (
    IMPORTED_API_KEY_SETTING,
    UI_TOKEN_SETTING,
    COOKIES_SETTING,
)


def _settings():
    return QSettings(str(CONFIG_FILE), QSettings.Format.IniFormat)


def _harden_file():
    try:
        if os.name == "posix" and CONFIG_FILE.exists():
            os.chmod(CONFIG_FILE, 0o600)
    except OSError:
        pass


def _read(key):
    _harden_file()
    return str(_settings().value(key, "") or "").strip()


def read_api_key():
    return _read(API_KEY_SETTING)


def read_or_seed_api_key(default=""):
    settings = _settings()
    if not settings.contains(API_KEY_SETTING):
        settings.setValue(API_KEY_SETTING, str(default or "").strip())
        settings.sync()
        _harden_file()
    return read_api_key()


def write_api_key(key):
    settings = _settings()
    settings.setValue(API_KEY_SETTING, str(key or "").strip())
    settings.sync()
    _harden_file()


def read_imported():
    return {
        "api_key": _read(IMPORTED_API_KEY_SETTING),
        "ui_token": _read(UI_TOKEN_SETTING),
        "cookies": _read(COOKIES_SETTING),
    }


def write_imported(api_key="", ui_token="", cookies=""):
    settings = _settings()
    settings.setValue(IMPORTED_API_KEY_SETTING, str(api_key or "").strip())
    settings.setValue(UI_TOKEN_SETTING, str(ui_token or "").strip())
    settings.setValue(COOKIES_SETTING, str(cookies or "").strip())
    settings.sync()
    _harden_file()


def clear_imported():
    settings = _settings()
    for key in IMPORTED_SETTINGS:
        settings.remove(key)
    settings.sync()
    _harden_file()

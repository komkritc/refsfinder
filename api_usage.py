"""Backend helpers for the OpenAlex API usage dashboard.

All network access, response parsing and quota calculations live here so the UI
only ever sees normalised, non-secret values.
"""

import base64
import json
import os
import re
import shlex
import time
from datetime import datetime, timezone

import requests

RATE_LIMIT_URL = "https://api.openalex.org/rate-limit"

ENDPOINT_LABELS = [
    ("singleton", "Singleton"),
    ("list", "List"),
    ("search", "Search"),
    ("search_rerank", "Search + Rerank"),
    ("rerank_extra", "Rerank Extra"),
    ("content", "Content"),
    ("semantic", "Semantic"),
    ("text", "Text"),
]

RATE_LIMIT_LABELS = [
    ("all_requests", "General requests per second"),
    ("searches_with_more_than_5_boolean_operators", "Searches with more than 5 Boolean operators"),
    ("filters_with_more_than_10_topic_or_concept_ids", "Filters with more than 10 topic/concept IDs"),
    ("semantic_search", "Semantic searches per second"),
]


def resolve_api_key(configured_key=""):
    """Use the configured key, falling back to the OPENALEX_API_KEY env var."""
    key = str(configured_key or "").strip()
    return key or os.environ.get("OPENALEX_API_KEY", "").strip()


def mask_api_key(key):
    """Return a display-safe value that never contains the complete key."""
    key = str(key or "").strip()
    if not key:
        return "Not configured"
    if len(key) <= 4:
        return "*" * len(key)
    return "*" * (len(key) - 4) + key[-4:]


def _as_float(value, default=0.0):
    if value is None or value == "":
        return default
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _as_int(value, default=0):
    return int(_as_float(value, default))


def fetch_usage(api_key, timeout=15, session=None):
    """Fetch live usage data. Returns (payload, error_message)."""
    key = resolve_api_key(api_key)
    if not key:
        return None, "No API key configured. Add one in Settings or set OPENALEX_API_KEY."

    client = session or requests
    try:
        response = client.get(
            RATE_LIMIT_URL,
            params={"fresh": "1"},
            headers={"Authorization": "Bearer " + key},
            timeout=timeout,
        )
    except requests.exceptions.Timeout:
        return None, "Request timed out while contacting OpenAlex."
    except requests.exceptions.ConnectionError:
        return None, "Could not connect to OpenAlex. Check your internet connection."
    except requests.exceptions.RequestException as exc:
        return None, "OpenAlex request failed: " + str(exc)

    status = response.status_code
    if status in (401, 403):
        return None, "OpenAlex rejected the API key (HTTP {}). Check the key in Settings.".format(status)
    if status == 429:
        return None, "OpenAlex rate limit reached (HTTP 429). Try again shortly."
    if status != 200:
        return None, "OpenAlex returned HTTP {}.".format(status)

    try:
        payload = response.json()
    except ValueError:
        return None, "OpenAlex returned a malformed response."

    if not isinstance(payload, dict) or not isinstance(payload.get("rate_limit"), dict):
        return None, "Unexpected response format from OpenAlex."
    return payload, None


def percentage(used, total):
    """Return a clamped 0-100 utilisation percentage."""
    total = _as_float(total)
    used = _as_float(used)
    if total <= 0:
        return 0.0
    return max(0.0, min(100.0, used / total * 100.0))


def calculate_insights(parsed):
    """Derive theoretical capacity estimates from parsed quota values."""
    credits_remaining = max(0, parsed["credits_remaining"])
    credit_costs = parsed.get("credit_costs", {})

    def capacity(endpoint):
        cost = _as_float(credit_costs.get(endpoint))
        return int(credits_remaining // cost) if cost > 0 else None

    return {
        "daily_budget_used_pct": percentage(parsed["daily_used_usd"], parsed["daily_budget_usd"]),
        "credits_used_pct": percentage(parsed["credits_used"], parsed["credits_limit"]),
        "estimated_searches": capacity("search"),
        "estimated_content_requests": capacity("content"),
        "estimated_semantic_searches": capacity("semantic"),
    }


def parse_usage(payload, api_key=""):
    """Normalise an OpenAlex rate-limit response into dashboard-ready values."""
    rate = payload.get("rate_limit") or {}
    per_second = rate.get("per_second_limits") or {}
    endpoint_costs = rate.get("endpoint_costs_usd") or {}
    credit_costs = rate.get("credit_costs") or {}

    daily_budget = _as_float(rate.get("daily_budget_usd"))
    daily_used = _as_float(rate.get("daily_used_usd"))
    credits_limit = _as_int(rate.get("credits_limit"))
    credits_used = _as_int(rate.get("credits_used"))

    keys = [key for key, _ in ENDPOINT_LABELS]
    keys += sorted(set(credit_costs) - set(keys))
    keys += sorted(set(endpoint_costs) - set(keys))
    labels = dict(ENDPOINT_LABELS)
    endpoints = [
        {
            "name": labels.get(key, key.replace("_", " ").title()),
            "cost_usd": _as_float(endpoint_costs.get(key)),
            "credits": _as_int(credit_costs.get(key)),
        }
        for key in keys
    ]

    raw_key = api_key or payload.get("api_key") or ""
    if "..." in str(raw_key):
        key_display = str(raw_key)
    else:
        key_display = mask_api_key(raw_key)

    parsed = {
        "api_key_masked": key_display,
        "is_grandfathered": bool(payload.get("is_grandfathered")),
        "daily_budget_usd": daily_budget,
        "daily_used_usd": daily_used,
        "daily_remaining_usd": _as_float(
            rate.get("daily_remaining_usd"), max(0.0, daily_budget - daily_used)
        ),
        "credits_limit": credits_limit,
        "credits_used": credits_used,
        "credits_remaining": _as_int(
            rate.get("credits_remaining"), max(0, credits_limit - credits_used)
        ),
        "prepaid_balance_usd": _as_float(rate.get("prepaid_balance_usd")),
        "prepaid_remaining_usd": _as_float(rate.get("prepaid_remaining_usd")),
        "onetime_credits_balance": _as_int(rate.get("onetime_credits_balance")),
        "onetime_credits_remaining": _as_int(rate.get("onetime_credits_remaining")),
        "resets_at": str(rate.get("resets_at") or ""),
        "resets_in_seconds": max(0, _as_int(rate.get("resets_in_seconds"))),
        "per_second_limits": {
            key: _as_int(per_second.get(key)) for key, _ in RATE_LIMIT_LABELS
        },
        "endpoint_costs": endpoints,
        "credit_costs": {key: _as_int(value) for key, value in credit_costs.items()},
    }
    parsed["insights"] = calculate_insights(parsed)
    return parsed


def format_money(value):
    value = _as_float(value)
    return "${:,.4f}".format(value) if 0 < value < 1 else "${:,.2f}".format(value)


def format_count(value):
    return "{:,}".format(_as_int(value))


def format_percent(value):
    return "{:.1f}%".format(_as_float(value))


def format_countdown(seconds):
    seconds = max(0, _as_int(seconds))
    hours, remainder = divmod(seconds, 3600)
    minutes, secs = divmod(remainder, 60)
    return "{:d}h {:02d}m {:02d}s".format(hours, minutes, secs)


def validation_status_for_error(error):
    """Map a fetch error to a non-secret validation status."""
    message = str(error or "").lower()
    if "rejected" in message:
        return "invalid"
    return "unknown"


def validate_connection(api_key, timeout=15, session=None):
    """Validate credentials via the documented rate-limit endpoint."""
    payload, error = fetch_usage(api_key, timeout=timeout, session=session)
    if error is None:
        return "valid", payload, None
    return validation_status_for_error(error), None, error


def _jwt_payload_segment(token):
    parts = str(token or "").split(".")
    if len(parts) not in (2, 3):
        return None
    if not all(part and re.fullmatch(r"[A-Za-z0-9_-]+", part) for part in parts):
        return None
    return parts[1] if len(parts) == 3 else parts[0]


def decode_jwt_payload(token):
    """Decode a JWT payload locally without verifying its signature."""
    segment = _jwt_payload_segment(token)
    if segment is None:
        return None
    try:
        raw = base64.urlsafe_b64decode(segment + "=" * (-len(segment) % 4))
        payload = json.loads(raw.decode("utf-8"))
    except (ValueError, UnicodeDecodeError, TypeError):
        return None
    return payload if isinstance(payload, dict) else None


def is_jwt(token):
    payload = decode_jwt_payload(token)
    if payload is None:
        return False
    if len(str(token).split(".")) == 3:
        return True
    return "exp" in payload or "iat" in payload


def token_expiration(token):
    """Inspect iat/exp locally. Decoded data is never proof of validity."""
    result = {
        "status": "unknown",
        "iat": None,
        "exp": None,
        "expires_at": "",
        "remaining_seconds": 0,
    }
    payload = decode_jwt_payload(token)
    if not payload:
        return result

    exp = _as_int(payload.get("exp"))
    iat = _as_int(payload.get("iat"))
    result["iat"] = iat or None
    result["exp"] = exp or None
    if exp <= 0:
        return result

    remaining = exp - int(time.time())
    result["remaining_seconds"] = max(0, remaining)
    result["status"] = "expired" if remaining <= 0 else "valid"
    try:
        result["expires_at"] = datetime.fromtimestamp(exp, timezone.utc).strftime(
            "%Y-%m-%d %H:%M:%S UTC"
        )
    except (OSError, ValueError, OverflowError):
        result["expires_at"] = ""
    return result


def parse_curl_command(text):
    """Parse a copied cURL command as text only; never execute it."""
    result = {
        "api_key": "",
        "ui_token": "",
        "cookies": "",
        "bearer": "",
        "error": "",
    }
    command = str(text or "").strip()
    if not command:
        result["error"] = "Paste a cURL command first."
        return result

    normalised = re.sub(r"\\\r?\n", " ", command)
    normalised = re.sub(r"\^\r?\n", " ", normalised)
    try:
        tokens = shlex.split(normalised, comments=False, posix=True)
    except ValueError:
        result["error"] = "Malformed cURL command — check unmatched quotes."
        return result

    authorization = ""
    ui_token = ""
    cookies = ""

    def apply_header(header):
        nonlocal authorization, ui_token, cookies
        name, separator, value = str(header).partition(":")
        if not separator:
            return
        name = name.strip().lower()
        value = value.strip()
        if name == "authorization":
            authorization = value
        elif name == "x-openalex-ui":
            ui_token = value
        elif name == "cookie":
            cookies = value

    index = 0
    while index < len(tokens):
        token = tokens[index]
        if token in ("-H", "--header") and index + 1 < len(tokens):
            apply_header(tokens[index + 1])
            index += 2
            continue
        if token.startswith("--header="):
            apply_header(token.split("=", 1)[1])
        elif token.startswith("-H") and not token.startswith("--") and len(token) > 2:
            apply_header(token[2:])
        elif token in ("-b", "--cookie") and index + 1 < len(tokens):
            cookies = tokens[index + 1]
            index += 2
            continue
        elif token.startswith("--cookie=") and not token.startswith("--cookie-jar"):
            cookies = token.split("=", 1)[1]
        index += 1

    bearer = authorization[7:].strip() if authorization.lower().startswith("bearer ") else ""
    if bearer and is_jwt(bearer) and not ui_token:
        ui_token = bearer
    elif bearer and not is_jwt(bearer):
        result["api_key"] = bearer

    result["bearer"] = bearer
    result["ui_token"] = ui_token
    result["cookies"] = cookies
    return result

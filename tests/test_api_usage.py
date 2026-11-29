"""Unit tests for API usage parsing and quota calculations."""

import base64
import json
import os
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

import requests

import api_usage
import credential_store


SAMPLE_PAYLOAD = {
    "api_key": "abcdefgh1234",
    "is_grandfathered": False,
    "rate_limit": {
        "daily_budget_usd": 1,
        "daily_used_usd": 0.01,
        "daily_remaining_usd": 0.99,
        "prepaid_balance_usd": 0,
        "prepaid_remaining_usd": 0,
        "prepaid_expires_at": None,
        "resets_at": "2026-11-30T00:00:00.000Z",
        "resets_in_seconds": 3661,
        "per_second_limits": {
            "all_requests": 30,
            "searches_with_more_than_5_boolean_operators": 2,
            "filters_with_more_than_10_topic_or_concept_ids": 1,
            "semantic_search": 1,
            "docs": "https://help.openalex.org/api/authentication/#rate-limits",
        },
        "endpoint_costs_usd": {
            "singleton": 0,
            "list": 0.0001,
            "search": 0.001,
            "search_rerank": 0.002,
            "rerank_extra": 0.001,
            "content": 0.01,
            "semantic": 0.001,
            "text": 0.01,
        },
        "credits_limit": 10000,
        "credits_used": 100,
        "credits_remaining": 9900,
        "onetime_credits_balance": 0,
        "onetime_credits_remaining": 0,
        "onetime_credits_expires_at": None,
        "credit_costs": {
            "singleton": 0,
            "list": 1,
            "search": 10,
            "search_rerank": 20,
            "rerank_extra": 10,
            "content": 100,
            "semantic": 10,
            "text": 100,
        },
    },
}


class FakeResponse:
    def __init__(self, status_code=200, payload=None, malformed=False):
        self.status_code = status_code
        self._payload = payload
        self._malformed = malformed

    def json(self):
        if self._malformed:
            raise ValueError("bad json")
        return self._payload


class FakeSession:
    def __init__(self, response=None, exception=None):
        self.response = response or FakeResponse(payload=SAMPLE_PAYLOAD)
        self.exception = exception
        self.calls = []

    def get(self, url, params=None, headers=None, timeout=None):
        self.calls.append({"url": url, "params": params, "headers": headers, "timeout": timeout})
        if self.exception:
            raise self.exception
        return self.response


class FetchUsageTests(unittest.TestCase):
    def test_sends_fresh_param_and_bearer_header_without_key_in_params(self):
        session = FakeSession()
        payload, error = api_usage.fetch_usage("secret-key", session=session)
        self.assertIsNone(error)
        self.assertEqual(payload, SAMPLE_PAYLOAD)
        call = session.calls[0]
        self.assertEqual(call["url"], api_usage.RATE_LIMIT_URL)
        self.assertEqual(call["params"], {"fresh": "1"})
        self.assertEqual(call["headers"], {"Authorization": "Bearer secret-key"})

    def test_missing_key_returns_error_without_request(self):
        with patch.dict(os.environ, {}, clear=True):
            session = FakeSession()
            payload, error = api_usage.fetch_usage("", session=session)
        self.assertIsNone(payload)
        self.assertIn("No API key", error)
        self.assertEqual(session.calls, [])

    def test_env_var_key_is_used(self):
        with patch.dict(os.environ, {"OPENALEX_API_KEY": "env-key"}):
            session = FakeSession()
            _, error = api_usage.fetch_usage("", session=session)
        self.assertIsNone(error)
        self.assertEqual(session.calls[0]["headers"]["Authorization"], "Bearer env-key")

    def test_timeouts_and_connection_errors(self):
        for exception, expected in (
            (requests.exceptions.Timeout(), "timed out"),
            (requests.exceptions.ConnectionError(), "Could not connect"),
        ):
            with self.subTest(exception=exception):
                _, error = api_usage.fetch_usage("key", session=FakeSession(exception=exception))
                self.assertIn(expected, error)

    def test_http_and_payload_errors(self):
        cases = [
            (FakeResponse(status_code=401), "rejected"),
            (FakeResponse(status_code=403), "rejected"),
            (FakeResponse(status_code=429), "rate limit"),
            (FakeResponse(status_code=500), "HTTP 500"),
            (FakeResponse(malformed=True), "malformed"),
            (FakeResponse(payload={"unexpected": 1}), "Unexpected response"),
        ]
        for response, expected in cases:
            with self.subTest(expected=expected):
                _, error = api_usage.fetch_usage("key", session=FakeSession(response=response))
                self.assertIn(expected, error)


class ParsingTests(unittest.TestCase):
    def test_full_payload_is_normalised(self):
        parsed = api_usage.parse_usage(SAMPLE_PAYLOAD, api_key="abcdefgh1234")
        self.assertEqual(parsed["daily_budget_usd"], 1.0)
        self.assertEqual(parsed["daily_used_usd"], 0.01)
        self.assertEqual(parsed["daily_remaining_usd"], 0.99)
        self.assertEqual(parsed["credits_limit"], 10000)
        self.assertEqual(parsed["credits_used"], 100)
        self.assertEqual(parsed["credits_remaining"], 9900)
        self.assertEqual(parsed["resets_in_seconds"], 3661)
        self.assertEqual(parsed["is_grandfathered"], False)
        self.assertEqual(parsed["per_second_limits"]["all_requests"], 30)
        self.assertEqual(
            parsed["per_second_limits"]["searches_with_more_than_5_boolean_operators"], 2
        )
        self.assertNotIn("abcdefgh1234", parsed["api_key_masked"])
        self.assertTrue(parsed["api_key_masked"].endswith("1234"))

    def test_endpoint_costs_come_from_api_response(self):
        parsed = api_usage.parse_usage(SAMPLE_PAYLOAD)
        endpoints = parsed["endpoint_costs"]
        self.assertEqual(len(endpoints), 8)
        self.assertEqual([item["name"] for item in endpoints][:4], [
            "Singleton", "List", "Search", "Search + Rerank",
        ])
        by_name = {item["name"]: item for item in endpoints}
        self.assertEqual(by_name["List"]["cost_usd"], 0.0001)
        self.assertEqual(by_name["List"]["credits"], 1)
        self.assertEqual(by_name["Content"]["cost_usd"], 0.01)
        self.assertEqual(by_name["Content"]["credits"], 100)
        self.assertEqual(by_name["Singleton"]["credits"], 0)

    def test_missing_and_invalid_values_use_safe_defaults(self):
        parsed = api_usage.parse_usage({"api_key": "", "rate_limit": {"credits_limit": None}})
        self.assertEqual(parsed["daily_budget_usd"], 0.0)
        self.assertEqual(parsed["credits_limit"], 0)
        self.assertEqual(parsed["credits_remaining"], 0)
        self.assertEqual(parsed["api_key_masked"], "Not configured")
        self.assertEqual(parsed["insights"]["daily_budget_used_pct"], 0.0)
        self.assertIsNone(parsed["insights"]["estimated_searches"])

    def test_already_masked_response_key_is_not_double_masked(self):
        parsed = api_usage.parse_usage({"api_key": "abc...xyz", "rate_limit": {}})
        self.assertEqual(parsed["api_key_masked"], "abc...xyz")


class CalculationTests(unittest.TestCase):
    def test_percentage_is_clamped(self):
        self.assertEqual(api_usage.percentage(5, 10), 50.0)
        self.assertEqual(api_usage.percentage(15, 10), 100.0)
        self.assertEqual(api_usage.percentage(-1, 10), 0.0)
        self.assertEqual(api_usage.percentage(1, 0), 0.0)

    def test_estimates_use_credit_costs(self):
        parsed = api_usage.parse_usage(SAMPLE_PAYLOAD)
        insights = parsed["insights"]
        self.assertAlmostEqual(insights["daily_budget_used_pct"], 1.0)
        self.assertAlmostEqual(insights["credits_used_pct"], 1.0)
        self.assertEqual(insights["estimated_searches"], 990)
        self.assertEqual(insights["estimated_content_requests"], 99)
        self.assertEqual(insights["estimated_semantic_searches"], 990)

    def test_mask_api_key(self):
        self.assertEqual(api_usage.mask_api_key(""), "Not configured")
        self.assertEqual(api_usage.mask_api_key("abcd"), "****")
        self.assertEqual(api_usage.mask_api_key("abcdefgh1234"), "********1234")

    def test_formatters(self):
        self.assertEqual(api_usage.format_money(0.0001), "$0.0001")
        self.assertEqual(api_usage.format_money(1), "$1.00")
        self.assertEqual(api_usage.format_count(9900), "9,900")
        self.assertEqual(api_usage.format_percent(12.34), "12.3%")
        self.assertEqual(api_usage.format_countdown(3661), "1h 01m 01s")
        self.assertEqual(api_usage.format_countdown(-5), "0h 00m 00s")


def make_jwt(payload):
    def encode(value):
        raw = json.dumps(value).encode("utf-8")
        return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")

    return "{}.{}.signature".format(
        encode({"alg": "HS256", "typ": "JWT"}), encode(payload)
    )


def make_session_token(payload):
    raw = base64.urlsafe_b64encode(json.dumps(payload).encode("utf-8")).decode("ascii")
    return raw.rstrip("=") + ".signature"


class CurlImportTests(unittest.TestCase):
    def test_complete_chrome_command(self):
        token = make_jwt({"iat": 1000, "exp": 9999999999})
        command = (
            "curl --url 'https://api.openalex.org/rate-limit?fresh=1' \\\n"
            "  -H 'accept: application/json, text/plain, */*' \\\n"
            "  -H 'authorization: Bearer test-api-key-1234' \\\n"
            "  -H 'sec-ch-ua: \"Not-A.Brand\";v=\"99\"' \\\n"
            "  -H 'x-openalex-ui: " + token + "' \\\n"
            "  -b 'session=abc123; theme=dark'"
        )
        parsed = api_usage.parse_curl_command(command)
        self.assertEqual(parsed["error"], "")
        self.assertEqual(parsed["api_key"], "test-api-key-1234")
        self.assertEqual(parsed["ui_token"], token)
        self.assertIn("session=abc123", parsed["cookies"])

    def test_double_quoted_headers_and_cookie_flag(self):
        command = (
            'curl -H "authorization: Bearer key-5678" '
            '--cookie "session=xyz" '
            "--header \"x-openalex-ui: ui-token\""
        )
        parsed = api_usage.parse_curl_command(command)
        self.assertEqual(parsed["api_key"], "key-5678")
        self.assertEqual(parsed["ui_token"], "ui-token")
        self.assertEqual(parsed["cookies"], "session=xyz")

    def test_command_without_cookies(self):
        command = "curl -H 'authorization: Bearer only-key'"
        parsed = api_usage.parse_curl_command(command)
        self.assertEqual(parsed["api_key"], "only-key")
        self.assertEqual(parsed["cookies"], "")

    def test_bearer_only_jwt_is_ui_token(self):
        token = make_jwt({"iat": 1, "exp": 9999999999})
        parsed = api_usage.parse_curl_command("curl -H 'authorization: Bearer " + token + "'")
        self.assertEqual(parsed["api_key"], "")
        self.assertEqual(parsed["ui_token"], token)

    def test_malformed_and_missing_headers(self):
        malformed = api_usage.parse_curl_command("curl -H 'authorization: Bearer key")
        self.assertIn("Malformed", malformed["error"])
        missing = api_usage.parse_curl_command("curl https://api.openalex.org/works")
        self.assertEqual(missing["error"], "")
        self.assertFalse(any((missing["api_key"], missing["ui_token"], missing["cookies"])))
        empty = api_usage.parse_curl_command("   ")
        self.assertIn("Paste", empty["error"])

    def test_parse_errors_never_echo_secrets(self):
        result = api_usage.parse_curl_command(
            "curl -H 'authorization: Bearer sup3rs3cret' \"unclosed"
        )
        self.assertNotIn("sup3rs3cret", str(result))


class TokenExpirationTests(unittest.TestCase):
    def test_jwt_expiration_details(self):
        now = int(time.time())
        token = make_jwt({"iat": now - 60, "exp": now + 3661})
        details = api_usage.token_expiration(token)
        self.assertEqual(details["status"], "valid")
        self.assertEqual(details["iat"], now - 60)
        self.assertEqual(details["exp"], now + 3661)
        self.assertEqual(details["remaining_seconds"], 3661)
        self.assertTrue(details["expires_at"].endswith("UTC"))

    def test_two_part_session_token(self):
        now = int(time.time())
        token = make_session_token({"v": 2, "iat": now - 10, "exp": now + 120})
        details = api_usage.token_expiration(token)
        self.assertTrue(api_usage.is_jwt(token))
        self.assertEqual(details["status"], "valid")
        self.assertEqual(details["exp"], now + 120)

    def test_expired_and_opaque_tokens(self):
        expired = api_usage.token_expiration(make_jwt({"iat": 1, "exp": 2}))
        self.assertEqual(expired["status"], "expired")
        self.assertEqual(expired["remaining_seconds"], 0)
        unknown = api_usage.token_expiration("opaque-token")
        self.assertEqual(unknown["status"], "unknown")
        self.assertFalse(api_usage.is_jwt("opaque-token"))


class CredentialStoreTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.config_path = Path(self.temp_dir.name) / "RefsFinder.conf"
        self.patch = patch.object(credential_store, "CONFIG_FILE", self.config_path)
        self.patch.start()

    def tearDown(self):
        self.patch.stop()
        self.temp_dir.cleanup()

    def test_import_replace_and_remove_credentials(self):
        old_token = make_jwt({"iat": 1, "exp": 2})
        new_token = make_jwt({"iat": 100, "exp": 9999999999})
        credential_store.write_imported("old-key", old_token, "session=old")
        self.assertEqual(
            credential_store.read_imported(),
            {"api_key": "old-key", "ui_token": old_token, "cookies": "session=old"},
        )

        credential_store.write_imported("new-key", new_token, "session=new")
        stored = credential_store.read_imported()
        self.assertEqual(stored["api_key"], "new-key")
        self.assertEqual(stored["ui_token"], new_token)
        self.assertNotEqual(stored["ui_token"], old_token)

        credential_store.clear_imported()
        self.assertEqual(
            credential_store.read_imported(),
            {"api_key": "", "ui_token": "", "cookies": ""},
        )

    def test_config_file_permissions(self):
        credential_store.write_imported("key", "token", "cookie")
        if os.name == "posix":
            self.assertEqual(self.config_path.stat().st_mode & 0o777, 0o600)


if __name__ == "__main__":
    unittest.main()

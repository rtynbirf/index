#!/usr/bin/env python3
"""Credential fallback tests for the hourly account metrics publisher."""
import sys
import unittest
import urllib.error
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import metrics


class FakeResponse:
    status = 200

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False

    def read(self):
        return b'{"ok": true}'


class MetricsCredentialTests(unittest.TestCase):
    def setUp(self):
        self.tokens = patch.object(metrics, "TOKEN_CANDIDATES", ["expired-pat", "actions-token"])
        self.index = patch.object(metrics, "ACTIVE_TOKEN_INDEX", 0)
        self.tokens.start()
        self.index.start()
        self.addCleanup(self.tokens.stop)
        self.addCleanup(self.index.stop)

    def test_401_on_pat_falls_back_to_actions_token(self):
        unauthorized = urllib.error.HTTPError("https://api.github.com", 401, "Unauthorized", {}, None)
        with patch("metrics.urllib.request.urlopen", side_effect=[unauthorized, FakeResponse()]) as urlopen:
            status, payload = metrics.api("GET", "/users/rtynbirf/repos")
        self.assertEqual(status, 200)
        self.assertEqual(payload, {"ok": True})
        self.assertEqual(metrics.ACTIVE_TOKEN_INDEX, 1)
        headers = [call.args[0].header_items() for call in urlopen.call_args_list]
        auth = [[value for key, value in items if key.lower() == "authorization"] for items in headers]
        self.assertEqual(auth, [["token expired-pat"], ["token actions-token"]])

    def test_403_does_not_downgrade_credentials(self):
        forbidden = urllib.error.HTTPError("https://api.github.com", 403, "Forbidden", {}, None)
        with patch("metrics.time.sleep"), patch("metrics.urllib.request.urlopen", side_effect=forbidden) as urlopen:
            status, payload = metrics.api("GET", "/users/rtynbirf/repos")
        self.assertEqual(status, 403)
        self.assertIsNone(payload)
        self.assertEqual(metrics.ACTIVE_TOKEN_INDEX, 0)
        self.assertEqual(urlopen.call_count, 3, "existing 403 retry policy is preserved")
        auth = [call.args[0].get_header("Authorization") for call in urlopen.call_args_list]
        self.assertEqual(auth, ["token expired-pat"] * 3, "403 must not downgrade credentials")

    def test_both_credentials_401_returns_failure_without_reusing_token(self):
        unauthorized = urllib.error.HTTPError("https://api.github.com", 401, "Unauthorized", {}, None)
        with patch("metrics.urllib.request.urlopen", side_effect=unauthorized) as urlopen:
            status, payload = metrics.api("GET", "/users/rtynbirf/repos")
        self.assertEqual(status, 401)
        self.assertIsNone(payload)
        self.assertEqual(metrics.ACTIVE_TOKEN_INDEX, 1)
        self.assertEqual(urlopen.call_count, 2)

    def test_no_token_omits_authorization_header(self):
        with patch.object(metrics, "TOKEN_CANDIDATES", []), patch.object(metrics, "ACTIVE_TOKEN_INDEX", 0):
            with patch("metrics.urllib.request.urlopen", return_value=FakeResponse()) as urlopen:
                status, payload = metrics.api("GET", "/users/rtynbirf/repos")
        self.assertEqual(status, 200)
        self.assertEqual(payload, {"ok": True})
        headers = urlopen.call_args.args[0].header_items()
        self.assertFalse(any(key.lower() == "authorization" for key, _ in headers))


if __name__ == "__main__":
    unittest.main(verbosity=2)

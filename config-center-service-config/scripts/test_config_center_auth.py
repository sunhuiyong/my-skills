#!/usr/bin/env python3
"""Credential cache behavior; external Keychain and clipboard calls are isolated."""

import io
import os
import unittest
from contextlib import redirect_stderr
from unittest.mock import patch

import config_center_auth
from config_center_auth import (
    CachedCookie,
    CredentialRejected,
    CredentialScope,
    refresh_from_clipboard,
    verified_resource,
)


class VerifiedResourceTest(unittest.TestCase):
    def setUp(self):
        self.live = CredentialScope("https://cpp.dz11.com", "live", "CONFIG_CENTER_COOKIE")
        self.online = CredentialScope("https://cpp.dz11.com", "online", "CONFIG_CENTER_COOKIE")
        self.cache = {
            "live": CachedCookie("old-live", 999),
            "online": CachedCookie("old-online", 2000),
        }

    def test_valid_keychain_wins_over_environment_and_clipboard(self):
        self.cache["live"] = CachedCookie("keychain-live", 2000)
        used = []
        with patch.dict(os.environ, {"CONFIG_CENTER_COOKIE": "environment-live"}):
            with patch("config_center_auth._read_cached", side_effect=lambda scope: self.cache.get(scope.site)):
                with patch("config_center_auth._save_cached") as save:
                    with patch("config_center_auth._read_clipboard") as clipboard:
                        with patch("config_center_auth.time.time", return_value=1000):
                            result = verified_resource(self.live, lambda cookie: used.append(cookie) or "ok")

        self.assertEqual(result, "ok")
        self.assertEqual(used, ["keychain-live"])
        self.assertEqual(self.cache["live"], CachedCookie("keychain-live", 2000))
        save.assert_not_called()
        clipboard.assert_not_called()

    def test_expired_keychain_uses_clipboard_even_when_environment_is_set(self):
        used = []
        with patch.dict(os.environ, {"CONFIG_CENTER_COOKIE": "environment-live"}):
            with patch("config_center_auth._read_cached", side_effect=lambda scope: self.cache.get(scope.site)):
                with patch("config_center_auth._delete_cached", side_effect=lambda scope: self.cache.pop(scope.site, None)):
                    with patch("config_center_auth._save_cached", side_effect=lambda scope, value: self.cache.__setitem__(scope.site, value)):
                        with patch("config_center_auth._read_clipboard", return_value="deploy_sesssion_id=clipboard-live"):
                            with patch("config_center_auth.time.time", return_value=1000):
                                result = verified_resource(self.live, lambda cookie: used.append(cookie) or "ok")

        self.assertEqual(result, "ok")
        self.assertEqual(used, ["clipboard-live"])
        self.assertEqual(self.cache["live"], CachedCookie("clipboard-live", 29800))

    def test_expired_live_uses_clipboard_without_changing_online(self):
        with patch.dict(os.environ, {"CONFIG_CENTER_COOKIE": ""}, clear=False):
            with patch("config_center_auth._read_cached", side_effect=lambda scope: self.cache.get(scope.site), create=True):
                with patch("config_center_auth._delete_cached", side_effect=lambda scope: self.cache.pop(scope.site, None), create=True):
                    with patch("config_center_auth._save_cached", side_effect=lambda scope, value: self.cache.__setitem__(scope.site, value), create=True):
                        with patch("config_center_auth._read_clipboard", return_value="deploy_sesssion_id=new-live", create=True) as clipboard:
                            with patch("config_center_auth.time.time", return_value=1000):
                                live_result = verified_resource(self.live, lambda cookie: f"verified:{cookie}")
                                online_result = verified_resource(self.online, lambda cookie: f"verified:{cookie}")

        self.assertEqual(live_result, "verified:new-live")
        self.assertEqual(online_result, "verified:old-online")
        self.assertEqual(self.cache["live"], CachedCookie("new-live", 29800))
        self.assertEqual(self.cache["online"], CachedCookie("old-online", 2000))
        self.assertEqual(clipboard.call_count, 1)

    def test_rejected_cached_cookie_is_replaced_only_after_clipboard_verifies(self):
        self.cache["live"] = CachedCookie("rejected", 2000)

        def verify(cookie):
            if cookie == "rejected":
                raise CredentialRejected("credential rejected")
            return f"verified:{cookie}"

        with patch.dict(os.environ, {"CONFIG_CENTER_COOKIE": "environment-live"}, clear=False):
            with patch("config_center_auth._read_cached", side_effect=lambda scope: self.cache.get(scope.site), create=True):
                with patch("config_center_auth._delete_cached", side_effect=lambda scope: self.cache.pop(scope.site, None), create=True):
                    with patch("config_center_auth._save_cached", side_effect=lambda scope, value: self.cache.__setitem__(scope.site, value), create=True):
                        with patch("config_center_auth._read_clipboard", return_value="new-live", create=True):
                            with patch("config_center_auth.time.time", return_value=1000):
                                result = verified_resource(self.live, verify)

        self.assertEqual(result, "verified:new-live")
        self.assertEqual(self.cache["live"], CachedCookie("new-live", 29800))
        self.assertEqual(self.cache["online"], CachedCookie("old-online", 2000))

    def test_rejected_clipboard_cookie_is_never_cached(self):
        self.cache.clear()

        def reject(_cookie):
            raise CredentialRejected("credential rejected")

        with patch.dict(os.environ, {"CONFIG_CENTER_COOKIE": ""}, clear=False):
            with patch("config_center_auth._read_cached", return_value=None, create=True):
                with patch("config_center_auth._save_cached", create=True) as save:
                    with patch("config_center_auth._read_clipboard", return_value="private-clipboard-content", create=True):
                        with self.assertRaises(CredentialRejected) as raised:
                            verified_resource(self.live, reject)

        self.assertEqual(self.cache, {})
        save.assert_not_called()
        self.assertNotIn("private-clipboard-content", str(raised.exception))

    def test_late_rejection_replaces_cached_cookie_from_verified_clipboard(self):
        with patch("config_center_auth._delete_cached", side_effect=lambda scope: self.cache.pop(scope.site, None)) as delete:
            with patch("config_center_auth._save_cached", side_effect=lambda scope, value: self.cache.__setitem__(scope.site, value)):
                with patch("config_center_auth._read_clipboard", return_value="deploy_sesssion_id=late-new"):
                    with patch("config_center_auth.time.time", return_value=1000):
                        result = refresh_from_clipboard(self.live, lambda cookie: f"verified:{cookie}")

        self.assertEqual(result, "verified:late-new")
        self.assertEqual(self.cache["live"], CachedCookie("late-new", 29800))
        self.assertEqual(self.cache["online"], CachedCookie("old-online", 2000))
        delete.assert_called_once_with(self.live)

    def test_verified_clipboard_remains_usable_when_keychain_write_fails(self):
        with (
            patch("config_center_auth._read_cached", return_value=None),
            patch("config_center_auth._read_clipboard", return_value="fresh-live"),
            patch(
                "config_center_auth._save_cached",
                side_effect=config_center_auth.ApiError("unavailable"),
            ),
            redirect_stderr(io.StringIO()),
        ):
            result = verified_resource(self.live, lambda cookie: f"verified:{cookie}")

        self.assertEqual(result, "verified:fresh-live")

    def test_keychain_read_failure_uses_verified_clipboard(self):
        with (
            patch(
                "config_center_auth._read_cached",
                side_effect=config_center_auth.ApiError("keychain unavailable"),
            ),
            patch("config_center_auth._read_clipboard", return_value="fresh-live"),
            patch("config_center_auth._save_cached"),
            redirect_stderr(io.StringIO()),
        ):
            result = verified_resource(self.live, lambda cookie: f"verified:{cookie}")

        self.assertEqual(result, "verified:fresh-live")

    def test_save_requires_matching_keychain_readback(self):
        cached = CachedCookie("fresh-live", 29800)
        with (
            patch("config_center_auth.write_password"),
            patch(
                "config_center_auth._read_cached",
                return_value=CachedCookie("different-live", 29800),
            ),
        ):
            with self.assertRaises(config_center_auth.ApiError):
                config_center_auth._save_cached(self.live, cached)


if __name__ == "__main__":
    unittest.main()

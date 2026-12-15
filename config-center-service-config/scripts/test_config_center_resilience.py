#!/usr/bin/env python3
import argparse
import contextlib
import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import httpx2

from config_center_service_config import ApiError, Client, LockLease, main


def apply_args(config_path):
    return argparse.Namespace(
        base_url="https://example.com",
        site="live",
        gid=700000,
        file=config_path,
        compare_dir=None,
        glob="*",
        filename=None,
        relative_path=None,
        description=None,
        processes=None,
        cookie_env="CONFIG_CENTER_COOKIE",
        apply=True,
        lock=False,
        lock_heartbeat_seconds=5,
        timeout=30,
    )


def run_apply(args, client, lease=None):
    with contextlib.ExitStack() as stack:
        stack.enter_context(patch("config_center_service_config.parse_args", return_value=args))
        stack.enter_context(patch("config_center_service_config.Client", return_value=client))
        stack.enter_context(patch.dict("os.environ", {"CONFIG_CENTER_COOKIE": "secret"}, clear=False))
        stack.enter_context(contextlib.redirect_stdout(io.StringIO()))
        stack.enter_context(contextlib.redirect_stderr(io.StringIO()))
        if lease is not None:
            stack.enter_context(patch("config_center_service_config.LockLease", return_value=lease))
        return main()


class ResilientTransportTest(unittest.TestCase):
    def test_retries_a_write_when_transport_never_connected(self):
        client = Client("https://example.com", "live", "secret", 30)
        request = httpx2.Request("POST", "https://example.com/live/api/server/modserverconfigcontent")
        responses = [
            httpx2.ConnectTimeout("connect timeout", request=request),
            httpx2.ConnectTimeout("connect timeout", request=request),
            httpx2.Response(200, json={"error": 0}, request=request),
        ]

        try:
            with patch.object(client._http, "post", side_effect=responses) as post:
                with patch("config_center_service_config.time.sleep"):
                    client.post("server/modserverconfigcontent", {})
            self.assertEqual(post.call_count, 3)
        finally:
            client.close()

    def test_heartbeat_retries_with_a_short_request_timeout(self):
        client = Client("https://example.com", "live", "secret", 30)
        request = httpx2.Request("POST", "https://example.com/live/api/server/modifing")
        responses = [
            httpx2.ConnectTimeout("connect timeout", request=request),
            httpx2.ConnectTimeout("connect timeout", request=request),
            httpx2.Response(200, json={"error": 0}, request=request),
        ]
        lease = LockLease(client, 56000, 5)

        try:
            with patch.object(client._http, "post", side_effect=responses) as post:
                with patch("config_center_service_config.time.sleep"):
                    lease._renew()
            self.assertEqual(post.call_count, 3)
            for call in post.call_args_list:
                timeout = call.kwargs["timeout"]
                self.assertEqual((timeout.connect, timeout.read), (3, 3))
        finally:
            client.close()

    def test_missing_remote_lock_is_reported_to_the_release_thread(self):
        client = unittest.mock.Mock()
        client.post.side_effect = ApiError("server/modifing: Server not found")
        lease = LockLease(client, 56000, 5)

        lease._renew()

        with self.assertRaisesRegex(ApiError, "service lock was lost"):
            lease.ensure_held()


class ResilientApplyFlowTest(unittest.TestCase):
    def test_preflight_failure_aborts_before_the_first_write(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            args = apply_args(Path(temp_dir) / "test.json")
            args.file.write_text('{"value": 2}', encoding="utf-8")
            client = unittest.mock.Mock()
            login_calls = 0

            def post(endpoint, _payload, **_kwargs):
                nonlocal login_calls
                if endpoint == "login/status":
                    login_calls += 1
                    if login_calls > 1:
                        raise ApiError("preflight connectivity failed")
                    return {"error": 0}
                if endpoint == "server/getserverconfigfilelist":
                    return {"data": {"configFileList": [{"filename": "test.json"}]}}
                if endpoint == "server/getserverconfigfileinfo":
                    return {"data": {"version": 5, "revision": 230384, "contenthash": "old"}}
                if endpoint == "server/getserverconfigfiledeploy":
                    return {"data": {"deploy": [{"sid": 700001, "version": 5, "revision": 230384}]}}
                return {"error": 0}

            client.post.side_effect = post
            with self.assertRaises(ApiError):
                run_apply(args, client)

            endpoints = [call.args[0] for call in client.post.call_args_list]
            self.assertNotIn("server/premodify", endpoints)
            self.assertNotIn("server/modserverconfigcontent", endpoints)
            self.assertNotIn("server/modserverconfigdeploy", endpoints)

    def test_lock_loss_after_content_update_prevents_deploy(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            args = apply_args(Path(temp_dir) / "test.json")
            args.file.write_text('{"value": 2}', encoding="utf-8")
            client = unittest.mock.Mock()
            info_responses = iter(
                [
                    {"data": {"version": 5, "revision": 230384, "contenthash": "old"}},
                    {"data": {"version": 6, "revision": 230385, "contenthash": "new"}},
                ]
            )

            def post(endpoint, _payload, **_kwargs):
                if endpoint == "server/getserverconfigfilelist":
                    return {"data": {"configFileList": [{"filename": "test.json"}]}}
                if endpoint == "server/getserverconfigfileinfo":
                    return next(info_responses)
                if endpoint == "server/getserverconfigfiledeploy":
                    return {"data": {"deploy": [{"sid": 700001, "version": 5, "revision": 230384}]}}
                return {"error": 0}

            client.post.side_effect = post
            lease = unittest.mock.Mock()
            lease.ensure_held.side_effect = [None, ApiError("service lock was lost")]

            with self.assertRaises(ApiError):
                run_apply(args, client, lease)

            endpoints = [call.args[0] for call in client.post.call_args_list]
            self.assertIn("server/modserverconfigcontent", endpoints)
            self.assertNotIn("server/modserverconfigdeploy", endpoints)


if __name__ == "__main__":
    unittest.main()

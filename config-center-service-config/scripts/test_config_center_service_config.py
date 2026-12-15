#!/usr/bin/env python3
import argparse
import contextlib
import hashlib
import io
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch

import httpx2

from config_center_service_config import (
    ApiError,
    Client,
    CredentialRejected,
    LockLease,
    WriteOutcomeUnknown,
    compare_directory,
    cookie_value,
    deploy_config,
    main,
    update_config_content,
)


class ClientRetryTest(unittest.TestCase):
    def test_late_auth_rejection_refreshes_once_without_replaying_request(self):
        client = Client("https://example.com", "live", "old", 1)
        request = httpx2.Request("POST", "https://example.com/live/api/server/getserverdeployinfo")
        response = httpx2.Response(401, json={"error": 401}, request=request)
        refreshes = []
        client.on_auth_rejected = lambda: refreshes.append("refreshed")
        try:
            with patch.object(client._http, "post", return_value=response) as post:
                with self.assertRaises(CredentialRejected):
                    client.post("server/getserverdeployinfo", {})
                self.assertEqual(refreshes, ["refreshed"])
                self.assertEqual(post.call_count, 1)
                with self.assertRaises(CredentialRejected):
                    client.post("server/getserverdeployinfo", {})
                self.assertEqual(refreshes, ["refreshed"])
        finally:
            client.close()

    def test_login_redirected_to_html_is_treated_as_rejected_cookie(self):
        client = Client("https://example.com", "live", "secret", 1)
        request = httpx2.Request("POST", "https://example.com/live/api/login/status")
        response = httpx2.Response(200, content=b"<html>login</html>", request=request)
        try:
            with patch.object(client._http, "post", return_value=response):
                with self.assertRaises(CredentialRejected):
                    client.post("login/status", {})
        finally:
            client.close()

    def test_rejects_non_ascii_cookie_data(self):
        with self.assertRaisesRegex(ApiError, "ASCII Cookie data"):
            cookie_value("这不是配置中心凭证")

    def test_reuses_one_tcp_connection_for_consecutive_requests(self):
        client_ports = []

        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def do_POST(self):
                content_length = int(self.headers.get("Content-Length", "0"))
                self.rfile.read(content_length)
                client_ports.append(self.client_address[1])
                body = b'{"error": 0, "data": {"ok": true}}'
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, _format, *_args):
                return

        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        server_thread = threading.Thread(target=server.serve_forever, daemon=True)
        server_thread.start()
        try:
            # Given a single ConfigCenter client pointed at a keep-alive server.
            client = Client(f"http://127.0.0.1:{server.server_port}", "live", "secret", 1)
            try:
                # When two API requests are made consecutively.
                client.post("login/status", {})
                client.post("login/status", {})

                # Then both requests use the same TCP connection.
                self.assertEqual(len(client_ports), 2)
                self.assertEqual(len(set(client_ports)), 1)
            finally:
                client.close()
        finally:
            server.shutdown()
            server.server_close()
            server_thread.join(timeout=1)

    def test_retries_reads_but_not_ambiguous_writes(self):
        client = Client("https://example.com", "live", "secret", 1)
        request = httpx2.Request("POST", "https://example.com/live/api/login/status")
        read_responses = [
            httpx2.ReadTimeout("transient", request=request),
            httpx2.Response(200, json={"error": 0}, request=request),
        ]
        try:
            with patch.object(client._http, "post", side_effect=read_responses) as post:
                with patch("config_center_service_config.time.sleep"):
                    client.post("server/getserverconfigfilelist", {})
                self.assertEqual(post.call_count, 2)

            machine_read_responses = [
                httpx2.ReadTimeout("transient", request=request),
                httpx2.Response(200, json={"error": 0}, request=request),
            ]
            with patch.object(client._http, "post", side_effect=machine_read_responses) as post:
                with patch("config_center_service_config.time.sleep"):
                    client.post("machine/getmachineinfo", {})
                self.assertEqual(post.call_count, 2)

            write_error = httpx2.ReadTimeout("unknown write result", request=request)
            with patch.object(client._http, "post", side_effect=write_error) as post:
                with self.assertRaises(WriteOutcomeUnknown):
                    client.post("server/modserverconfigcontent", {})
                self.assertEqual(post.call_count, 1)
        finally:
            client.close()

    def test_treats_non_business_http_error_from_write_as_unknown(self):
        client = Client("https://example.com", "live", "secret", 1)
        request = httpx2.Request("POST", "https://example.com/live/api/server/modserverconfigcontent")
        response = httpx2.Response(502, content=b"bad gateway", request=request)
        try:
            # Given a mutating request whose gateway returns no business result.
            with patch.object(client._http, "post", return_value=response):
                # When the write is attempted, then its outcome remains unknown.
                with self.assertRaises(WriteOutcomeUnknown):
                    client.post("server/modserverconfigcontent", {})
        finally:
            client.close()

class LockLeaseTest(unittest.TestCase):
    def test_heartbeat_failure_does_not_block_or_abort_the_release(self):
        attempted = threading.Event()
        client = unittest.mock.Mock()

        def fail_heartbeat(*_args, **_kwargs):
            attempted.set()
            raise ApiError("heartbeat timed out")

        client.post.side_effect = fail_heartbeat
        lease = LockLease(client, 56000, 0.01)

        lease.start()
        self.assertTrue(attempted.wait(0.5), "heartbeat should run in the background")
        lease.stop()

class WriteRecoveryTest(unittest.TestCase):
    def test_content_timeout_is_reconciled_by_version_readback(self):
        client = unittest.mock.Mock()
        client.post.side_effect = [
            WriteOutcomeUnknown("response lost"),
            {"data": {"version": 6, "revision": 230385, "contenthash": "new"}},
        ]

        info = update_config_content(
            client,
            gid=700000,
            filename="test.json",
            encoded_content="%7B%7D",
            source_hash="new",
            previous_version=5,
            previous_revision=230384,
            reconcile_attempts=1,
            reconcile_interval=0,
        )

        self.assertEqual((info["version"], info["revision"]), (6, 230385))

    def test_deploy_timeout_is_reconciled_by_target_readback(self):
        client = unittest.mock.Mock()
        client.post.side_effect = [
            WriteOutcomeUnknown("response lost"),
            {"data": {"deploy": [{"sid": 700001, "version": 6, "revision": 230385}]}},
        ]

        deploy_config(
            client,
            gid=700000,
            filename="test.json",
            target_ids=[700001],
            version=6,
            revision=230385,
            verify_attempts=1,
            verify_interval=0,
        )


class ApplyFlowTest(unittest.TestCase):
    def test_existing_config_is_automatically_locked_and_uses_browser_payloads(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            config_path = Path(temp_dir) / "test.json"
            config_path.write_text('{"value": 2}', encoding="utf-8")
            args = argparse.Namespace(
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
            client = unittest.mock.Mock()
            info_responses = iter(
                [
                    {"data": {"version": 5, "revision": 230384, "contenthash": "old"}},
                    {"data": {"version": 6, "revision": 230385, "contenthash": "new"}},
                ]
            )
            deploy_responses = iter(
                [
                    {"data": {"deploy": [{"sid": 700001, "version": 5, "revision": 230384}]}},
                    {"data": {"deploy": [{"sid": 700001, "version": 6, "revision": 230385}]}},
                ]
            )

            def post(endpoint, payload, **_kwargs):
                if endpoint == "server/getserverconfigfilelist":
                    return {"data": {"configFileList": [{"filename": "test.json"}]}}
                if endpoint == "server/getserverbaseinfo":
                    return {"data": {"etcdInfoId": 1}}
                if endpoint == "server/getserverconfigfileinfo":
                    return next(info_responses)
                if endpoint == "server/getserverconfigfiledeploy":
                    return next(deploy_responses)
                return {"error": 0}

            client.post.side_effect = post
            with patch("config_center_service_config.parse_args", return_value=args):
                with patch("config_center_service_config.Client", return_value=client):
                    with patch.dict("os.environ", {"CONFIG_CENTER_COOKIE": "secret"}, clear=False):
                        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                            self.assertEqual(main(), 0)

            calls = [(call.args[0], call.args[1]) for call in client.post.call_args_list]
            endpoints = [endpoint for endpoint, _ in calls]
            self.assertIn("server/premodify", endpoints)
            self.assertIn("server/getserverbaseinfo", endpoints)
            update_payload = next(payload for endpoint, payload in calls if endpoint == "server/modserverconfigcontent")
            self.assertEqual(
                update_payload,
                {
                    "gid": 700000,
                    "filename": "test.json",
                    "content": "%7B%0A%20%20%20%20%22value%22%3A%202%0A%7D",
                    "contenthash": "d67b42db81d0d02492a7fd31406a5691",
                    "etcdInfoId": 1,
                },
            )

class CompareDirectoryTest(unittest.TestCase):
    def test_reports_matches_differences_and_missing_files(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            directory = Path(temp_dir)
            (directory / "matched.lua").write_bytes(b"same")
            (directory / "changed.lua").write_bytes(b"local")
            (directory / "local.lua").write_bytes(b"local only")
            configs = [
                {
                    "filename": "matched.lua",
                    "contenthash": hashlib.md5(b"same").hexdigest(),
                    "version": 2,
                    "revision": 3,
                    "rpath": "script",
                },
                {
                    "filename": "changed.lua",
                    "contenthash": hashlib.md5(b"remote").hexdigest(),
                    "version": 4,
                    "revision": 5,
                    "rpath": "script",
                },
                {
                    "filename": "remote.lua",
                    "contenthash": hashlib.md5(b"remote only").hexdigest(),
                    "version": 6,
                    "revision": 7,
                    "rpath": "script",
                },
                {"filename": "ignored.json", "contenthash": "unused"},
            ]

            report = compare_directory(directory, "*.lua", configs, 56000)

            self.assertEqual(
                report["summary"],
                {
                    "local": 3,
                    "remote": 3,
                    "matched": 1,
                    "mismatched": 1,
                    "only_local": 1,
                    "only_remote": 1,
                    "missing_remote_hash": 0,
                },
            )
            self.assertEqual(report["matched"][0]["filename"], "matched.lua")
            self.assertEqual(report["mismatched"][0]["filename"], "changed.lua")
            self.assertEqual(report["only_local"][0]["filename"], "local.lua")
            self.assertEqual(report["only_remote"][0]["filename"], "remote.lua")


if __name__ == "__main__":
    unittest.main()

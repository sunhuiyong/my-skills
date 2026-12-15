#!/usr/bin/env python3
import argparse
import io
import json
import os
import subprocess
import sys
import threading
import unittest
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch

from config_center_history import HistoryQuery, latest_version_before, main
from config_center_service_config import ApiError


class FakeClient:
    def __init__(self, versions):
        self.versions = versions
        self.requested_versions = []

    def post(self, endpoint, payload):
        self.requested_versions.append(payload["version"])
        version = max(self.versions) if payload["version"] == 0 else payload["version"]
        return {"error": 0, "data": self.versions[version]}


class LatestVersionBeforeTest(unittest.TestCase):
    def setUp(self):
        self.versions = {
            1: self.info(1, "2026-09-10 09:00:00"),
            2: self.info(2, "2026-09-10 11:00:00"),
            3: self.info(3, "2026-09-10 12:00:00"),
            4: self.info(4, "2026-09-10 13:00:00"),
        }

    @staticmethod
    def info(version, update_time):
        return {
            "filename": "test.json",
            "content": f"version {version}",
            "contenthash": f"hash-{version}",
            "lastUpdateTime": update_time,
            "lastUpdatePerson": "tester",
            "version": version,
            "revision": version * 10,
        }

    def test_returns_highest_version_strictly_before_cutoff(self):
        client = FakeClient(self.versions)
        query = HistoryQuery(700000, "test.json", datetime(2026, 9, 10, 12, 0, 0))

        result = latest_version_before(client, query)

        self.assertEqual(result.version, 2)
        self.assertEqual(result.content, "version 2")
        self.assertLessEqual(len(client.requested_versions), 4)

    def test_returns_current_version_when_it_is_before_cutoff(self):
        client = FakeClient(self.versions)
        query = HistoryQuery(700000, "test.json", datetime(2026, 9, 10, 14, 0, 0))

        result = latest_version_before(client, query)

        self.assertEqual(result.version, 4)
        self.assertEqual(client.requested_versions, [0])

    def test_fails_when_no_version_exists_before_cutoff(self):
        client = FakeClient(self.versions)
        query = HistoryQuery(700000, "test.json", datetime(2026, 9, 10, 9, 0, 0))

        with self.assertRaises(ApiError):
            latest_version_before(client, query)


class HistoryCliTest(unittest.TestCase):
    def test_cli_uses_verified_clipboard_cookie_without_environment_variable(self):
        response_body = json.dumps(
            {
                "error": 0,
                "data": {
                    "filename": "test.json",
                    "content": "historic content",
                    "contenthash": "abc",
                    "lastUpdateTime": "2026-09-10 11:00:00",
                    "lastUpdatePerson": "tester",
                    "version": 4,
                    "revision": 40,
                },
            }
        ).encode()

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                if self.headers.get("Cookie") != "deploy_sesssion_id=clipboard-secret":
                    self.send_error(401)
                    return
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(response_body)))
                self.end_headers()
                self.wfile.write(response_body)

            def log_message(self, _format, *_args):
                return

        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        server_thread = threading.Thread(target=server.serve_forever, daemon=True)
        server_thread.start()
        try:
            with patch.dict(os.environ, {"CONFIG_CENTER_COOKIE": ""}, clear=False):
                with patch("config_center_history.parse_args") as parse_args:
                    parse_args.return_value = argparse.Namespace(
                        base_url=f"http://127.0.0.1:{server.server_port}",
                        site="live",
                        gid=700000,
                        filename="test.json",
                        before="2026-09-10 12:00:00",
                        cookie_env="CONFIG_CENTER_COOKIE",
                        timeout=1,
                    )
                    with patch("subprocess.run", return_value=subprocess.CompletedProcess([], 0, "clipboard-secret", "")):
                        with patch("sys.stdout", new_callable=io.StringIO) as output:
                            result = main()
        finally:
            server.shutdown()
            server.server_close()
            server_thread.join(timeout=1)

        self.assertEqual(result, 0)
        self.assertEqual(json.loads(output.getvalue())["version"], 4)

    def test_help_prints_server_time_format(self):
        completed = subprocess.run(
            [sys.executable, str(Path(__file__).with_name("config_center_history.py")), "--help"],
            capture_output=True,
            text=True,
            check=False,
        )

        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertIn("YYYY-MM-DD", completed.stdout)
        self.assertIn("HH:MM:SS", completed.stdout)

    def test_cli_prints_version_content_before_cutoff(self):
        response_body = json.dumps(
            {
                "error": 0,
                "data": {
                    "filename": "test.json",
                    "content": "historic content",
                    "contenthash": "abc",
                    "lastUpdateTime": "2026-09-10 11:00:00",
                    "lastUpdatePerson": "tester",
                    "version": 4,
                    "revision": 40,
                },
            }
        ).encode()

        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def do_POST(self):
                content_length = int(self.headers.get("Content-Length", "0"))
                self.rfile.read(content_length)
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(response_body)))
                self.end_headers()
                self.wfile.write(response_body)

            def log_message(self, _format, *_args):
                return

        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        server_thread = threading.Thread(target=server.serve_forever, daemon=True)
        server_thread.start()
        try:
            environment = dict(os.environ)
            environment["CONFIG_CENTER_COOKIE"] = "secret"
            completed = subprocess.run(
                [
                    sys.executable,
                    str(Path(__file__).with_name("config_center_history.py")),
                    "--base-url",
                    f"http://127.0.0.1:{server.server_port}",
                    "--site",
                    "live",
                    "--gid",
                    "700000",
                    "--filename",
                    "test.json",
                    "--before",
                    "2026-09-10 12:00:00",
                ],
                env=environment,
                capture_output=True,
                text=True,
                check=False,
            )
        finally:
            server.shutdown()
            server.server_close()
            server_thread.join(timeout=1)

        self.assertEqual(completed.returncode, 0, completed.stderr)
        result = json.loads(completed.stdout)
        self.assertEqual(result["version"], 4)
        self.assertEqual(result["content"], "historic content")


if __name__ == "__main__":
    unittest.main()

#!/usr/bin/env python3
"""C++ RPC endpoint discovery uses the shared ConfigCenter credential flow."""

import argparse
import io
import json
import os
import sys
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "config-center-service-config" / "scripts"))

from cpp_rpc_debug import discover_endpoint


class EndpointAuthTest(unittest.TestCase):
    def test_endpoint_uses_clipboard_without_legacy_flag(self):
        body = json.dumps(
            {"error": 0, "data": {"sid": 56001, "ip": "127.0.0.1", "port": 8080}}
        ).encode()

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                if self.headers.get("Cookie") != "deploy_sesssion_id=clipboard-secret":
                    self.send_error(401)
                    return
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
        args = argparse.Namespace(
            base_url=f"http://127.0.0.1:{server.server_port}",
            site="live",
            gid=56000,
            cookie_env="CONFIG_CENTER_COOKIE",
            clipboard=False,
        )
        try:
            with patch.dict(os.environ, {"CONFIG_CENTER_COOKIE": ""}, clear=False):
                with patch("config_center_auth._read_clipboard", return_value="clipboard-secret"):
                    with patch("sys.stdout", new_callable=io.StringIO) as output:
                        discover_endpoint(args)
        finally:
            server.shutdown()
            server.server_close()
            server_thread.join(timeout=1)

        result = json.loads(output.getvalue())
        self.assertEqual(result["first_process"], {"sid": 56001, "ip": "127.0.0.1", "port": 8080})


if __name__ == "__main__":
    unittest.main()

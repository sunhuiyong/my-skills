"""Regression coverage for the ConfigCenter deployment shape used by live."""

# /// script
# requires-python = ">=3.12"
# dependencies = ["pytest", "httpx2[http2]==2.12.0"]
# ///
# ─── How to run ───
# uv run --with pytest --with 'httpx2[http2]==2.12.0' python -m pytest scripts/test_cpp_rpc_endpoint_deployment.py

import argparse
import io
import json
from collections.abc import Callable
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from cpp_rpc_endpoint import JsonValue, discover_endpoint, endpoint_from_item
from cpp_rpc_debug import parse_proto
from config_center_auth import CredentialScope


def test_rpc_port_wins_over_http_port() -> None:
    item: dict[str, JsonValue] = {"sid": 42001, "ip": "10.108.26.3", "port": 25201, "httpPort": 35201}
    endpoint = endpoint_from_item(item)
    assert endpoint is not None
    assert endpoint["port"] == 25201


def test_http_port_alone_is_not_a_rpc_endpoint() -> None:
    assert endpoint_from_item({"sid": 42001, "ip": "10.108.26.3", "httpPort": 35201}) is None


def test_deploy_mid_resolves_machine_in_same_session() -> None:
    calls: list[tuple[str, dict[str, JsonValue]]] = []

    class FakeClient:
        def __init__(self, *_args: str | int) -> None:
            self.closed = False

        def post(self, path: str, body: dict[str, JsonValue]) -> dict[str, JsonValue]:
            calls.append((path, body))
            if path == "server/getserverdeployinfo":
                return {"data": {"deploy": [
                    {"sid": 42002, "mid": "machine-a", "port": 25202, "httpPort": 35202},
                    {"sid": 42001, "mid": "machine-a", "port": 25201, "httpPort": 35201},
                ]}}
            if path == "machine/getmachineinfo":
                return {"data": {"id": "machine-a", "ip": [{"type": 0, "ip": "10.108.26.3"}]}}
            return {"error": 0}

        def close(self) -> None:
            self.closed = True

    def verified(
        _scope: CredentialScope,
        fetch: Callable[[str], dict[str, JsonValue]],
    ) -> dict[str, JsonValue]:
        return fetch("fixture-cookie")

    args = argparse.Namespace(base_url="https://fixture.invalid", site="live", gid=42000,
                              cookie_env="CONFIG_CENTER_COOKIE")
    with patch("cpp_rpc_endpoint.Client", FakeClient), patch("cpp_rpc_endpoint.verified_resource", verified):
        with patch("sys.stdout", new_callable=io.StringIO) as output:
            discover_endpoint(args)
    result = json.loads(output.getvalue())
    assert result["process_count"] == 2
    assert result["first_process"]["sid"] == 42001
    assert result["first_process"]["ip"] == "10.108.26.3"
    assert result["first_process"]["port"] == 25201
    assert calls.count(("machine/getmachineinfo", {"id": "machine-a"})) == 1


def test_group_ids_split_pipe_and_comma() -> None:
    with TemporaryDirectory() as directory:
        root = Path(directory)
        (root / "fixture.proto").write_text(
            'package fixture; service Auth { option (dy.rpcframe.groupids) = "140000|42000,56000"; }'
        )
        services, _, _ = parse_proto(root)
    assert services[0]["groupids"] == ["140000", "42000", "56000"]

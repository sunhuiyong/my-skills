"""Resolve a C++ process endpoint through authenticated ConfigCenter reads."""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections.abc import Callable
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "config-center-service-config" / "scripts"))

from config_center_auth import CredentialScope, verified_resource
from config_center_service_config import Client
from config_center_machine_ip import resolve_machine

type JsonValue = str | int | float | bool | None | list["JsonValue"] | dict[str, "JsonValue"]


class EndpointDiscoveryError(RuntimeError):
    """ConfigCenter did not return a usable process endpoint."""


def normal_key(value: str) -> str:
    return re.sub(r"[^a-z0-9]", "", value.lower())


def endpoint_from_item(
    item: dict[str, JsonValue],
    resolve_machine_ip: Callable[[str], str] | None = None,
) -> dict[str, JsonValue] | None:
    keys = {normal_key(str(key)): key for key in item}
    ip_key = next((keys[key] for key in ("ip", "host", "serverip", "hostip", "serverhost", "address") if key in keys), None)
    port_key = next((keys[key] for key in ("port", "serverport", "rpcport", "serviceport") if key in keys), None)
    sid_key = next((keys[key] for key in ("sid", "serverid", "processid") if key in keys), None)
    if port_key is None:
        return None
    ip = item.get(ip_key) if ip_key else None
    mid = item.get("mid")
    if ip is None and isinstance(mid, str) and mid and resolve_machine_ip is not None:
        ip = resolve_machine_ip(mid)
    if ip is None:
        return None
    return {"sid": item.get(sid_key) if sid_key else None, "ip": ip, "port": item[port_key]}


def process_candidates(
    value: JsonValue,
    resolve_machine_ip: Callable[[str], str] | None = None,
) -> list[dict[str, JsonValue]]:
    found: list[dict[str, JsonValue]] = []
    if isinstance(value, dict):
        endpoint = endpoint_from_item(value, resolve_machine_ip)
        if endpoint:
            found.append(endpoint)
        for child in value.values():
            found.extend(process_candidates(child, resolve_machine_ip))
        return found
    if isinstance(value, list):
        for child in value:
            found.extend(process_candidates(child, resolve_machine_ip))
    return found


def discover_endpoint(args: argparse.Namespace) -> None:
    scope = CredentialScope(args.base_url, args.site, args.cookie_env)

    def fetch(cookie: str) -> dict[str, JsonValue]:
        client = Client(args.base_url, args.site, cookie, 15)
        try:
            client.post("login/status", {})
            result = client.post(
                "server/getserverdeployinfo",
                {"gid": args.gid, "curpage": 1, "pgsize": 1000},
            )
            machine_ips: dict[str, str] = {}

            def resolve_ip(mid: str) -> str:
                if mid not in machine_ips:
                    machine_ips[mid] = resolve_machine(client, mid)["primary_ip"]
                return machine_ips[mid]

            return {"candidates": process_candidates(result.get("data"), resolve_ip)}
        finally:
            client.close()

    result = verified_resource(scope, fetch)
    candidates = result["candidates"]
    unique = {(item.get("sid"), str(item["ip"]), str(item["port"])): item for item in candidates}
    ordered = sorted(unique.values(), key=lambda item: (item["sid"] is None, item["sid"] or 0))
    if not ordered:
        raise EndpointDiscoveryError("ConfigCenter response has no process entry with recognizable ip/port fields")
    print(json.dumps({"gid": args.gid, "site": args.site, "process_count": len(ordered), "first_process": ordered[0], "processes": ordered}, ensure_ascii=False, indent=2))

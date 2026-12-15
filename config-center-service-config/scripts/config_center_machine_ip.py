#!/usr/bin/env python3
"""Resolve a ConfigCenter machine domain to its configured IP addresses."""

# /// script
# requires-python = ">=3.12"
# dependencies = ["httpx2[http2,brotli,zstd]==2.12.0"]
# ///

from __future__ import annotations

import argparse
import ipaddress
import json
import sys
from typing import Any

from config_center_auth import CredentialScope
from config_center_service_config import ApiError, Client, open_authenticated_client


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Resolve a ConfigCenter machine domain to its configured IP addresses."
    )
    parser.add_argument(
        "--base-url",
        required=True,
        help="ConfigCenter gateway origin, for example https://cpp.dz11.com",
    )
    parser.add_argument(
        "--site",
        choices=("dev", "live", "pre_online", "online"),
        default="live",
        help="target ConfigCenter site (default: live)",
    )
    parser.add_argument(
        "--machine-domain",
        required=True,
        help="machine domain used as the ConfigCenter machine id",
    )
    parser.add_argument(
        "--cookie-env",
        default="CONFIG_CENTER_COOKIE",
        help="environment variable containing deploy_sesssion_id",
    )
    parser.add_argument("--timeout", type=int, default=30, help="HTTP timeout in seconds")
    return parser.parse_args()


def resolve_machine(client: Client, machine_domain: str) -> dict[str, Any]:
    machine_domain = machine_domain.strip()
    if not machine_domain:
        raise ApiError("--machine-domain cannot be empty")

    data = client.post("machine/getmachineinfo", {"id": machine_domain}).get("data")
    if not isinstance(data, dict):
        raise ApiError("machine info response lacks data")

    raw_entries = data.get("ip")
    if not isinstance(raw_entries, list):
        raise ApiError("machine info response lacks an ip list")

    entries = []
    unique_ips = []
    for entry in raw_entries:
        if not isinstance(entry, dict) or not isinstance(entry.get("ip"), str):
            raise ApiError("machine info response contains an invalid ip entry")
        try:
            ip = str(ipaddress.ip_address(entry["ip"]))
        except ValueError as exc:
            raise ApiError(f"machine info response contains an invalid IP address: {entry['ip']!r}") from exc
        entries.append({"type": entry.get("type"), "ip": ip})
        if ip not in unique_ips:
            unique_ips.append(ip)

    if not unique_ips:
        raise ApiError(f"machine {machine_domain!r} has no configured IP address")

    return {
        "machine_domain": data.get("id") or machine_domain,
        "primary_ip": unique_ips[0],
        "unique_ips": unique_ips,
        "ip_entries": entries,
        "status": data.get("status"),
    }


def main() -> int:
    args = parse_args()
    client = open_authenticated_client(
        CredentialScope(args.base_url, args.site, args.cookie_env), args.timeout
    )
    try:
        result = resolve_machine(client, args.machine_domain)
    finally:
        client.close()

    print(json.dumps({"site": args.site, **result}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except ApiError as exc:
        print(f"error: {exc}", file=sys.stderr)
        raise SystemExit(2)

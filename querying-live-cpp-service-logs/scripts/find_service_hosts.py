#!/usr/bin/env python3
"""Resolve a C++ service name to its ConfigCenter gid, processes, machines and IPs (read-only)."""

# /// script
# requires-python = ">=3.12"
# dependencies = ["httpx2[http2,brotli,zstd]==2.12.0"]
# ///

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

CC_SCRIPTS = Path.home() / ".agents/skills/config-center-service-config/scripts"
sys.path.insert(0, str(CC_SCRIPTS))

from config_center_auth import CredentialScope  # noqa: E402
from config_center_service_config import ApiError, open_authenticated_client  # noqa: E402


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__)
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--service", help="exact serverName, e.g. GateServer (case-insensitive)")
    g.add_argument("--gid", type=int, help="service group id, e.g. 10000; skips name matching")
    p.add_argument("--proc", help="only keep this procName, e.g. GateServer16")
    p.add_argument("--base-url", default="https://cpp.dz11.com")
    p.add_argument("--site", default="live", choices=("dev", "live", "pre_online", "online"))
    p.add_argument("--timeout", type=int, default=30)
    return p.parse_args()


def main() -> int:
    a = parse_args()
    client = open_authenticated_client(
        CredentialScope(a.base_url, a.site, "CONFIG_CENTER_COOKIE"), a.timeout
    )
    try:
        if a.gid is not None:
            gid, service_name = a.gid, None
        else:
            # getserverlist ignores keyword/name filters and returns every service,
            # so fetch the whole list and match serverName locally.
            data = client.post("server/getserverlist", {"curpage": 1, "pgsize": 1000}).get("data") or {}
            servers = data.get("serverList") or []
            want = a.service.lower()
            hits = [s for s in servers if str(s.get("serverName", "")).lower() == want]
            if not hits:
                near = [s["serverName"] for s in servers if want in str(s.get("serverName", "")).lower()][:20]
                print(json.dumps({"error": "no exact serverName match", "candidates": near}, ensure_ascii=False))
                return 1
            gid, service_name = hits[0]["gid"], hits[0]["serverName"]

        deploy = (
            client.post("server/getserverdeployinfo", {"gid": gid, "curpage": 1, "pgsize": 1000}).get("data") or {}
        ).get("deploy") or []

        ips: dict[str, list[str]] = {}
        procs = []
        for d in deploy:
            if a.proc and d.get("procName") != a.proc:
                continue
            mid = d.get("mid")
            if mid and mid not in ips:
                info = client.post("machine/getmachineinfo", {"id": mid}).get("data") or {}
                ips[mid] = list(dict.fromkeys(e["ip"] for e in info.get("ip", []) if e.get("ip")))
            proc = d.get("procName")
            procs.append(
                {
                    "sid": d.get("sid"),
                    "procName": proc,
                    "machine": mid,
                    "ips": ips.get(mid, []),
                    "port": d.get("port"),
                    "status": d.get("status"),
                    "log_dir": f"/home/room/server/{proc}/sync_log",
                }
            )
        print(json.dumps({"site": a.site, "service": service_name, "gid": gid, "processes": procs},
                         ensure_ascii=False, indent=2))
        return 0
    finally:
        client.close()


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except ApiError as exc:
        print(f"error: {exc}", file=sys.stderr)
        raise SystemExit(2)

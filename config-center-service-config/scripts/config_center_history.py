#!/usr/bin/env python3
"""Read the newest ConfigCenter file version strictly before a timestamp."""

# /// script
# requires-python = ">=3.12"
# dependencies = ["httpx2[http2,brotli,zstd]==2.12.0"]
# ///
# ─── How to run ───
# uv run config_center_history.py --help

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from typing import NamedTuple

from config_center_auth import CredentialScope
from config_center_service_config import ApiError, Client, open_authenticated_client


SERVER_TIME_FORMAT = "%Y-%m-%d %H:%M:%S"


class HistoryQuery(NamedTuple):
    gid: int
    filename: str
    before: datetime


class ConfigVersion(NamedTuple):
    filename: str
    content: str
    contenthash: str
    updated_at: datetime
    updated_by: str
    version: int
    revision: int


def fetch_version(client: Client, query: HistoryQuery, version: int) -> ConfigVersion:
    response = client.post(
        "server/getserverconfigfileinfo",
        {"gid": query.gid, "filename": query.filename, "version": version},
    )
    data = response.get("data")
    if not isinstance(data, dict):
        raise ApiError("service config info response lacks data")
    try:
        record = ConfigVersion(
            filename=str(data["filename"]),
            content=str(data["content"]),
            contenthash=str(data["contenthash"]),
            updated_at=datetime.strptime(str(data["lastUpdateTime"]), SERVER_TIME_FORMAT),
            updated_by=str(data.get("lastUpdatePerson") or ""),
            version=int(data["version"]),
            revision=int(data["revision"]),
        )
    except (KeyError, TypeError, ValueError) as exc:
        raise ApiError("service config version response has invalid fields") from exc
    if version > 0 and record.version != version:
        raise ApiError(f"requested version {version}, but API returned version {record.version}")
    return record


def latest_version_before(client: Client, query: HistoryQuery) -> ConfigVersion:
    current = fetch_version(client, query, 0)
    if current.updated_at < query.before:
        return current

    lower = 1
    upper = current.version - 1
    found: ConfigVersion | None = None
    while lower <= upper:
        middle = (lower + upper) // 2
        candidate = fetch_version(client, query, middle)
        if candidate.updated_at < query.before:
            found = candidate
            lower = middle + 1
        else:
            upper = middle - 1

    if found is None:
        raise ApiError(
            f"{query.filename!r} has no version before {query.before.strftime(SERVER_TIME_FORMAT)}"
        )
    return found


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Read the newest ConfigCenter file version strictly before a server-local timestamp."
    )
    parser.add_argument("--base-url", required=True, help="ConfigCenter gateway origin")
    parser.add_argument(
        "--site",
        choices=("dev", "live", "pre_online", "online"),
        default="live",
        help="target ConfigCenter site (default: live)",
    )
    parser.add_argument("--gid", required=True, type=int, help="service group ID")
    parser.add_argument("--filename", required=True, help="remote configuration filename")
    parser.add_argument(
        "--before",
        required=True,
        help="exclusive cutoff in server-local time (YYYY-MM-DD HH:MM:SS)",
    )
    parser.add_argument(
        "--cookie-env",
        default="CONFIG_CENTER_COOKIE",
        help="environment variable containing deploy_sesssion_id",
    )
    parser.add_argument("--timeout", type=int, default=30, help="HTTP timeout in seconds")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    try:
        before = datetime.strptime(args.before, SERVER_TIME_FORMAT)
    except ValueError as exc:
        raise ApiError(f"--before must use {SERVER_TIME_FORMAT}") from exc

    client = open_authenticated_client(
        CredentialScope(args.base_url, args.site, args.cookie_env), args.timeout
    )
    result = latest_version_before(client, HistoryQuery(args.gid, args.filename, before))
    print(
        json.dumps(
            {
                "action": "history-before",
                "before": before.strftime(SERVER_TIME_FORMAT),
                "filename": result.filename,
                "gid": args.gid,
                "content": result.content,
                "contenthash": result.contenthash,
                "last_update_time": result.updated_at.strftime(SERVER_TIME_FORMAT),
                "last_update_person": result.updated_by,
                "version": result.version,
                "revision": result.revision,
            },
            ensure_ascii=False,
            indent=2,
            sort_keys=True,
        )
    )
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except ApiError as exc:
        print(f"error: {exc}", file=sys.stderr)
        raise SystemExit(2)

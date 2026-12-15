#!/usr/bin/env python3
"""Plan or apply a ConfigCenter service-config release over a persistent HTTP client."""
# noqa: SIZE_OK — one CLI release state machine; splitting would obscure write/reconcile ordering

# /// script
# requires-python = ">=3.12"
# dependencies = ["httpx2[http2,brotli,zstd]==2.12.0"]
# ///
# ─── How to run ───
# uv run config_center_service_config.py --help

from __future__ import annotations

import argparse
import fnmatch
import hashlib
import json
import logging
import socket
import sys
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Final
from urllib.parse import quote_from_bytes

import httpx2

from config_center_auth import ApiError, CredentialRejected, CredentialScope, cookie_value, refresh_from_clipboard, verified_resource


class WriteOutcomeUnknown(ApiError):
    """The client did not receive a response after a potentially mutating request."""


@dataclass(frozen=True)  # noqa: SLOTS_OK — explicit slots preserve the existing compact layout
class RequestPolicy:
    """Retry and timeout behavior for one API operation."""

    attempts: int
    connect_timeout: int
    request_timeout: int
    retry_interval: float
    uncertain_on_failure: bool

    __slots__ = (
        "attempts",
        "connect_timeout",
        "request_timeout",
        "retry_interval",
        "uncertain_on_failure",
    )


PREFLIGHT_CHECKS: Final = 3
PREFLIGHT_POLICY: Final = RequestPolicy(
    attempts=1,
    connect_timeout=3,
    request_timeout=3,
    retry_interval=0,
    uncertain_on_failure=False,
)
HEARTBEAT_POLICY: Final = RequestPolicy(
    attempts=3,
    connect_timeout=3,
    request_timeout=3,
    retry_interval=1,
    uncertain_on_failure=False,
)
LOCK_LOST_DETAILS: Final = ("Server not found", "Editing without lock")
LOGGER: Final = logging.getLogger(__name__)
HTTP_LIMITS: Final = httpx2.Limits(
    max_connections=200,
    max_keepalive_connections=40,
    keepalive_expiry=30.0,
)
HTTP_TIMEOUT: Final = httpx2.Timeout(connect=5.0, read=30.0, write=10.0, pool=10.0)
SOCKET_OPTIONS: Final = [(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)]


def log_request(request: httpx2.Request) -> None:
    request.extensions["request_start"] = time.perf_counter()


def log_response(response: httpx2.Response) -> None:
    started = response.request.extensions.get("request_start")
    elapsed = time.perf_counter() - started if isinstance(started, float) else 0.0
    LOGGER.debug(
        "ConfigCenter HTTP %s %s -> %d in %.3fs (%s)",
        response.request.method,
        response.request.url,
        response.status_code,
        elapsed,
        response.http_version,
    )


class Client:
    def __init__(self, base_url: str, site: str, cookie: str, timeout: int) -> None:
        if timeout <= 0:
            raise ApiError("--timeout must be greater than zero")
        self.base_url = base_url.rstrip("/")
        self.site = site
        self.cookie = cookie_value(cookie)
        self.timeout = timeout
        self.on_auth_rejected: Callable[[], None] | None = None
        transport = httpx2.HTTPTransport(
            http2=True,
            retries=3,
            limits=HTTP_LIMITS,
            socket_options=SOCKET_OPTIONS,
        )
        self._http = httpx2.Client(
            base_url=self.base_url,
            headers={
                "Cookie": f"deploy_sesssion_id={self.cookie}",
                "Content-Type": "application/json",
                "Accept": "application/json, text/plain, */*",
            },
            transport=transport,
            timeout=HTTP_TIMEOUT,
            follow_redirects=True,
            event_hooks={"request": [log_request], "response": [log_response]},
        )

    def close(self) -> None:
        self._http.close()

    def post(
        self,
        endpoint: str,
        payload: dict[str, Any],
        *,
        policy: RequestPolicy | None = None,
    ) -> dict[str, Any]:
        url = f"/{self.site}/api/{endpoint}"
        retryable = endpoint == "login/status" or endpoint.startswith(("server/get", "machine/get"))
        request_policy = policy or RequestPolicy(
            attempts=3,
            connect_timeout=min(self.timeout, 5),
            request_timeout=self.timeout,
            retry_interval=1,
            uncertain_on_failure=not retryable,
        )
        for attempt in range(request_policy.attempts):
            timeout = httpx2.Timeout(
                connect=request_policy.connect_timeout,
                read=request_policy.request_timeout,
                write=min(request_policy.request_timeout, 10),
                pool=min(request_policy.request_timeout, 10),
            )
            try:
                response = self._http.post(url, json=payload, timeout=timeout)
            except (httpx2.ConnectError, httpx2.ConnectTimeout) as exc:
                if attempt < request_policy.attempts - 1:
                    time.sleep(request_policy.retry_interval)
                    continue
                raise ApiError(
                    f"{endpoint}: connection failed after {attempt + 1} attempt(s): {exc}"
                ) from exc
            except httpx2.RequestError as exc:
                if not request_policy.uncertain_on_failure and attempt < request_policy.attempts - 1:
                    time.sleep(request_policy.retry_interval)
                    continue
                if request_policy.uncertain_on_failure:
                    raise WriteOutcomeUnknown(
                        f"{endpoint}: response not received; outcome is unknown: {exc}"
                    ) from exc
                raise ApiError(
                    f"{endpoint}: network request failed after {attempt + 1} attempt(s): {exc}"
                ) from exc

            result = self._json_result(response.content)
            if response.status_code in (401, 403) or (
                endpoint == "login/status" and result is not None and result.get("error") != 0
            ):
                self._reject_cookie()
            if result is not None and result.get("error") != 0:
                raise ApiError(f"{endpoint}: {result.get('msg') or 'API returned an unknown business error'}")
            if response.is_success:
                break
            if attempt < request_policy.attempts - 1 and not request_policy.uncertain_on_failure:
                time.sleep(request_policy.retry_interval)
                continue
            if request_policy.uncertain_on_failure:
                raise WriteOutcomeUnknown(
                    f"{endpoint}: HTTP {response.status_code} without a business result; outcome is unknown"
                )
            raise ApiError(f"{endpoint}: HTTP {response.status_code}")

        result = self._json_result(response.content)
        if result is None:
            if endpoint == "login/status":
                self._reject_cookie()
            raise ApiError(f"{endpoint}: API returned non-JSON content")
        if result.get("error") != 0:
            raise ApiError(f"{endpoint}: {result.get('msg') or 'API returned an unknown business error'}")
        return result

    def _reject_cookie(self) -> None:
        refresh = self.on_auth_rejected
        self.on_auth_rejected = None
        if refresh is not None:
            refresh()
            raise CredentialRejected("ConfigCenter Cookie expired; a fresh Cookie was cached, but the operation was not replayed")
        raise CredentialRejected("ConfigCenter rejected the Cookie")

    @staticmethod
    def _json_result(raw: bytes) -> dict[str, Any] | None:
        try:
            result = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            return None
        return result if isinstance(result, dict) else None


def open_authenticated_client(scope: CredentialScope, timeout: int) -> Client:
    """Verify the selected site's Cookie and keep that HTTP client for later calls."""
    client: Client | None = None

    def verify(cookie: str) -> Client:
        nonlocal client
        client = Client(scope.base_url, scope.site, cookie, timeout)
        try:
            client.post("login/status", {})
        except ApiError:
            client.close()
            raise
        return client

    try:
        authenticated = verified_resource(scope, verify)

        def refresh() -> None:
            def verify_replacement(cookie: str) -> None:
                replacement = Client(scope.base_url, scope.site, cookie, timeout)
                try:
                    replacement.post("login/status", {})
                finally:
                    replacement.close()

            refresh_from_clipboard(scope, verify_replacement)

        authenticated.on_auth_rejected = refresh
        return authenticated
    except ApiError:
        if client is not None:
            client.close()
        raise


class LockLease:
    """Keep a ConfigCenter server-group lock alive like the web UI does."""

    def __init__(self, client: Client, gid: int, interval: float) -> None:
        if interval <= 0:
            raise ApiError("--lock-heartbeat-seconds must be greater than zero")
        self.client = client
        self.gid = gid
        self.interval = interval
        self._stop = threading.Event()
        self._lost = threading.Event()
        self._lost_reason: str | None = None
        self._thread = threading.Thread(target=self._run, daemon=True)

    def start(self) -> None:
        self._thread.start()

    def _renew(self) -> None:
        try:
            self.client.post("server/modifing", {"gid": self.gid}, policy=HEARTBEAT_POLICY)
        except ApiError as exc:
            if any(detail in str(exc) for detail in LOCK_LOST_DETAILS):
                self._lost_reason = str(exc)
                self._lost.set()
                self._stop.set()
                return
            print(f"warning: service lock heartbeat failed; continuing with readback verification: {exc}", file=sys.stderr)

    def _run(self) -> None:
        while not self._stop.wait(self.interval):
            self._renew()

    def stop(self) -> None:
        self._stop.set()
        if self._thread.is_alive():
            self._thread.join(timeout=self.interval + 1)

    def ensure_held(self) -> None:
        if self._lost.is_set():
            raise ApiError(f"service lock was lost: {self._lost_reason}")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Plan or apply a ConfigCenter service-config release. Plans are read-only by default."
    )
    parser.add_argument("--base-url", required=True, help="ConfigCenter gateway origin, for example https://cpp.dz11.com")
    parser.add_argument("--site", choices=("dev", "live", "pre_online", "online"), default="live", help="target ConfigCenter site (default: live)")
    parser.add_argument("--gid", required=True, type=int, help="service group ID")
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--file", type=Path, help="local configuration file to compare, add, update, or deploy")
    source.add_argument("--compare-dir", type=Path, help="local directory to compare with remote configurations")
    parser.add_argument("--glob", default="*", help="basename glob used with --compare-dir (default: *)")
    parser.add_argument("--filename", help="remote filename; defaults to the local basename")
    parser.add_argument("--relative-path", help="remote config path relative to the service deployment directory")
    parser.add_argument("--description", help="description for a newly created configuration")
    parser.add_argument("--processes", help="comma-separated sid list; defaults to current targets or all service processes")
    parser.add_argument("--cookie-env", default="CONFIG_CENTER_COOKIE", help="environment variable containing deploy_sesssion_id")
    parser.add_argument("--apply", action="store_true", help="perform the write operations; omit for a read-only plan")
    parser.add_argument("--lock", action="store_true", help="deprecated compatibility flag; --apply locks existing configs automatically")
    parser.add_argument("--lock-heartbeat-seconds", type=float, default=5, help="server lock renewal interval in seconds (default: 5)")
    parser.add_argument("--timeout", type=int, default=30, help="HTTP timeout in seconds")
    return parser.parse_args()


def config_list(client: Client, gid: int) -> list[dict[str, Any]]:
    data = client.post("server/getserverconfigfilelist", {"gid": gid, "curpage": 1, "pgsize": 1000}).get("data") or {}
    configs = data.get("configFileList")
    if configs is None:
        raise ApiError("service config list response lacks configFileList")
    return configs


def normalized_content(path: Path) -> bytes:
    """Match the front end's JSON.stringify(value, null, 4) representation."""
    content = path.read_bytes()
    if path.suffix.lower() != ".json":
        return content
    try:
        parsed = json.loads(content.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ApiError(f"invalid JSON configuration: {path}") from exc
    return json.dumps(parsed, ensure_ascii=False, indent=4).encode("utf-8")


def compare_directory(directory: Path, pattern: str, configs: list[dict[str, Any]], gid: int) -> dict[str, Any]:
    if not directory.is_dir():
        raise ApiError(f"comparison directory not found: {directory}")
    paths = sorted(path for path in directory.iterdir() if path.is_file() and fnmatch.fnmatch(path.name, pattern))
    if not paths:
        raise ApiError(f"comparison directory has no files matching {pattern!r}: {directory}")

    local = {path.name: hashlib.md5(normalized_content(path)).hexdigest() for path in paths}
    remote = {
        item["filename"]: item
        for item in configs
        if item.get("filename") and fnmatch.fnmatch(item["filename"], pattern)
    }
    matched = []
    mismatched = []
    for filename in sorted(set(local) & set(remote)):
        item = {
            "filename": filename,
            "local_md5": local[filename],
            "remote_md5": remote[filename].get("contenthash"),
            "remote_version": remote[filename].get("version"),
            "remote_revision": remote[filename].get("revision"),
            "rpath": remote[filename].get("rpath"),
        }
        (matched if item["local_md5"] == item["remote_md5"] else mismatched).append(item)

    only_local = [{"filename": name, "local_md5": local[name]} for name in sorted(set(local) - set(remote))]
    only_remote = [
        {
            "filename": name,
            "remote_md5": remote[name].get("contenthash"),
            "remote_version": remote[name].get("version"),
            "remote_revision": remote[name].get("revision"),
            "rpath": remote[name].get("rpath"),
        }
        for name in sorted(set(remote) - set(local))
    ]
    missing_remote_hash = sorted(name for name, item in remote.items() if not item.get("contenthash"))
    return {
        "action": "compare",
        "apply": False,
        "gid": gid,
        "glob": pattern,
        "summary": {
            "local": len(local),
            "remote": len(remote),
            "matched": len(matched),
            "mismatched": len(mismatched),
            "only_local": len(only_local),
            "only_remote": len(only_remote),
            "missing_remote_hash": len(missing_remote_hash),
        },
        "matched": matched,
        "mismatched": mismatched,
        "only_local": only_local,
        "only_remote": only_remote,
        "missing_remote_hash": missing_remote_hash,
    }


def process_ids(client: Client, gid: int) -> list[int]:
    data = client.post("server/getserverdeployinfo", {"gid": gid, "curpage": 1, "pgsize": 1000}).get("data") or {}
    processes = data.get("deploy") or []
    return sorted({item["sid"] for item in processes if item.get("sid") is not None})


def deployment_entries(client: Client, gid: int, filename: str) -> list[dict[str, Any]]:
    data = client.post("server/getserverconfigfiledeploy", {"gid": gid, "filename": filename}).get("data") or {}
    return data.get("deploy") or []


def config_info(client: Client, gid: int, filename: str) -> dict[str, Any]:
    data = client.post(
        "server/getserverconfigfileinfo", {"gid": gid, "filename": filename, "version": 0}
    ).get("data")
    if not data:
        raise ApiError("service config info response lacks data")
    return data


def service_etcd_info_id(client: Client, gid: int) -> Any | None:
    """Return the compatibility ID required by older deployed write APIs."""
    data = client.post("server/getserverbaseinfo", {"gid": gid}).get("data") or {}
    return data.get("etcdInfoId")

def requested_processes(value: str | None) -> list[int] | None:
    if value is None:
        return None
    try:
        process_ids = sorted({int(item.strip()) for item in value.split(",") if item.strip()})
    except ValueError as exc:
        raise ApiError("--processes must be a comma-separated sid list") from exc
    if not process_ids:
        raise ApiError("--processes cannot be empty")
    return process_ids


def choose_relative_path(args: argparse.Namespace, configs: list[dict[str, Any]], filename: str) -> str:
    if args.relative_path:
        return args.relative_path
    paths = {item.get("rpath") for item in configs if item.get("rpath")}
    if len(paths) == 1:
        return paths.pop()
    raise ApiError(
        f"new configuration {filename!r} needs --relative-path; the service has no unique existing rpath to inherit"
    )


def print_plan(plan: dict[str, Any]) -> None:
    print(json.dumps(plan, ensure_ascii=False, indent=2, sort_keys=True))


def verify(
    client: Client,
    gid: int,
    filename: str,
    target_ids: list[int],
    version: int,
    revision: int,
    attempts: int = 6,
    interval: float = 1,
) -> None:
    stale = target_ids
    for attempt in range(attempts):
        entries = deployment_entries(client, gid, filename)
        by_sid = {item.get("sid"): item for item in entries}
        stale = [
            sid
            for sid in target_ids
            if sid not in by_sid
            or by_sid[sid].get("version") != version
            or by_sid[sid].get("revision") != revision
        ]
        if not stale:
            return
        if attempt < attempts - 1:
            time.sleep(interval)
    raise ApiError(f"verification failed: sid {stale} does not have version {version}, revision {revision}")


def update_config_content(
    client: Client,
    *,
    gid: int,
    filename: str,
    encoded_content: str,
    source_hash: str,
    previous_version: int,
    previous_revision: int,
    etcd_info_id: Any | None = None,
    reconcile_attempts: int = 6,
    reconcile_interval: float = 1,
) -> dict[str, Any]:
    unknown: WriteOutcomeUnknown | None = None
    payload = {
        "gid": gid,
        "filename": filename,
        "content": encoded_content,
        "contenthash": source_hash,
    }
    if etcd_info_id is not None:
        payload["etcdInfoId"] = etcd_info_id
    try:
        client.post("server/modserverconfigcontent", payload)
    except WriteOutcomeUnknown as exc:
        unknown = exc

    for attempt in range(reconcile_attempts):
        info = config_info(client, gid, filename)
        if (info.get("version"), info.get("revision")) != (previous_version, previous_revision):
            if unknown:
                print("warning: content update response was lost; remote version confirms the update", file=sys.stderr)
            return info
        if attempt < reconcile_attempts - 1:
            time.sleep(reconcile_interval)

    if unknown:
        raise WriteOutcomeUnknown(f"{unknown}; remote state did not confirm the update; rerun the same command safely")
    raise ApiError("content update returned success but remote version did not change")


def deploy_config(
    client: Client,
    *,
    gid: int,
    filename: str,
    target_ids: list[int],
    version: int,
    revision: int,
    verify_attempts: int = 6,
    verify_interval: float = 1,
) -> None:
    unknown: WriteOutcomeUnknown | None = None
    try:
        client.post(
            "server/modserverconfigdeploy",
            {"gid": gid, "filename": filename, "version": version, "deploy": target_ids},
        )
    except WriteOutcomeUnknown as exc:
        unknown = exc

    try:
        verify(client, gid, filename, target_ids, version, revision, verify_attempts, verify_interval)
    except ApiError as exc:
        if unknown:
            raise WriteOutcomeUnknown(f"{unknown}; deployment readback did not confirm every target; rerun the same command safely") from exc
        raise
    if unknown:
        print("warning: deploy response was lost; per-process readback confirms success", file=sys.stderr)


def main() -> int:
    args = parse_args()

    if args.compare_dir:
        if args.apply or args.lock:
            raise ApiError("--compare-dir is read-only and cannot be combined with --apply or --lock")
        if any((args.filename, args.relative_path, args.description, args.processes)):
            raise ApiError("--compare-dir cannot be combined with file release options")
        if not args.compare_dir.is_dir():
            raise ApiError(f"comparison directory not found: {args.compare_dir}")
    else:
        if not args.file.is_file():
            raise ApiError(f"configuration file not found: {args.file}")
        raw_content = normalized_content(args.file)
        if not raw_content:
            raise ApiError("configuration file is empty")
        if len(raw_content) > 1_024_000:
            raise ApiError("configuration file exceeds the 1,024,000-byte platform limit")

    client = open_authenticated_client(
        CredentialScope(args.base_url, args.site, args.cookie_env), args.timeout
    )
    configs = config_list(client, args.gid)
    if args.compare_dir:
        print_plan(compare_directory(args.compare_dir, args.glob, configs, args.gid))
        return 0

    filename = args.filename or args.file.name
    remote_entry = next((item for item in configs if item.get("filename") == filename), None)
    explicit_targets = requested_processes(args.processes)
    source_hash = hashlib.md5(raw_content).hexdigest()

    if remote_entry:
        info = config_info(client, args.gid, filename)
        current_deployments = deployment_entries(client, args.gid, filename)
        current_targets = sorted({item["sid"] for item in current_deployments if item.get("sid") is not None})
        targets = explicit_targets if explicit_targets is not None else current_targets
        if not targets:
            targets = process_ids(client, args.gid)
        if not targets:
            raise ApiError("existing config has no targets and this service has no deployable processes")
        current_version = info.get("version")
        current_revision = info.get("revision")
        deployment_by_sid = {item.get("sid"): item for item in current_deployments}
        deployment_stale = any(
            sid not in deployment_by_sid
            or deployment_by_sid[sid].get("version") != current_version
            or deployment_by_sid[sid].get("revision") != current_revision
            for sid in targets
        )
        action = "update" if info.get("contenthash") != source_hash else "deploy" if deployment_stale else "noop"
        plan = {
            "action": action,
            "apply": args.apply,
            "gid": args.gid,
            "filename": filename,
            "local_md5": source_hash,
            "remote_md5": info.get("contenthash"),
            "remote_version": info.get("version"),
            "remote_revision": info.get("revision"),
            "target_sids": targets,
        }
    else:
        targets = explicit_targets if explicit_targets is not None else process_ids(client, args.gid)
        if not targets:
            raise ApiError("new config needs --processes because no deployable service process was found")
        relative_path = choose_relative_path(args, configs, filename)
        plan = {
            "action": "add",
            "apply": args.apply,
            "gid": args.gid,
            "filename": filename,
            "local_md5": source_hash,
            "relative_path": relative_path,
            "description": args.description or f"Managed service config: {filename}",
            "target_sids": targets,
        }

    print_plan(plan)
    if not args.apply:
        return 0
    if plan["action"] != "noop":
        for _ in range(PREFLIGHT_CHECKS):
            client.post("login/status", {}, policy=PREFLIGHT_POLICY)

    etcd_info_id = service_etcd_info_id(client, args.gid) if plan["action"] == "update" else None

    locked = False
    lease: LockLease | None = None
    try:
        # addserverconfigfile acquires and releases its own group lock. Updates need
        # the UI-equivalent lease because they span separate content/deploy requests.
        if plan["action"] in ("update", "deploy"):
            locked = True
            client.post("server/premodify", {"gid": args.gid})
            lease = LockLease(client, args.gid, args.lock_heartbeat_seconds)
            lease.start()
            lease.ensure_held()

        encoded_content = quote_from_bytes(raw_content, safe="")
        if plan["action"] == "add":
            client.post(
                "server/addserverconfigfile",
                {
                    "gid": args.gid,
                    "filename": filename,
                    "rpath": plan["relative_path"],
                    "fileDesc": plan["description"],
                    "content": encoded_content,
                    "contenthash": source_hash,
                    "deploy": targets,
                },
            )
            info = config_info(client, args.gid, filename)
            version, revision = info.get("version"), info.get("revision")
        else:
            if plan["action"] == "update":
                info = update_config_content(
                    client,
                    gid=args.gid,
                    filename=filename,
                    encoded_content=encoded_content,
                    source_hash=source_hash,
                    previous_version=plan["remote_version"],
                    previous_revision=plan["remote_revision"],
                    etcd_info_id=etcd_info_id,
                )
            else:
                info = config_info(client, args.gid, filename)
            version, revision = info.get("version"), info.get("revision")
            if version is None or revision is None:
                raise ApiError("updated config has no version or revision")
            if plan["action"] in ("update", "deploy"):
                if lease:
                    lease.ensure_held()
                deploy_config(
                    client,
                    gid=args.gid,
                    filename=filename,
                    target_ids=targets,
                    version=version,
                    revision=revision,
                )

        if version is None or revision is None:
            raise ApiError("updated config has no version or revision")
        if plan["action"] in ("add", "noop"):
            verify(client, args.gid, filename, targets, version, revision)
        print(json.dumps({"result": "success", "action": plan["action"], "gid": args.gid, "filename": filename, "remote_md5": info.get("contenthash"), "version": version, "revision": revision, "target_sids": targets}, ensure_ascii=False))
        return 0
    finally:
        if lease:
            lease.stop()
        if locked:
            try:
                client.post("server/endmodify", {"gid": args.gid})
            except ApiError as exc:
                if "Editing without lock" in str(exc):
                    print("warning: service lock had already expired or been released; no unlock action remained", file=sys.stderr)
                else:
                    print(f"warning: release lock may remain; unlock failed: {exc}", file=sys.stderr)


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except ApiError as exc:
        print(f"error: {exc}", file=sys.stderr)
        raise SystemExit(2)

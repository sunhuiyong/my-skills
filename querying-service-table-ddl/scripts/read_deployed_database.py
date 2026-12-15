#!/usr/bin/env -S uv run --python 3.12
# /// script
# requires-python = "==3.12.*"
# dependencies = ["httpx2[http2,brotli,zstd]==2.12.0"]
# ///
"""Read only explicitly selected database fields from deployed ConfigCenter JSON."""

import argparse
import contextlib
import io
import json
from pathlib import Path
import re
import sys


class DeploymentError(RuntimeError):
    """A sanitized deployed-configuration read failure."""


def integer(value, minimum=1):
    if isinstance(value, bool) or not re.fullmatch(r"[0-9]+", str(value)):
        raise DeploymentError("invalid integer field")
    result = int(value)
    if result < minimum:
        raise DeploymentError("integer field out of range")
    return result


def text(value):
    if not isinstance(value, str) or not value.strip() or any(ord(c) < 32 for c in value):
        raise DeploymentError("invalid text field")
    return value


def request(client, endpoint, payload):
    try:
        result = client.post("server/" + endpoint, payload)
    except Exception:
        raise DeploymentError(endpoint + ": read failed") from None
    if not isinstance(result, dict) or result.get("error") != 0 or not isinstance(result.get("data"), dict):
        raise DeploymentError(endpoint + ": invalid response")
    return result["data"]


def pages(client, endpoint, key, payload, args, identity):
    rows, seen, total = [], set(), None
    for page in range(1, args.max_pages + 1):
        data = request(client, endpoint, dict(payload, curpage=page, pgsize=args.pagesize))
        count = integer(data.get("count"), 0)
        batch = data.get(key)
        if total is not None and total != count:
            raise DeploymentError(endpoint + ": total changed")
        total = count
        if not isinstance(batch, list) or len(batch) > args.pagesize:
            raise DeploymentError(endpoint + ": invalid page")
        if not batch and len(rows) < total:
            raise DeploymentError(endpoint + ": premature empty page")
        for row in batch:
            if not isinstance(row, dict):
                raise DeploymentError(endpoint + ": invalid row")
            ident = integer(row.get(identity))
            if ident in seen:
                raise DeploymentError(endpoint + ": duplicate identity or page")
            seen.add(ident)
            rows.append(row)
        if len(rows) > total:
            raise DeploymentError(endpoint + ": inconsistent total")
        if len(rows) == total:
            return rows
    raise DeploymentError(endpoint + ": page limit exceeded")


def lookup(value, path):
    try:
        for part in path.split("."):
            if isinstance(value, dict):
                value = value[part]
            elif isinstance(value, list) and part.isascii() and part.isdecimal():
                value = value[int(part)]
            else:
                raise KeyError
        return value
    except (KeyError, IndexError, ValueError):
        raise DeploymentError("configuration path missing or invalid") from None


def connection(config, path, args):
    node = lookup(config, path)
    host = text(lookup(node, args.host_key))
    if any(c.isspace() or c in ":/@?\\#%" for c in host):
        raise DeploymentError("invalid database host")
    if not host.rstrip("."):
        raise DeploymentError("invalid database host")
    port = integer(lookup(node, args.port_key))
    if port > 65535:
        raise DeploymentError("invalid database port")
    schema = text(lookup(node, args.schema_key)) if args.schema_key else None
    return host, port, schema


def read_targets(client, args):
    """Read deployment evidence through four fixed read-only endpoints."""
    services = pages(client, "getserverlist", "serverList", {
        "gid": args.gid or 0, "servername": args.server_name or "",
    }, args, "gid")
    matches = []
    for row in services:
        gid, name = integer(row.get("gid")), text(row.get("serverName"))
        if (args.gid is not None and gid == args.gid) or (args.server_name is not None and name == args.server_name):
            matches.append({"gid": gid, "name": name})
    if len(matches) != 1:
        raise DeploymentError("service identity missing or ambiguous")
    service = matches[0]
    gid = service["gid"]
    deployed = pages(client, "getserverdeployinfo", "deploy", {"gid": gid}, args, "sid")
    processes = {integer(row.get("sid")): text(row.get("procName")) for row in deployed}
    selected = set(args.sid) if args.sid else set(processes)
    if not selected or not selected <= processes.keys():
        raise DeploymentError("selected processes missing")
    data = request(client, "getserverconfigfiledeploy", {"gid": gid, "filename": args.filename})
    if not isinstance(data.get("deploy"), list):
        raise DeploymentError("getserverconfigfiledeploy: invalid deployments")
    versions = {}
    for row in data["deploy"]:
        if not isinstance(row, dict):
            raise DeploymentError("getserverconfigfiledeploy: invalid row")
        sid = integer(row.get("sid"))
        if sid in versions:
            raise DeploymentError("getserverconfigfiledeploy: duplicate process")
        versions[sid] = (integer(row.get("version"), 0), integer(row.get("revision"), 0))
    if not selected <= versions.keys() or any(versions[sid][0] == 0 for sid in selected):
        raise DeploymentError("selected configuration not deployed")
    configs = {}
    for version in sorted({versions[sid][0] for sid in selected}):
        data = request(client, "getserverconfigfileinfo", {"gid": gid, "filename": args.filename, "version": version})
        if "version" in data and integer(data["version"]) != version:
            raise DeploymentError("getserverconfigfileinfo: version mismatch")
        try:
            if not isinstance(data.get("content"), str):
                raise ValueError
            configs[version] = json.loads(data["content"])
        except (ValueError, TypeError):
            raise DeploymentError("getserverconfigfileinfo: invalid JSON content") from None
    targets = {}
    for sid in sorted(selected):
        version, revision = versions[sid]
        process = {"sid": sid, "name": processes[sid], "version": version, "revision": revision}
        for path in args.connection_path:
            host, port, schema = connection(configs[version], path, args)
            key = (host.rstrip(".").lower(), port, schema)
            target = targets.setdefault(key, {"host": host, "port": port, "schema": schema, "processes": []})
            if process not in target["processes"]:
                target["processes"].append(process)
    return {"site": args.site, "service": service, "config_file": args.filename,
            "key_paths": {"connections": args.connection_path, "host": args.host_key,
                          "port": args.port_key, "schema": args.schema_key},
            "targets": list(targets.values())}


class Parser(argparse.ArgumentParser):
    def error(self, message):
        raise DeploymentError("invalid command line; use --help")


def positive(value):
    try:
        return integer(value)
    except DeploymentError:
        raise argparse.ArgumentTypeError("positive integer required") from None


def parse_args(argv):
    parser = Parser(description=__doc__)
    parser.add_argument("--site", choices=("live", "online"), required=True)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--server-name")
    group.add_argument("--gid", type=positive)
    parser.add_argument("--sid", type=positive, action="append")
    parser.add_argument("--filename", required=True)
    parser.add_argument("--connection-path", action="append", required=True)
    parser.add_argument("--host-key", required=True)
    parser.add_argument("--port-key", required=True)
    parser.add_argument("--schema-key")
    parser.add_argument("--max-pages", type=positive, default=100)
    parser.add_argument("--pagesize", type=positive, default=1000)
    args = parser.parse_args(argv)
    text(args.filename)
    if args.server_name is not None:
        text(args.server_name)
    for path in args.connection_path + [args.host_key, args.port_key] + ([args.schema_key] if args.schema_key else []):
        if not path or any(not part or part.strip() != part for part in path.split(".")):
            raise DeploymentError("invalid configuration key path")
        if re.search(r"password|passwd|pwd|secret|token|credential|private.?key|cookie", path, re.I):
            raise DeploymentError("sensitive configuration key forbidden")
    if args.schema_key == "" or (args.sid and len(args.sid) != len(set(args.sid))):
        raise DeploymentError("invalid duplicate process or schema path")
    return args


def open_client(args):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "config-center-service-config" / "scripts"))
    from config_center_auth import CredentialScope
    from config_center_service_config import open_authenticated_client
    return open_authenticated_client(CredentialScope("https://cpp.dz11.com", args.site, "CONFIG_CENTER_COOKIE"), timeout=15)


def main(argv=None):
    client = None
    stage = "authentication"
    try:
        args = parse_args(argv)
        # Shared authentication may emit diagnostics; never forward raw upstream errors.
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            try:
                client = open_client(args)
                stage = "deployment read"
                result = read_targets(client, args)
            finally:
                if client is not None:
                    client.close()
        print(json.dumps(result, ensure_ascii=False))
        return 0
    except DeploymentError as exc:
        print("config-center: " + str(exc), file=sys.stderr)
    except Exception:
        print("config-center: " + stage + " failed", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())

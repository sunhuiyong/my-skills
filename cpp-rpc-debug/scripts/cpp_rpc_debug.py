#!/usr/bin/env python3
"""Resolve C++ RPC schemas and discover a service process for JSON HTTP debugging."""
# /// script
# requires-python = ">=3.12"
# dependencies = ["httpx2[http2]==2.12.0"]
# ///
# ─── How to run ───
# uv run cpp_rpc_debug.py --help
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

from cpp_rpc_endpoint import discover_endpoint


RPC_RE = re.compile(
    r"\brpc\s+(?P<name>[A-Za-z_]\w*)\s*\(\s*(?P<request>[.A-Za-z_][.\w]*)\s*\)\s*"
    r"returns\s*\(\s*(?P<response>[.A-Za-z_][.\w]*)\s*\)",
    re.S,
)
SERVICE_RE = re.compile(r"\bservice\s+(?P<name>[A-Za-z_]\w*)\s*\{")
MESSAGE_RE = re.compile(r"\bmessage\s+(?P<name>[A-Za-z_]\w*)\s*\{")
ENUM_RE = re.compile(r"\benum\s+(?P<name>[A-Za-z_]\w*)\s*\{")
PACKAGE_RE = re.compile(r"\bpackage\s+([.A-Za-z_][.\w]*)\s*;")
FIELD_RE = re.compile(
    r"\b(?P<label>optional|required|repeated)\s+"
    r"(?P<type>[.A-Za-z_][.\w]*(?:\s*<\s*[.A-Za-z_][.\w]*\s*,\s*[.A-Za-z_][.\w]*\s*>)?)\s+"
    r"(?P<name>[A-Za-z_]\w*)\s*=\s*(?P<number>\d+)"
    r"(?P<options>\s*\[[^;]*\])?\s*;"
)
ENUM_VALUE_RE = re.compile(r"\b([A-Za-z_]\w*)\s*=\s*(-?\d+)\s*;")


def strip_comments(text: str) -> str:
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    return re.sub(r"//[^\n]*", "", text)


def matching_brace(text: str, opening: int) -> int:
    depth = 0
    in_string = False
    escaped = False
    for index in range(opening, len(text)):
        char = text[index]
        if in_string:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                in_string = False
            continue
        if char == '"':
            in_string = True
        elif char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                return index
    raise ValueError("unclosed proto block")


def blocks(text: str, pattern: re.Pattern[str]) -> list[tuple[str, str]]:
    result = []
    for match in pattern.finditer(text):
        opening = text.find("{", match.start(), match.end())
        closing = matching_brace(text, opening)
        result.append((match.group("name"), text[opening + 1 : closing]))
    return result


def option_value(options: str, name: str) -> str | None:
    match = re.search(rf"\(\s*{re.escape(name)}\s*\)\s*=\s*\"([^\"]*)\"", options)
    return match.group(1) if match else None


def short_name(type_name: str) -> str:
    return type_name.rsplit(".", 1)[-1]


def json_kind(type_name: str, repeated: bool, enums: dict[str, list[str]]) -> str:
    if repeated:
        return "array"
    if short_name(type_name) in enums or type_name in enums:
        return "string or integer enum value"
    if type_name in {"string", "bytes"}:
        return "string"
    if type_name == "bool":
        return "boolean"
    if type_name in {"double", "float"}:
        return "number"
    if type_name in {"int32", "int64", "sint32", "sint64", "uint32", "uint64", "fixed32", "fixed64", "sfixed32", "sfixed64"}:
        return "integer"
    return "object"


def read_proto(path: Path) -> str:
    raw = path.read_bytes()
    for encoding in ("utf-8", "gb18030", "latin-1"):
        try:
            return raw.decode(encoding)
        except UnicodeDecodeError:
            continue
    raise RuntimeError(f"unable to decode proto file: {path}")


def parse_proto(proto_dir: Path) -> tuple[list[dict[str, Any]], dict[str, dict[str, Any]], dict[str, list[str]]]:
    services: list[dict[str, Any]] = []
    messages: dict[str, dict[str, Any]] = {}
    enums: dict[str, list[str]] = {}
    paths = sorted(proto_dir.rglob("*.proto"))
    if not paths:
        raise RuntimeError(f"no .proto files found under {proto_dir}")

    for path in paths:
        text = strip_comments(read_proto(path))
        package_match = PACKAGE_RE.search(text)
        package = package_match.group(1).lstrip(".") if package_match else ""

        for enum_name, body in blocks(text, ENUM_RE):
            values = [name for name, _ in ENUM_VALUE_RE.findall(body)]
            enums[f"{package}.{enum_name}" if package else enum_name] = values
            enums[enum_name] = values

        for message_name, body in blocks(text, MESSAGE_RE):
            fields = []
            for match in FIELD_RE.finditer(body):
                field_type = match.group("type").replace(" ", "")
                options = match.group("options") or ""
                field = {
                    "name": match.group("name"),
                    "proto_name": match.group("name"),
                    "number": int(match.group("number")),
                    "label": match.group("label"),
                    "type": field_type,
                    "json_kind": json_kind(field_type, match.group("label") == "repeated", enums),
                }
                stt_name = option_value(options, "dy.rpcframe.stt_name")
                if stt_name:
                    field["stt_name"] = stt_name
                fields.append(field)
            qualified = f"{package}.{message_name}" if package else message_name
            messages[qualified] = {"name": message_name, "qualified_name": qualified, "file": str(path), "fields": fields}
            messages.setdefault(message_name, messages[qualified])

        for service_name, body in blocks(text, SERVICE_RE):
            methods = []
            groupids_match = re.search(r"\(\s*dy\.rpcframe\.groupids\s*\)\s*=\s*\"([^\"]*)\"", body)
            for rpc in RPC_RE.finditer(body):
                methods.append({
                    "name": rpc.group("name"),
                    "request": rpc.group("request").lstrip("."),
                    "response": rpc.group("response").lstrip("."),
                })
            services.append({
                "package": package,
                "name": service_name,
                "qualified_name": f"{package}.{service_name}" if package else service_name,
                "file": str(path),
                "groupids": re.split(r"[,|]", groupids_match.group(1)) if groupids_match else [],
                "methods": methods,
            })
    return services, messages, enums


def resolve_schema(proto_dir: Path, method: str) -> dict[str, Any]:
    services, messages, enums = parse_proto(proto_dir)
    normalized = method.strip().lstrip("/")
    parts = normalized.split(".")
    if len(parts) < 2:
        raise RuntimeError("RPC method must look like package.Service.method")
    rpc_name = parts[-1]
    service_name = parts[-2]
    package = ".".join(parts[:-2])
    matches = []
    for service in services:
        if service["name"] != service_name or (package and service["package"] != package):
            continue
        for rpc in service["methods"]:
            if rpc["name"] == rpc_name:
                matches.append((service, rpc))
    if len(matches) != 1:
        if not matches:
            raise RuntimeError(f"RPC method not found in {proto_dir}: {method}")
        raise RuntimeError(f"RPC method is ambiguous; qualify it with its package: {method}")

    service, rpc = matches[0]
    request = messages.get(rpc["request"]) or messages.get(short_name(rpc["request"]))
    response = messages.get(rpc["response"]) or messages.get(short_name(rpc["response"]))
    if request is None:
        raise RuntimeError(f"request message not found: {rpc['request']}")
    return {
        "method": f"/{service['qualified_name']}.{rpc['name']}",
        "proto_file": service["file"],
        "service": service["qualified_name"],
        "groupids": service["groupids"],
        "request": {**rpc, "message": request},
        "response": {**rpc, "message": response} if response else {"type": rpc["response"]},
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="C++ RPC schema and ConfigCenter endpoint helper")
    subparsers = parser.add_subparsers(dest="command", required=True)

    schema = subparsers.add_parser("schema", help="resolve RPC and print request fields")
    schema.add_argument("--proto-dir", type=Path, default=Path("/Users/sunhuiyong/Documents/workspace/stt_dy_common/proto"))
    schema.add_argument("--method", required=True)

    endpoint = subparsers.add_parser("endpoint", help="query the first process endpoint from ConfigCenter")
    endpoint.add_argument("--base-url", required=True)
    endpoint.add_argument("--site", choices=("dev", "live", "pre_online", "online"), default="live")
    endpoint.add_argument("--gid", required=True, type=int)
    endpoint.add_argument("--cookie-env", default="CONFIG_CENTER_COOKIE")
    endpoint.add_argument("--clipboard", action="store_true", help="legacy flag; clipboard fallback is automatic")

    args = parser.parse_args()
    try:
        if args.command == "schema":
            print(json.dumps(resolve_schema(args.proto_dir, args.method), ensure_ascii=False, indent=2))
        else:
            discover_endpoint(args)
        return 0
    except (OSError, RuntimeError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())

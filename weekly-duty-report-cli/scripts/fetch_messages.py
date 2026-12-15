#!/usr/bin/env python3
"""Fetch every chat message in a time range using lark-cli and emit JSON."""

import argparse
import json
import subprocess
import sys


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--chat-id", required=True)
    parser.add_argument("--start", required=True, help="ISO 8601 inclusive start")
    parser.add_argument("--end", required=True, help="ISO 8601 exclusive end")
    parser.add_argument("--page-size", type=int, default=50, help="Messages per page (1-50, default: 50)")
    args = parser.parse_args()
    if not 1 <= args.page_size <= 50:
        parser.error("--page-size must be between 1 and 50")

    messages = []
    page_token = None
    seen_tokens = set()
    page = 0

    while True:
        command = [
            "lark-cli", "im", "+chat-messages-list",
            "--chat-id", args.chat_id,
            "--start", args.start,
            "--end", args.end,
            "--order", "asc",
            "--page-size", str(args.page_size),
            "--json",
        ]
        if page_token:
            command.extend(["--page-token", page_token])

        result = subprocess.run(command, capture_output=True, text=True, check=False)
        if result.returncode:
            print(result.stderr.strip() or f"lark-cli exited {result.returncode}", file=sys.stderr)
            return result.returncode or 1
        try:
            envelope = json.loads(result.stdout)
        except json.JSONDecodeError as exc:
            print(f"Invalid JSON from lark-cli on page {page + 1}: {exc}", file=sys.stderr)
            return 1

        if envelope.get("ok") is not True:
            print(json.dumps(envelope, ensure_ascii=False), file=sys.stderr)
            return 1
        data = envelope.get("data") or {}
        batch = data.get("messages")
        if not isinstance(batch, list):
            print("Unexpected response: data.messages is not an array", file=sys.stderr)
            return 1

        messages.extend(batch)
        page += 1
        print(f"Fetched page {page}: {len(batch)} messages; total {len(messages)}", file=sys.stderr)
        if data.get("has_more") is not True:
            break

        next_token = data.get("page_token")
        if not isinstance(next_token, str) or not next_token:
            print("Pagination says has_more=true but page_token is missing", file=sys.stderr)
            return 1
        if next_token == page_token or next_token in seen_tokens:
            print("Pagination token repeated; stopping to avoid an incomplete/infinite fetch", file=sys.stderr)
            return 1
        seen_tokens.add(next_token)
        page_token = next_token

    json.dump({"messages": messages}, sys.stdout, ensure_ascii=False)
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

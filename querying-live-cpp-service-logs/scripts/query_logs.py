#!/usr/bin/env python3
"""Bounded, read-only time-window query for one exact sync_log directory (JSON facts only)."""
# /// script
# requires-python = ">=3.12"
# ///
import argparse
from datetime import datetime
import fnmatch
import json
import os
from pathlib import Path
import re
import stat
import sys

TIME = re.compile(r"^(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2})(?:\.(\d{1,6}))?(?=[\x01\t ]|$)")
STT = re.compile(r"(?:^|[/\x01\x02\t :])([A-Za-z_][A-Za-z0-9_]*)@=([^/\x01\x02\t]*)")
KV = re.compile(r"(?:^|[\x01\x02\t ,;:])([A-Za-z_][A-Za-z0-9_]*)=([^\x01\x02\t ,;]+)")
NUMERIC = ("uid", "nl", "ltc", "mf", "lv", "bt", "rid", "giver_uid")


def timestamp(text):
    match = TIME.match(text)
    if not match:
        return None
    try:
        value = datetime.strptime(match[1], "%Y-%m-%d %H:%M:%S")
        return value.replace(microsecond=int((match[2] or "").ljust(6, "0")))
    except ValueError:
        return None


def window_time(text):
    value = timestamp(text)
    if value is None or not re.fullmatch(r"\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}(?:\.\d{1,6})?", text):
        raise ValueError("time must be a valid YYYY-MM-DD HH:MM:SS[.ffffff]")
    return value


def formatted(value):
    if value is None:
        return None
    fraction = "{:06d}".format(value.microsecond)
    return value.strftime("%Y-%m-%d %H:%M:%S.") + (fraction[:3] if value.microsecond % 1000 == 0 else fraction)


def stt_fields(body):
    # Exact field boundaries: uid can never be harvested from giver_uid or escaped nested STT.
    return dict(STT.findall(body))


def numeric_fields(fields, names=NUMERIC):
    return {key: fields[key] for key in names if re.fullmatch(r"\d{1,20}", fields.get(key, ""))}


def identifier(value):
    if not re.fullmatch(r"[A-Za-z0-9_.:-]{1,96}", value or ""):
        return None
    if re.fullmatch(r"[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+", value):
        return None  # JWT-shaped values must not become output facts, even under an ID key.
    return value


def parse_line(text, decode_nblist=False):
    header = re.split(r"[\x01\t]", text.rstrip("\r\n"), maxsplit=8)
    when = timestamp(text)
    if when is None or len(header) < 9 or not re.fullmatch(r"\d{1,20}", header[1]):
        return None
    fields = stt_fields(header[8])
    tags = KV.findall(header[7] + "\x02" + header[8])
    rids = {value for key, value in tags if key in ("rid", "room_id") and re.fullmatch(r"\d{1,20}", value)}
    rids.update(fields[key] for key in ("rid", "room_id") if re.fullmatch(r"\d{1,20}", fields.get(key, "")))
    sessions = {value for key, value in tags if key in ("session", "session_id", "sessionid") and identifier(value)}
    sessions.update(fields[key] for key in ("session", "session_id", "sessionid") if identifier(fields.get(key)))
    fact = {"time": formatted(when), "uid": header[1], "stt": numeric_fields(fields),
            "eci_present": any(key.lower() == "eci" for key in fields) or any(key.lower() == "eci" for key, _ in tags)}
    if header[2].lower() in ("flow", "error", "warn", "debug", "info", "stat", "network", "user", "trace", "fatal", "initing"):
        fact["level"] = header[2].lower()
    if re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{0,63}", header[4]):
        fact["process"] = header[4]
    source = re.match(r"^([A-Za-z0-9_-]{1,128}\.(?:cpp|cc|cxx|c|hpp|hh|hxx|h)) ([1-9][0-9]{0,8})(?: |$)", header[5])
    if source:
        fact["source"] = {"file": source[1], "line": int(source[2])}
    if len(header[6]) <= 128 and re.fullmatch(r"~?[A-Za-z_][A-Za-z0-9_]*(?:::~?[A-Za-z_][A-Za-z0-9_]*)*", header[6]):
        fact["function"] = header[6]
    numeric = dict(tags)
    numeric.update(fields)
    for key in ("error_code", "result", "gate_id"):
        if re.fullmatch(r"-?[0-9]{1,20}", numeric.get(key, "")):
            fact[key] = numeric[key]
    if "type" in fields and re.fullmatch(r"[a-z][a-z0-9_]{0,63}", fields["type"]):
        fact["type"] = fields["type"]
    if rids:
        fact["rid"] = sorted(rids)[0]
        fact["rids"] = sorted(rids)
    if sessions:
        fact["session"] = sorted(sessions)[0]
        fact["sessions"] = sorted(sessions)
    if decode_nblist and fields.get("type") == "memberinfores" and "nblist" in fields:
        # One STT layer, in this order: @AS must remain @S rather than becoming '/'.
        decoded = fields["nblist"].replace("@S", "/").replace("@A", "@")
        entries = [entry for entry in re.split(r"(?:^|(?<=/))\|/", decoded) if entry.strip("/")]
        fact["nblist"] = []
        for entry in entries[:20]:
            nested = stt_fields(entry)
            item = numeric_fields(nested, ("uid", "nl", "ltc", "mf"))
            item["eci_present"] = any(key.lower() == "eci" for key in nested)
            fact["nblist"].append(item)
        fact["nblist_count"] = len(entries)
        fact["nblist_truncated"] = len(entries) > 20
    return when, fact, rids, sessions


def file_bounds(stream):
    """First and last valid timestamps; malformed date-like text is never comparable."""
    stream.seek(0)
    first = None
    for raw in stream:
        first = timestamp(raw[:64].decode("utf-8", "replace"))
        if first is not None:
            break
    stream.seek(0, 2)
    size = stream.tell()
    offset, carry, last = size, b"", None
    while offset and last is None:
        length = min(8192, offset)
        offset -= length
        stream.seek(offset)
        chunk = stream.read(length) + carry
        lines = chunk.split(b"\n")
        carry = lines[0] if offset else b""
        for raw in reversed(lines[1:] if offset else lines):
            last = timestamp(raw[:64].decode("utf-8", "replace"))
            if last is not None:
                break
    return first, last, size


def seek_window(stream, start, size):
    """Seek a sorted timestamp-prefix log without bisecting on invalid dates.

    C++ sync logs are append-time ordered. Unknown probe lines fall back to the
    last proven lower bound, not an unsafe comparison against arbitrary text.
    """
    low, high = 0, size
    while high - low > 8192:
        middle = (low + high) // 2
        stream.seek(middle)
        stream.readline()  # discard the partial line
        position = stream.tell()
        raw = stream.readline()
        value = timestamp(raw[:64].decode("utf-8", "replace"))
        if value is None:
            break
        if value < start:
            low = stream.tell()
        else:
            high = middle
        if position >= size:
            break
    stream.seek(low)


def validate_query(start, end, uid, rid, session, limit, file_glob, contains=()):
    start, end = window_time(start), window_time(end)
    if start > end or not 1 <= limit <= 100:
        raise ValueError("invalid window or limit (1..100)")
    for value in (uid, rid):
        if value is not None and not re.fullmatch(r"\d{1,20}", value):
            raise ValueError("UID/RID must be exact decimal identifiers")
    if session is not None and identifier(session) is None:
        raise ValueError("session must be a bounded non-secret identifier")
    if not file_glob or "/" in file_glob or "\\" in file_glob or ".." in file_glob:
        raise ValueError("file-glob must match direct filenames only")
    if not isinstance(contains, (list, tuple)) or any(not isinstance(term, str) or not term for term in contains):
        raise ValueError("contains must be a list of nonempty literal substrings")
    return start, end


def query_logs(log_dir, start, end, uid=None, rid=None, session=None, decode_nblist=False, limit=20, file_glob="*.log", contains=()):
    start, end = validate_query(start, end, uid, rid, session, limit, file_glob, contains)
    root = Path(log_dir)
    result = {"status": "no_files", "requested_start": formatted(start), "requested_end": formatted(end),
              "files": [], "matched_count": 0, "facts": [], "facts_truncated": False,
                            "complete": True, "unparsed_count": 0,
              "assumption": "append-time-ordered logs; inclusive window"}
    if not root.is_dir():
        result["status"] = "missing_log_dir"
        return result
    # Discover actual filenames; never derive them from the process directory name or recurse.
    files = sorted(p for p in root.iterdir() if fnmatch.fnmatchcase(p.name, file_glob) and p.is_file() and not p.is_symlink())
    if len(files) > 256:
        raise ValueError("more than 256 files; narrow file-glob")
    window_lines, nonempty, valid_files = 0, False, False
    for path in files:
        with path.open("rb") as stream:
            if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
                continue
            first, last, size = file_bounds(stream)
            info = {"path": str(path), "size_bytes": size, "coverage_start": formatted(first), "coverage_end": formatted(last),
                    "window_start": None, "window_end": None, "matched_count": 0, "scanned_bytes": 0}
            result["files"].append(info)
            nonempty = nonempty or size > 0
            if first is None or last is None:
                info["status"] = "empty" if size == 0 else "invalid_timestamps"
                continue
            valid_files = True
            if last < start or first > end:
                info["status"] = "outside_window"
                continue
            info["status"] = "scanned"
            seek_window(stream, start, size)
            for raw in stream:
                info["scanned_bytes"] += len(raw)
                text = raw.decode("utf-8", "replace")
                when = timestamp(text)
                if when is None or when < start:
                    continue
                if when > end:
                    break
                window_lines += 1
                if info["window_start"] is None:
                    info["window_start"] = formatted(when)
                info["window_end"] = formatted(when)
                parsed = parse_line(text, decode_nblist)
                if parsed is None:
                    result["unparsed_count"] += 1
                    continue
                _, fact, rids, sessions = parsed
                if (uid is not None and fact["uid"] != uid or rid is not None and rid not in rids or
                        session is not None and session not in sessions):
                    continue
                if contains:
                    message = re.split(r"[\x01\t]", text, maxsplit=8)[8]
                    if not any(term in message for term in contains):
                        continue
                info["matched_count"] += 1
                result["matched_count"] += 1
                if len(result["facts"]) < limit:
                    fact["file"] = str(path)
                    result["facts"].append(fact)
    result["facts_truncated"] = result["matched_count"] > len(result["facts"])
    result["status"] = ("matched" if result["matched_count"] else "no_matches" if window_lines else
                        "no_window_data" if valid_files else "invalid_timestamps" if nonempty else
                        "empty_logs" if result["files"] else "no_files")
    if result["unparsed_count"]:
        result["status"] = "incomplete_parse"
        result["complete"] = False
    return result


def remote_source(arguments):
    return "import sys\nsys.argv = " + repr(["query_logs.py", "--local"] + arguments) + "\n" + Path(__file__).read_text(encoding="utf-8")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    location = parser.add_mutually_exclusive_group(required=True)
    location.add_argument("--target")
    location.add_argument("--local", action="store_true", help="query local fixtures without SSH")
    parser.add_argument("--log-dir", required=True)
    parser.add_argument("--start", required=True)
    parser.add_argument("--end", required=True)
    parser.add_argument("--uid")
    parser.add_argument("--rid")
    parser.add_argument("--session")
    parser.add_argument("--contains", action="append", default=[], help="literal case-sensitive message substring; repeat for OR (no filter by default)")
    parser.add_argument("--decode-nblist", action="store_true")
    parser.add_argument("--limit", type=int, default=20)
    parser.add_argument("--file-glob", default="*.log")
    parser.add_argument("--timeout", type=int, default=120)
    parser.add_argument("--evidence-file", type=Path, help="NEW mode-0600 local raw SSH evidence; may contain secrets")
    args = parser.parse_args(argv)
    if args.local:
        try:
            result = query_logs(args.log_dir, args.start, args.end, args.uid, args.rid, args.session,
                                args.decode_nblist, args.limit, args.file_glob, contains=args.contains)
        except (ValueError, OSError):
            print(json.dumps({"success": False, "error": "invalid_query_or_unreadable_logs", "outcome": "incomplete"}))
            return 2
        print(json.dumps(result, ensure_ascii=False))
        return 0
    import remote_cmd
    # Validate locally before any possible transport; do not access the remote path locally.
    result = None
    try:
        validate_query(args.start, args.end, args.uid, args.rid, args.session, args.limit, args.file_glob, args.contains)
        if args.timeout <= 0:
            raise ValueError("invalid timeout")
        arguments = ["--log-dir", args.log_dir, "--start", args.start, "--end", args.end,
                     "--limit", str(args.limit), "--file-glob", args.file_glob]
        for key in ("uid", "rid", "session"):
            if getattr(args, key) is not None:
                arguments.extend(["--" + key, getattr(args, key)])
        for term in args.contains:
            arguments.append("--contains=" + term)
        if args.decode_nblist:
            arguments.append("--decode-nblist")
        result = remote_cmd.execute(args.target, python_source=remote_source(arguments), timeout=args.timeout,
                                    max_chars=200000, evidence_file=args.evidence_file)
        if result["success"]:
            if result["data"]["truncated"]:
                raise ValueError("truncated query")
            payload = json.loads(result["data"]["stdout"])
            if not isinstance(payload, dict) or "status" not in payload:
                raise ValueError("incomplete query")
            print(json.dumps(payload, ensure_ascii=False))
            return 0
    except (ValueError, OSError):
        previous = result or {}
        result = remote_cmd.failure("incomplete_query" if previous else "invalid_query", "query",
                                    outcome="incomplete" if previous else "not_started",
                                    data=previous.get("data"), meta=previous.get("meta"))
    print(json.dumps(result, ensure_ascii=False))
    return 2


if __name__ == "__main__":
    sys.exit(main())

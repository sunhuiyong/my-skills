"""Offline regression tests: the SSH runner is always a mock or local subprocess."""
import contextlib
import importlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))
import remote_cmd as remote

LOCAL_RUN = subprocess.run


def local_ssh(argv, **kwargs):
    """Execute only the generated command locally, never the SSH CLI."""
    result = LOCAL_RUN(argv[7], shell=True, capture_output=True, text=True)
    doc = {"success": result.returncode == 0,
           "data": {"stdout": argv[7] + "\r\n" + result.stdout,
                    "exit_code": result.returncode, "stage": "command"},
           "error": None if result.returncode == 0 else {"code": "remote_exit_nonzero"},
           "meta": {"request_id": "offline-123"}}
    return subprocess.CompletedProcess(argv, result.returncode, json.dumps(doc), "")


def reply(doc):
    return subprocess.CompletedProcess([], 1, json.dumps(doc), "JWT_PRIVATE_STDERR")


class RemoteTests(unittest.TestCase):
    def test_main_preserves_command_exit_one(self):
        output = io.StringIO()
        with patch.object(sys, "argv", ["remote_cmd.py", "--target", "offline", "--cmd", "sh -c 'exit 1'"]), \
             patch.object(remote.subprocess, "run", side_effect=local_ssh), contextlib.redirect_stdout(output):
            code = remote.main()
        self.assertEqual(code, 1)
        doc = json.loads(output.getvalue())
        self.assertFalse(doc["success"])
        self.assertEqual(doc["data"]["exit_code"], 1)
        self.assertEqual(doc["data"]["outcome"], "failed")

    def test_local_roundtrip_quotes_control_chars_and_echo(self):
        source = "print('one\\x01two'); print(\"both ' and \\\" quotes\")"
        result = remote.execute("offline", python_source=source, runner=local_ssh)
        self.assertTrue(result["success"], result)
        self.assertEqual(result["data"]["stdout"], "one\x01two\nboth ' and \" quotes\n")
        cmd = remote.build_remote_command(cmd="printf hello", token="test-token")
        self.assertNotIn("\n", cmd)
        self.assertNotIn("@@", cmd)

    def test_cmd_success_body_compatible(self):
        result = remote.execute("offline", cmd="printf 'hello\\n'", runner=local_ssh)
        self.assertTrue(result["success"])
        self.assertEqual(result["data"]["stdout"], "hello\n")

    def test_failure_does_not_expose_command_body(self):
        result = remote.execute("offline", cmd="printf 'JWT_PRIVATE'; exit 1", runner=local_ssh)
        self.assertFalse(result["success"])
        self.assertEqual(result["data"]["exit_code"], 1)
        self.assertNotIn("JWT_PRIVATE", json.dumps(result))

    def test_auth_and_unknown_never_retry_and_keep_metadata(self):
        for error, stage, outcome in [("authentication_failed", "authentication", "not_started"),
                                      ("outcome_unknown", "command_wait", "unknown")]:
            doc = {"success": False, "data": {"stdout": "JWT_PRIVATE_TRANSCRIPT",
                   "stage": stage, "exit_code": 255, "outcome": outcome,
                   "request_id": "offline-data-id"},
                   "error": {"code": error, "message": "JWT_PRIVATE_MESSAGE", "outcome": outcome},
                   "meta": {"request_id": "offline-meta-id"}}
            with self.subTest(error=error), patch.object(remote.subprocess, "run", return_value=reply(doc)) as run:
                result = remote.execute("offline", cmd="true")
                self.assertEqual(run.call_count, 1)
                self.assertEqual(result["error"]["code"], error)
                self.assertFalse(result["error"]["retryable"])
                self.assertEqual(result["data"]["stage"], stage)
                self.assertEqual(result["data"]["exit_code"], 255)
                self.assertEqual(result["data"]["outcome"], outcome)
                self.assertEqual(result["data"]["request_id"], "offline-data-id")
                self.assertEqual(result["meta"]["request_id"], "offline-meta-id")
                self.assertNotIn("JWT_PRIVATE", json.dumps(result))

    def test_invalid_json_safe_and_private_evidence(self):
        with tempfile.TemporaryDirectory() as tmp:
            evidence = Path(tmp) / "evidence.json"
            runner = lambda *a, **k: subprocess.CompletedProcess([], 1, "JWT_PRIVATE", "ECI_PRIVATE")
            result = remote.execute("offline", cmd="true", runner=runner, evidence_file=evidence)
            self.assertFalse(result["success"])
            self.assertNotIn("PRIVATE", json.dumps(result))
            self.assertEqual(evidence.stat().st_mode & 0o777, 0o600)
            self.assertIn("JWT_PRIVATE", evidence.read_text())
            result = remote.execute("offline", cmd="true", runner=runner, evidence_file=evidence)
            self.assertEqual(result["error"]["code"], "evidence_exists")

    def test_frames_echo_missing_duplicate_corrupt(self):
        command = remote.build_remote_command(cmd="printf hello", token="test-token")
        output = subprocess.run(command, shell=True, capture_output=True, text=True, check=True).stdout
        decoded = remote.decode_frames(command + "\r\n" + output, "test-token")
        self.assertEqual(decoded["stdout"], "hello")
        lines = output.splitlines(keepends=True)
        for bad in [command, "@@BEG@@\nfake\n@@END@@\n", "".join(lines[:-1]),
                    output + lines[0], output.replace("hello", "bad") + lines[-1]]:
            with self.subTest(bad=bad[:60]), self.assertRaises(ValueError):
                remote.decode_frames(bad, "test-token")
        frame = lines[0].split(":")
        frame[-1] = "AAAA\n"
        with self.assertRaises(ValueError):
            remote.decode_frames(":".join(frame) + "".join(lines[1:]), "test-token")

    def test_marker_missing_is_incomplete_not_empty(self):
        runner = lambda *a, **k: reply({"success": True, "data": {"stdout": "echo @@BEG@@ JWT_PRIVATE"}})
        result = remote.execute("offline", cmd="true", runner=runner)
        self.assertFalse(result["success"])
        self.assertEqual(result["data"]["outcome"], "incomplete")
        self.assertNotIn("JWT_PRIVATE", json.dumps(result))

    def test_timeout_unknown_without_retry(self):
        with patch.object(remote.subprocess, "run", side_effect=subprocess.TimeoutExpired("secret", 1)) as run:
            result = remote.execute("offline", cmd="true")
        self.assertEqual(run.call_count, 1)
        self.assertEqual(result["data"]["outcome"], "unknown")


# Real flow header: time, actor/recipient UID, level, SID, process, source, function, tags, body.
def line(time="14:14:57.865", uid="21504", body="", tags="room_id=77618768\x02session_id=s-1", sep="\x01"):
    return sep.join(["2026-11-05 " + time, uid, "flow", "108001", "LoginServer1",
                     "update_open_noble_task.cpp 127 qw_deal_open_noble", "qw_deal_open_noble",
                     "message_id=m-1\x02" + tags, body]) + "\n"


def stt_escape(text):
    return text.replace("@", "@A").replace("/", "@S")


class QueryTests(unittest.TestCase):
    def setUp(self):
        self.query = importlib.import_module("query_logs")
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.file = self.root / "11-05DifferentActualName_flow.log"

    def scan(self, **kwargs):
        return self.query.query_logs(str(self.root), "2026-11-05 14:14:00", "2026-11-05 14:16:00", **kwargs)

    def test_control_fields_uid_rid_session_and_redaction(self):
        body = "save open noble history: type@=nob_buy_bc/bt@=1/uid@=21504/giver_uid@=0/lv@=8/rid@=77618768/mf@=1/nickname@=PRIVATE_NAME/eci@=PRIVATE_ECI/jwt@=PRIVATE_JWT/"
        self.file.write_text(line(body=body) + line(uid="77", body=body) +
                             line(uid="215040", body=body) + line(body=body, tags="room_id=9\x02session_id=s-2"))
        result = self.scan(uid="21504", rid="77618768", session="s-1")
        self.assertEqual(result["matched_count"], 1)
        fact = result["facts"][0]
        self.assertEqual(fact["uid"], "21504")
        self.assertEqual(fact["rid"], "77618768")
        self.assertEqual(fact["session"], "s-1")
        self.assertEqual(fact["stt"]["uid"], "21504")
        self.assertEqual(fact["stt"]["mf"], "1")
        self.assertTrue(fact["eci_present"])
        self.assertNotIn("PRIVATE", json.dumps(result))

    def test_uid_never_matches_giver_or_payload_recipient(self):
        self.file.write_text(line(uid="77", body="type@=x/giver_uid@=21504/uid@=21504/") +
                             line(uid="21504", body="type@=x/giver_uid@=21504/") +
                             line(uid="21504", body="type@=x/giver_uid@=0/", sep="\t"))
        result = self.scan(uid="21504")
        self.assertEqual(result["matched_count"], 2)
        self.assertNotIn("uid", result["facts"][0]["stt"])

    def test_nested_nblist_one_layer_and_no_sensitive_strings(self):
        entries = "uid@=21504/nl@=8/ltc@=9/mf@=1/nn@=PRIVATE_NAME/eci@=PRIVATE_ECI/|/uid@=22/nl@=2/ltc@=3/mf@=0/"
        body = "type@=memberinfores/nblist@=" + stt_escape(entries) + "/jwt@=PRIVATE_JWT/"
        self.file.write_text(line(body=body))
        result = self.scan(uid="21504", decode_nblist=True)
        items = result["facts"][0]["nblist"]
        self.assertEqual(len(items), 2)
        self.assertEqual(items[0], {"uid": "21504", "nl": "8", "ltc": "9", "mf": "1", "eci_present": True})
        self.assertEqual(items[1]["uid"], "22")
        self.assertNotIn("PRIVATE", json.dumps(result))

    def test_time_coverage_limit_and_invalid_dates_not_stop(self):
        self.file.write_text(line(time="13:00:00.000") + "9999-99-99 99:99:99\x01invalid\n" +
                             "2030-01-01 14:14:bad\x01invalid\n" +
                             line(time="14:14:00.000") + line(time="14:15:00.000") + line(time="14:16:00.000") +
                             line(time="15:00:00.000"))
        result = self.scan(limit=2)
        self.assertEqual(result["matched_count"], 3)
        self.assertEqual(len(result["facts"]), 2)
        self.assertTrue(result["facts_truncated"])
        info = result["files"][0]
        self.assertEqual(info["path"], str(self.file))
        self.assertEqual(info["coverage_start"], "2026-11-05 13:00:00.000")
        self.assertEqual(info["coverage_end"], "2026-11-05 15:00:00.000")
        self.assertEqual(info["window_start"], "2026-11-05 14:14:00.000")
        self.assertEqual(info["window_end"], "2026-11-05 14:16:00.000")

    def test_missing_empty_invalid_outside_and_no_match_distinct(self):
        self.assertEqual(self.scan()["status"], "no_files")
        self.file.touch()
        self.assertEqual(self.scan()["status"], "empty_logs")
        self.file.write_text("PRIVATE no valid timestamps\n")
        self.assertEqual(self.scan()["status"], "invalid_timestamps")
        self.file.write_text(line(time="12:00:00.000"))
        self.assertEqual(self.scan()["status"], "no_window_data")
        self.file.write_text(line(uid="77"))
        self.assertEqual(self.scan(uid="21504")["status"], "no_matches")
        self.assertEqual(self.query.query_logs(str(self.root / "absent"), "2026-11-05 14:14:00", "2026-11-05 14:16:00")["status"], "missing_log_dir")

    def test_date_validation_and_no_recursive_discovery(self):
        with self.assertRaises(ValueError):
            self.query.query_logs(str(self.root), "2026-99-05 14:14:00", "2026-11-05 14:16:00")
        with self.assertRaises(ValueError):
            self.scan(file_glob="../*.log")
        sub = self.root / "unrelated"
        sub.mkdir()
        (sub / "11-05nested.log").write_text(line())
        self.assertEqual(self.scan()["status"], "no_files")

    def test_seek_reads_requested_window_without_full_scan(self):
        self.file.write_text("".join(line(time="10:00:00.000") for _ in range(20000)) +
                             line(time="14:15:00.000") + line(time="16:00:00.000"))
        result = self.scan()
        self.assertEqual(result["matched_count"], 1)
        self.assertLess(result["files"][0]["scanned_bytes"], self.file.stat().st_size // 10)

    def test_query_source_runs_through_mock_transport(self):
        self.file.write_text(line())
        source = self.query.remote_source(["--log-dir", str(self.root), "--start", "2026-11-05 14:14:00", "--end", "2026-11-05 14:16:00"])
        result = remote.execute("offline", python_source=source, runner=local_ssh, max_chars=10000)
        self.assertTrue(result["success"], result)
        self.assertEqual(json.loads(result["data"]["stdout"])["matched_count"], 1)


class BoundaryTests(unittest.TestCase):
    def test_python_file_cli_success_body(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "local.py"
            source.write_text("print('file result')\n")
            output = io.StringIO()
            with patch.object(sys, "argv", ["remote_cmd.py", "--target", "offline", "--python-file", str(source)]), \
                 patch.object(remote.subprocess, "run", side_effect=local_ssh) as run, contextlib.redirect_stdout(output):
                rc = remote.main()
            self.assertEqual(rc, 0)
            self.assertEqual(run.call_count, 1)
            self.assertEqual(output.getvalue(), "file result\n")

    def test_existing_evidence_stops_before_transport(self):
        with tempfile.TemporaryDirectory() as tmp:
            evidence = Path(tmp) / "existing"
            evidence.write_text("keep user work")
            with patch.object(remote.subprocess, "run") as run:
                result = remote.execute("offline", cmd="true", evidence_file=evidence)
            run.assert_not_called()
            self.assertEqual(result["error"]["code"], "evidence_exists")
            self.assertEqual(evidence.read_text(), "keep user work")

    def test_transport_truncated_frames_are_not_success(self):
        def truncated(argv, **kwargs):
            doc = json.loads(local_ssh(argv, **kwargs).stdout)
            doc["data"]["stdout"] = "\n".join(doc["data"]["stdout"].splitlines()[:-1])
            return reply(doc)
        result = remote.execute("offline", cmd="printf hello", runner=truncated)
        self.assertFalse(result["success"])
        self.assertEqual(result["error"]["code"], "incomplete_result")
        self.assertEqual(result["data"]["outcome"], "incomplete")

    def test_query_truncation_is_not_empty_success(self):
        query = importlib.import_module("query_logs")
        output = io.StringIO()
        with patch.object(remote, "execute", return_value={"success": True, "data": {"truncated": True, "stdout": "{}"}, "meta": {"request_id": "offline-query-id"}}) as run, \
             contextlib.redirect_stdout(output):
            rc = query.main(["--target", "offline", "--log-dir", "/never/read", "--start", "2026-11-05 00:00:00", "--end", "2026-11-05 01:00:00"])
        self.assertEqual(rc, 2)
        self.assertEqual(run.call_count, 1)
        self.assertFalse(json.loads(output.getvalue())["success"])
        self.assertEqual(json.loads(output.getvalue())["meta"]["request_id"], "offline-query-id")

    def test_multiframe_roundtrip_and_reordering_rejected(self):
        body = os.urandom(8000).hex()
        command = remote.build_remote_command(python_source="print(" + repr(body) + ")", token="offline")
        output = LOCAL_RUN(command, shell=True, capture_output=True, text=True, check=True).stdout
        lines = output.splitlines(keepends=True)
        self.assertGreater(len(lines), 3)
        self.assertEqual(remote.decode_frames(output, "offline")["stdout"], body + "\n")
        with self.assertRaises(ValueError):
            remote.decode_frames(lines[1] + lines[0] + "".join(lines[2:]), "offline")

    def test_output_is_drained_but_retained_output_bounded(self):
        result = remote.execute("offline", python_source="print('x'*100000)", max_chars=30, runner=local_ssh)
        self.assertTrue(result["success"])
        self.assertTrue(result["data"]["truncated"])
        self.assertEqual(result["data"]["stdout"], "x" * 30)
        self.assertEqual(result["data"]["output_bytes"], 100001)

    def test_invalid_query_never_invokes_transport(self):
        query = importlib.import_module("query_logs")
        with patch.object(remote, "execute") as execute, contextlib.redirect_stdout(io.StringIO()):
            rc = query.main(["--target", "offline", "--log-dir", "/never/read", "--start", "2026-99-99 00:00:00", "--end", "2026-11-05 00:00:00"])
        self.assertEqual(rc, 2)
        execute.assert_not_called()

    def test_window_with_bad_headers_reports_incomplete(self):
        query = importlib.import_module("query_logs")
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "actual.log").write_text("2026-11-05 14:15:00.000\x01unsupported header\n")
            result = query.query_logs(tmp, "2026-11-05 14:14:00", "2026-11-05 14:16:00", uid="21504")
        self.assertEqual(result["status"], "incomplete_parse")
        self.assertFalse(result["complete"])
        self.assertEqual(result["unparsed_count"], 1)

    def test_uid_rid_session_are_not_interchangeable(self):
        query = importlib.import_module("query_logs")
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "actual.log").write_text(line(uid="21504", tags="room_id=9\x02session_id=77618768", body="type@=x/giver_uid@=77618768/"))
            result = query.query_logs(tmp, "2026-11-05 14:14:00", "2026-11-05 14:16:00", uid="21504", rid="77618768")
        self.assertEqual(result["matched_count"], 0)

    def test_empty_and_uppercase_eci_nblist(self):
        query = importlib.import_module("query_logs")
        text = line(body="type@=memberinfores/nblist@=" + stt_escape("uid@=1/nl@=2/ECI@=PRIVATE/|/") + "/")
        fact = query.parse_line(text, True)[1]
        self.assertEqual(len(fact["nblist"]), 1)
        self.assertTrue(fact["nblist"][0]["eci_present"])
        self.assertNotIn("PRIVATE", json.dumps(fact))

    def test_query_main_remote_with_mock_only(self):
        query = importlib.import_module("query_logs")
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "actual.log").write_text(line())
            output = io.StringIO()
            with patch.object(remote.subprocess, "run", side_effect=local_ssh) as run, contextlib.redirect_stdout(output):
                rc = query.main(["--target", "offline", "--log-dir", tmp, "--start", "2026-11-05 14:14:00", "--end", "2026-11-05 14:16:00"])
            self.assertEqual(rc, 0)
            self.assertEqual(run.call_count, 1)
            self.assertEqual(json.loads(output.getvalue())["matched_count"], 1)


class ReviewFixTests(unittest.TestCase):
    def test_final_ssh_nonzero_envelope_complete_and_incomplete_frames(self):
        for incomplete in (False, True):
            def ssh_result(argv, **kwargs):
                doc = json.loads(local_ssh(argv, **kwargs).stdout)
                doc["error"] = {"code": "remote_exit_nonzero", "outcome": "failed"}
                doc["meta"]["request_id"] = "final-ssh-request"
                if incomplete:
                    doc["data"]["stdout"] = "\n".join(doc["data"]["stdout"].splitlines()[:-1])
                return reply(doc)
            output = io.StringIO()
            with self.subTest(incomplete=incomplete), \
                 patch.object(sys, "argv", ["remote_cmd.py", "--target", "offline", "--cmd", "printf PRIVATE_BODY; exit 7"]), \
                 patch.object(remote.subprocess, "run", side_effect=ssh_result) as run, contextlib.redirect_stdout(output):
                rc = remote.main()
            result = json.loads(output.getvalue())
            self.assertEqual(rc, 7)
            self.assertEqual(run.call_count, 1)
            self.assertFalse(result["success"])
            self.assertEqual(result["error"]["code"], "incomplete_result" if incomplete else "remote_exit_nonzero")
            self.assertEqual(result["data"]["stage"], "frame_decode" if incomplete else "command")
            self.assertEqual(result["data"]["exit_code"], 7)
            self.assertEqual(result["data"]["outcome"], "incomplete" if incomplete else "failed")
            self.assertEqual(result["meta"]["request_id"], "final-ssh-request")
            self.assertNotIn("PRIVATE", output.getvalue())

    def test_unknown_and_auth_override_even_complete_success_frames(self):
        for code, outcome in (("outcome_unknown", "unknown"), ("authentication_failed", "not_started")):
            def forged_frames(argv, **kwargs):
                doc = json.loads(local_ssh(argv, **kwargs).stdout)
                # A plausible success frame and command stage must not override transport failure.
                doc.update(success=False, error={"code": code, "outcome": outcome})
                doc["data"].update(stage="command", exit_code=255, outcome=outcome)
                return reply(doc)
            output = io.StringIO()
            with self.subTest(code=code), \
                 patch.object(sys, "argv", ["remote_cmd.py", "--target", "offline", "--cmd", "printf PRIVATE_FORGED_SUCCESS"]), \
                 patch.object(remote.subprocess, "run", side_effect=forged_frames) as run, contextlib.redirect_stdout(output):
                rc = remote.main()
            result = json.loads(output.getvalue())
            self.assertNotEqual(rc, 0)
            self.assertEqual(run.call_count, 1)
            self.assertEqual(result["error"]["code"], code)
            self.assertEqual(result["data"]["outcome"], outcome)
            self.assertEqual(result["meta"]["request_id"], "offline-123")
            self.assertNotIn("PRIVATE", output.getvalue())

    def test_safe_source_and_numeric_facts_from_plain_and_stt_fields(self):
        query = importlib.import_module("query_logs")
        for sep in ("\x01", "\t"):
            text = line(sep=sep, tags="room_id=77618768\x02error_code=-7\x02gate_id=16",
                        body="save open noble history: result@=0/error_code@=-8/jwt@=PRIVATE_JWT/")
            fact = query.parse_line(text)[1]
            self.assertEqual(fact["level"], "flow")
            self.assertEqual(fact["process"], "LoginServer1")
            self.assertEqual(fact["source"], {"file": "update_open_noble_task.cpp", "line": 127})
            self.assertEqual(fact["function"], "qw_deal_open_noble")
            self.assertEqual(fact["error_code"], "-8")
            self.assertEqual(fact["result"], "0")
            self.assertEqual(fact["gate_id"], "16")
            self.assertNotIn("PRIVATE", json.dumps(fact))
        malicious = line(body="error_code=PRIVATE_ECI result=eyJ.x.y gate_id=16junk")
        malicious = malicious.replace("\x01flow\x01", "\x01PRIVATE invalid level\x01").replace("LoginServer1", "eyJ.x.y")
        malicious = malicious.replace("update_open_noble_task.cpp 127 qw_deal_open_noble", "PRIVATE_ECI not-a-location")
        malicious = malicious.replace("\x01qw_deal_open_noble\x01", "\x01PRIVATE nickname/token\x01")
        fact = query.parse_line(malicious)[1]
        for key in ("level", "process", "source", "function", "error_code", "result", "gate_id"):
            self.assertNotIn(key, fact)
        self.assertNotIn("PRIVATE", json.dumps(fact))

    def test_nblist_only_independent_pipe_field_is_a_record_boundary(self):
        query = importlib.import_module("query_logs")
        entries = "|/uid@=1/nl@=8/nn@=PRIVATE_NICK|/ltc@=9/mf@=1/eci@=PRIVATE_ECI/|/uid@=2/nl@=3/ltc@=4/mf@=0/|/"
        fact = query.parse_line(line(body="type@=memberinfores/nblist@=" + stt_escape(entries) + "/"), True)[1]
        self.assertEqual(fact["nblist_count"], 2)
        self.assertEqual(fact["nblist"], [
            {"uid": "1", "nl": "8", "ltc": "9", "mf": "1", "eci_present": True},
            {"uid": "2", "nl": "3", "ltc": "4", "mf": "0", "eci_present": False}])
        self.assertNotIn("PRIVATE", json.dumps(fact))

    def test_contains_or_counts_all_matches_before_fact_limit(self):
        query = importlib.import_module("query_logs")
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "actual.log"
            path.write_text(line(body="irrelevant debug") * 25 +
                            line(body="save open noble history: type@=nob_buy_bc/") * 12 +
                            line(body="build memberinfores: type@=memberinfores/") * 11 +
                            line(uid="77", body="save open noble history: wrong actor"))
            args = (tmp, "2026-11-05 14:14:00", "2026-11-05 14:16:00")
            result = query.query_logs(*args, uid="21504", contains=["save open noble history", "build memberinfores"], limit=20)
            self.assertEqual(result["matched_count"], 23)
            self.assertEqual(result["files"][0]["matched_count"], 23)
            self.assertEqual(len(result["facts"]), 20)
            self.assertEqual(result["facts"][-1]["type"], "memberinfores")
            self.assertTrue(result["facts_truncated"])
            self.assertEqual(query.query_logs(*args, uid="21504")["matched_count"], 48)
            self.assertEqual(query.query_logs(*args, contains=["qw_deal_open_noble"])["matched_count"], 0)

    def test_contains_cli_local_and_mock_transport(self):
        query = importlib.import_module("query_logs")
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "actual.log").write_text(line(body="debug") * 25 + line(body="save noble") + line(body="build packet"))
            args = ["--log-dir", tmp, "--start", "2026-11-05 14:14:00", "--end", "2026-11-05 14:16:00",
                    "--contains", "save noble", "--contains", "build packet"]
            for location in (["--local"], ["--target", "offline"]):
                output = io.StringIO()
                with self.subTest(location=location), patch.object(remote.subprocess, "run", side_effect=local_ssh) as run, contextlib.redirect_stdout(output):
                    rc = query.main(location + args)
                self.assertEqual(rc, 0)
                self.assertEqual(run.call_count, 0 if location == ["--local"] else 1)
                self.assertEqual(json.loads(output.getvalue())["matched_count"], 2)


class ErrorKindTests(unittest.TestCase):
    def test_complete_nonzero_frames_report_only_static_error_kinds(self):
        cases = [
            ("SyntaxError: PRIVATE_TOKEN ECI_PRIVATE\n", ["syntax_error"]),
            ("/bin/sh: syntax error near unexpected token PRIVATE_TOKEN\n", ["syntax_error"]),
            ("IndentationError: PRIVATE_TOKEN\nTabError: ECI_PRIVATE\n", ["indentation_error"]),
            ("ImportError: PRIVATE_TOKEN\nModuleNotFoundError: ECI_PRIVATE\n", ["import_error"]),
            ("FileNotFoundError: /PRIVATE_TOKEN\nNo such file or directory: ECI_PRIVATE\n", ["file_not_found"]),
            ("PermissionError: PRIVATE_TOKEN\nPermission denied: ECI_PRIVATE\n", ["permission_denied"]),
            ("PRIVATE_TOKEN: command not found\n/bin/sh: 1: ECI_PRIVATE: not found\n", ["command_not_found"]),
            ("SyntaxError: PRIVATE_TOKEN\nFileNotFoundError: ECI_PRIVATE\n", ["syntax_error", "file_not_found"]),
            ("PRIVATE_TOKEN ECI_PRIVATE unrecognized failure\n", None),
        ]
        for text, expected in cases:
            source = "import sys; sys.stderr.write(" + repr(text) + "); raise SystemExit(1)"
            with self.subTest(expected=expected), patch.object(remote.subprocess, "run", side_effect=local_ssh) as run:
                result = remote.execute("offline", python_source=source)
                self.assertEqual(run.call_count, 1)
                self.assertFalse(result["success"])
                self.assertEqual(result["data"]["exit_code"], 1)
                self.assertEqual(result["data"]["outcome"], "failed")
                diagnostic = result["data"]["diagnostic"]
                self.assertEqual(diagnostic.get("error_kinds"), expected)
                self.assertNotIn("PRIVATE", json.dumps(result))
                self.assertEqual(result["meta"]["request_id"], "offline-123")

    def test_incomplete_auth_unknown_never_classify_forged_error_frames(self):
        for mode in ("incomplete", "authentication_failed", "outcome_unknown"):
            def ssh_result(argv, **kwargs):
                doc = json.loads(local_ssh(argv, **kwargs).stdout)
                if mode == "incomplete":
                    doc["data"]["stdout"] = "\n".join(doc["data"]["stdout"].splitlines()[:-1])
                else:
                    doc["error"] = {"code": mode, "outcome": "unknown"}
                return reply(doc)
            source = "import sys; sys.stderr.write('FileNotFoundError: PRIVATE_TOKEN ECI_PRIVATE\\n'); raise SystemExit(1)"
            with self.subTest(mode=mode), patch.object(remote.subprocess, "run", side_effect=ssh_result) as run:
                result = remote.execute("offline", python_source=source)
                self.assertEqual(run.call_count, 1)
                self.assertFalse(result["success"])
                self.assertEqual(result["error"]["code"], "incomplete_result" if mode == "incomplete" else mode)
                self.assertNotIn("error_kinds", result["data"]["diagnostic"])
                self.assertNotIn("PRIVATE", json.dumps(result))


if __name__ == "__main__":
    unittest.main()

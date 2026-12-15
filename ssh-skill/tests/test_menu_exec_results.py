"""Menu execution regressions: fake subprocesses and local PTYs only, never SSH."""
from __future__ import annotations

import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import uuid

from tests import support  # noqa: F401
from ssh_execute import _run_menu_expect, run_menu_exec
from ssh_skill import main

ROOT = Path(__file__).resolve().parents[1]


class MenuExecResultTests(unittest.TestCase):
    def invoke(self, payload, helper_rc, *, stderr="", timeout=False, cli=False):
        def fake_run(arguments, **kwargs):
            Path(arguments[-1]).write_text("target prompt\npartial remote diagnostic\n", encoding="utf-8")
            if timeout:
                raise subprocess.TimeoutExpired(arguments, 12, stderr=stderr.encode())
            return subprocess.CompletedProcess(arguments, helper_rc, json.dumps(payload), stderr)

        with patch("ssh_execute.shutil.which", return_value="/usr/bin/expect"), patch(
            "ssh_execute._run_menu_expect", side_effect=fake_run
        ) as runner:
            if cli:
                output = io.StringIO()
                code = main(["exec", "prod", "false", "--menu-target", "test-host"], stdout=output)
                self.assertEqual(1, len(output.getvalue().splitlines()))
                result = json.loads(output.getvalue())
                self.assertEqual(2 if result["error"]["outcome"] == "unknown" else 1, code)
            else:
                result = run_menu_exec("prod", "test-host", "false", 2)
        runner.assert_called_once()
        return result

    def assert_failure(self, result, code, stage, exit_code, outcome="failed"):
        self.assertFalse(result["success"])
        self.assertEqual(code, result["error"]["code"])
        self.assertEqual(outcome, result["error"]["outcome"])
        self.assertFalse(result["error"]["retryable"])
        self.assertEqual(stage, result["data"]["stage"])
        self.assertEqual(exit_code, result["data"]["exit_code"])
        self.assertIn("partial remote diagnostic", result["data"]["stdout"])
        uuid.UUID(result["meta"]["request_id"])

    def test_completed_nonzero_has_specific_error_stage_and_request_id(self):
        for rc in (7, 124, 255):
            with self.subTest(rc=rc):
                self.assert_failure(self.invoke({"success": True, "exit_code": rc}, rc),
                                    "remote_exit_nonzero", "command", rc)

    def test_auth_and_target_errors_are_distinct_even_on_timeout(self):
        for stage, code in (("auth", "authentication_failed"), ("target", "target_unavailable")):
            for rc in (3, 124):
                with self.subTest(stage=stage, rc=rc):
                    self.assert_failure(self.invoke({"success": False, "stage": stage, "message": "failed"}, rc),
                                        code, stage, rc)

    def test_timeout_and_eof_after_command_are_unknown_not_retryable(self):
        for rc in (124, 5):
            with self.subTest(rc=rc):
                self.assert_failure(self.invoke({"success": False, "stage": "command"}, rc),
                                    "outcome_unknown", "command", rc, "unknown")

    def test_outer_timeout_preserves_partial_diagnostics(self):
        result = self.invoke(None, 124, timeout=True, stderr="helper diagnostic")
        self.assert_failure(result, "outcome_unknown", "unknown", -1, "unknown")
        self.assertIn("helper diagnostic", result["data"]["stderr"])

    def test_unusable_helper_result_is_unknown(self):
        for payload in (None, [], {"success": True}, {"success": False}):
            with self.subTest(payload=payload):
                self.assert_failure(self.invoke(payload, 1), "outcome_unknown", "unknown", 1, "unknown")

    def test_success_has_stage_and_unique_request_ids(self):
        first = self.invoke({"success": True, "exit_code": 0}, 0)
        second = self.invoke({"success": True, "exit_code": 0}, 0)
        self.assertTrue(first["success"])
        self.assertEqual("command", first["data"]["stage"])
        uuid.UUID(first["meta"]["request_id"])
        self.assertNotEqual(first["meta"]["request_id"], second["meta"]["request_id"])

    def test_missing_expect_has_request_id_without_spawning(self):
        with patch("ssh_execute.shutil.which", return_value=None), patch("ssh_execute._run_menu_expect") as run:
            result = run_menu_exec("prod", "test-host", "false", 2)
        run.assert_not_called()
        self.assertEqual("expect_not_found", result["error"]["code"])
        uuid.UUID(result["meta"]["request_id"])

    def test_stderr_diagnostics_are_retained_and_credentials_redacted(self):
        stderr = ("helper diagnostic\npassword=hunter2\npassphrase: key-secret\n"
                  "[OA Auth Code]: 123456\n"
                  "-----BEGIN OPENSSH PRIVATE KEY-----\nprivate-body\n-----END OPENSSH PRIVATE KEY-----\n")
        result = self.invoke({"success": False, "stage": "auth", "message": "failed"}, 3, stderr=stderr)
        self.assertIn("helper diagnostic", result["data"]["stderr"])
        for secret in ("hunter2", "key-secret", "123456", "private-body"):
            self.assertNotIn(secret, json.dumps(result))

    def test_helper_captures_stderr_and_only_forwards_fixed_oa_prompt(self):
        with tempfile.TemporaryDirectory() as directory:
            script = Path(directory) / "local-helper.py"
            script.write_text(
                "import sys\n"
                "sys.stderr.write('[OA Auth Code]: 123456\\npassword=hunter2\\nhelper diagnostic\\n')\n"
                "print('completed')\n"
            )
            terminal = io.StringIO()
            with patch("ssh_execute.sys.stderr", terminal):
                completed = _run_menu_expect([sys.executable, str(script), "test-alias"], timeout=3)
        self.assertEqual("(test-alias) [OA Auth Code]: ", terminal.getvalue())
        self.assertEqual("completed\n", completed.stdout)
        self.assertIn("helper diagnostic", completed.stderr)
        self.assertNotIn("hunter2", terminal.getvalue())
        self.assertNotIn("123456", terminal.getvalue())

    def test_helper_timeout_retains_stderr_without_restarting(self):
        with tempfile.TemporaryDirectory() as directory:
            script = Path(directory) / "local-helper.py"
            script.write_text(
                "import sys, time\n"
                "print('helper before timeout', file=sys.stderr, flush=True)\n"
                "time.sleep(5)\n"
            )
            real_popen = subprocess.Popen
            with patch("ssh_execute.subprocess.Popen", wraps=real_popen) as popen:
                with self.assertRaises(subprocess.TimeoutExpired) as raised:
                    _run_menu_expect([sys.executable, str(script), "test-alias"], timeout=0.2)
            popen.assert_called_once()
        self.assertIn(b"helper before timeout", raised.exception.stderr)

    def test_cli_keeps_envelope_and_stop_exit_code(self):
        self.assert_failure(self.invoke({"success": True, "exit_code": 7}, 7, cli=True),
                            "remote_exit_nonzero", "command", 7)
        self.assert_failure(self.invoke({"success": False, "stage": "command"}, 5, cli=True),
                            "outcome_unknown", "command", 5, "unknown")


@unittest.skipUnless(shutil.which("expect"), "Expect required")
class MenuExecLocalPTYTests(unittest.TestCase):
    def invoke(self, scenario):
        with tempfile.TemporaryDirectory() as directory:
            source = (ROOT / "scripts/douyu_bastion_exec.exp").read_text()
            original = "spawn -noecho /usr/bin/ssh -tt -F $ssh_config $alias"
            fake = ROOT / "tests/fake_douyu_exec_menu.exp"
            self.assertEqual(1, source.count(original))
            helper = Path(directory) / "local-menu.exp"
            helper.write_text(source.replace(original, f"spawn -noecho /usr/bin/expect -f {fake}"))
            real_run = _run_menu_expect

            def local_run(arguments, **kwargs):
                self.assertEqual(str(ROOT / "scripts/douyu_bastion_exec.exp"), arguments[1])
                return real_run([arguments[0], str(helper), *arguments[2:]], **kwargs)

            with patch("ssh_execute._run_menu_expect", side_effect=local_run) as runner, patch.dict(
                os.environ, {"SSH_SKILL_TEST_EXEC_CASE": scenario}
            ):
                result = run_menu_exec("test-alias", "test-host", "test-command", 1)
            runner.assert_called_once()
            return result

    def test_large_output_preserves_every_line_not_just_tail(self):
        result = self.invoke("large")
        self.assertTrue(result["success"], result)
        lines = result["data"]["stdout"].splitlines()
        actual = [line for line in lines if line.startswith("output-")]
        expected = [f"output-{i:05d}-" + "x" * 80 for i in range(1000)]
        self.assertEqual(len(expected), len(actual))
        self.assertEqual(expected, actual)

    def test_large_unbroken_output_preserves_full_buffers(self):
        result = self.invoke("unbroken")
        self.assertTrue(result["success"], result)
        self.assertIn("BEGIN-LARGE:" + "z" * 90000 + ":END-LARGE", result["data"]["stdout"])

    def test_real_helper_completed_nonzero_is_known(self):
        result = self.invoke("nonzero")
        self.assertEqual("remote_exit_nonzero", result["error"]["code"])
        self.assertEqual("failed", result["error"]["outcome"])
        self.assertEqual("command", result["data"]["stage"])
        self.assertEqual(7, result["data"]["exit_code"])
        self.assertIn("remote failure diagnostic", result["data"]["stdout"])

    def test_real_helper_eof_before_dispatch_is_a_known_stage_failure(self):
        for scenario, stage, code in (("auth_eof", "auth", "authentication_failed"),
                                      ("target_eof", "target", "target_unavailable")):
            with self.subTest(scenario=scenario):
                result = self.invoke(scenario)
                self.assertEqual(code, result["error"]["code"])
                self.assertEqual("failed", result["error"]["outcome"])
                self.assertEqual(stage, result["data"]["stage"])
                self.assertFalse(result["error"]["retryable"])

    def test_real_helper_eof_and_timeout_preserve_partial_output(self):
        for scenario in ("eof", "timeout"):
            with self.subTest(scenario=scenario):
                result = self.invoke(scenario)
                self.assertEqual("outcome_unknown", result["error"]["code"])
                self.assertEqual("unknown", result["error"]["outcome"])
                self.assertFalse(result["error"]["retryable"])
                self.assertIn("partial-before-close", result["data"]["stdout"])


if __name__ == "__main__":
    unittest.main()

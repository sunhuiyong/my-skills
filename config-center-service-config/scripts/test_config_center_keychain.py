#!/usr/bin/env python3
"""macOS Keychain adapter behavior without touching real credentials."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import config_center_keychain


class KeychainAdapterTest(unittest.TestCase):
    def test_password_prompt_uses_terminal_without_secret_in_argv(self):
        fake_security = (
            "import sys; "
            "terminal = sys.stdin.isatty() and sys.stdout.isatty(); "
            "sys.stdout.write('password data for new item: '); sys.stdout.flush(); "
            "first = sys.stdin.readline().strip(); "
            "sys.stdout.write('retype password for new item: '); sys.stdout.flush(); "
            "second = sys.stdin.readline().strip(); "
            "hidden = bool(first) and all(first not in argument for argument in sys.argv); "
            "raise SystemExit(0 if terminal and hidden and first == second else 7)"
        )

        with patch("config_center_keychain.WRITE_TIMEOUT_SECONDS", 0.2):
            result = config_center_keychain._run_password_prompt(
                (sys.executable, "-c", fake_security),
                "private-cookie",
            )

        self.assertEqual(result, 0)

    def test_unlock_prompt_is_classified_without_receiving_cookie(self):
        fake_security = (
            "import signal, sys; "
            "sys.stdout.write('password to unlock login.keychain-db: '); sys.stdout.flush(); "
            "signal.pause()"
        )

        with patch("config_center_keychain.WRITE_TIMEOUT_SECONDS", 0.2):
            with self.assertRaises(config_center_keychain.KeychainUnlockRequired):
                config_center_keychain._run_password_prompt(
                    (sys.executable, "-c", fake_security),
                    "private-cookie",
                )

    def test_timeout_cleanup_kills_child_that_ignores_sigterm(self):
        probe = """
import signal
import sys

sys.path.insert(0, '/Users/sunhuiyong/.agents/skills/config-center-service-config/scripts')
import config_center_keychain

config_center_keychain.WRITE_TIMEOUT_SECONDS = 0.05
config_center_keychain.TERMINATE_GRACE_SECONDS = 0.05
child = (
    sys.executable,
    '-c',
    "import signal, sys; signal.signal(signal.SIGHUP, signal.SIG_IGN); "
    "signal.signal(signal.SIGTERM, signal.SIG_IGN); "
    "sys.stdout.write('ready'); sys.stdout.flush(); signal.pause()",
)
try:
    config_center_keychain._run_password_prompt(child, 'private-cookie')
except config_center_keychain.KeychainError:
    raise SystemExit(0)
raise SystemExit(3)
"""

        result = subprocess.run(
            [sys.executable, "-c", probe],
            capture_output=True,
            check=False,
            timeout=1.0,
        )

        self.assertEqual(result.returncode, 0)

    def test_interactive_unlock_delegates_password_entry_to_security(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            fake_security = Path(temporary_directory) / "security"
            invocation_log = Path(temporary_directory) / "invocation.json"
            fake_security.write_text(
                "#!/usr/bin/env python3\n"
                "import json, os, sys\n"
                "from pathlib import Path\n"
                "if sys.argv[1:] == ['default-keychain', '-d', 'user']:\n"
                "    print('\\\"/tmp/login.keychain-db\\\"')\n"
                "elif sys.argv[1:] == ['unlock-keychain', '/tmp/login.keychain-db']:\n"
                "    Path(os.environ['KEYCHAIN_TEST_LOG']).write_text(json.dumps(sys.argv[1:]))\n"
                "else:\n"
                "    raise SystemExit(9)\n",
                encoding="utf-8",
            )
            fake_security.chmod(0o700)
            with (
                patch("config_center_keychain.SECURITY_PATH", str(fake_security)),
                patch.dict(os.environ, {"KEYCHAIN_TEST_LOG": str(invocation_log)}),
                patch("config_center_keychain.sys.stdin.isatty", return_value=True),
                patch("config_center_keychain.sys.stderr.isatty", return_value=True),
            ):
                config_center_keychain._unlock_default_keychain()

            self.assertEqual(
                json.loads(invocation_log.read_text(encoding="utf-8")),
                ["unlock-keychain", "/tmp/login.keychain-db"],
            )


if __name__ == "__main__":
    unittest.main()

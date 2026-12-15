from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]


class MenuWithoutParamikoTests(unittest.TestCase):
    def test_menu_exec_works_without_third_party_python_packages(self):
        # Given: a bastion menu helper and Python without site-packages.
        with tempfile.TemporaryDirectory() as directory:
            expect = Path(directory) / "expect"
            expect.write_text(
                "#!/bin/sh\n"
                "printf 'selected target\\n' > \"$6\"\n"
                "printf '%s\\n' '{\"success\":true,\"exit_code\":0}'\n",
                encoding="utf-8",
            )
            expect.chmod(0o700)
            environment = os.environ.copy()
            environment["PATH"] = f"{directory}{os.pathsep}{environment.get('PATH', '')}"

            # When: the real CLI dispatches a menu command to a live host.
            result = subprocess.run(
                [
                    sys.executable, "-S", str(ROOT / "scripts" / "ssh_skill.py"),
                    "exec", "prod", "hostname", "--menu-target", "cpp.a108-26-4.live.volc-bj-a",
                ],
                env=environment,
                capture_output=True,
                text=True,
                check=False,
            )

        # Then: the menu route succeeds without importing Paramiko or contacting the host.
        self.assertEqual(0, result.returncode, result.stderr)
        payload = json.loads(result.stdout)
        self.assertTrue(payload["success"])
        self.assertEqual("cpp.a108-26-4.live.volc-bj-a", payload["data"]["menu_target"])
        self.assertEqual("douyu_bastion_menu", payload["data"]["method"])


if __name__ == "__main__":
    unittest.main()

"""Exercise the real Expect helper against a local repainting menu."""

from pathlib import Path
import shutil
import subprocess
import sys
import unittest


ROOT = Path(__file__).resolve().parents[1]


@unittest.skipUnless(sys.platform == "darwin" and shutil.which("expect"), "macOS Expect required")
class BastionMenuRedrawTests(unittest.TestCase):
    def test_menu_repaint_does_not_preempt_target_selection(self):
        # Given: a menu that redraws its prompt while a host is typed.
        # When: the real helper selects a target and runs hostname.
        result = subprocess.run(
            [
                "/usr/bin/expect",
                "-f",
                str(ROOT / "tests" / "test_menu_redraw.exp"),
                str(ROOT / "scripts" / "douyu_bastion_exec.exp"),
            ],
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )

        # Then: a real target shell, rather than another prompt repaint, completes the command.
        self.assertEqual(0, result.returncode, result.stdout + result.stderr)
        self.assertIn("PASS: menu repaints do not prevent reaching target-host", result.stdout)

    def test_completed_hostname_does_not_wait_for_unresponsive_cleanup_menu(self):
        result = subprocess.run(
            [
                "/usr/bin/expect",
                "-f",
                str(ROOT / "tests" / "test_menu_redraw.exp"),
                str(ROOT / "scripts" / "douyu_bastion_exec.exp"),
                "cleanup_stalls",
            ],
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
        )

        self.assertEqual(0, result.returncode, result.stdout + result.stderr)

    def test_oa_code_uses_hidden_dialog_and_handles_cancel_timeout_and_no_tty(self):
        for scenario in ("success", "cancel", "timeout", "unavailable"):
            with self.subTest(scenario=scenario):
                result = subprocess.run(
                    [
                        "/usr/bin/expect",
                        "-f",
                        str(ROOT / "tests" / "test_menu_oa_dialog.exp"),
                        str(ROOT / "scripts" / "douyu_bastion_exec.exp"),
                        scenario,
                    ],
                    capture_output=True,
                    text=True,
                    timeout=20,
                    check=False,
                )
                self.assertEqual(0, result.returncode, result.stdout + result.stderr)
                self.assertIn(f"PASS: {scenario} OA dialog", result.stdout)


if __name__ == "__main__":
    unittest.main()

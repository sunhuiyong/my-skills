"""Behavioral checks for single-file downloads through the Douyu menu bastion."""

from pathlib import Path
import io
import json
import os
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from ssh_skill import CLIUsageError, _download_handler, build_parser, main


class MenuDownloadTests(unittest.TestCase):
    def test_download_accepts_menu_target_and_timeout(self):
        args = build_parser().parse_args(
            [
                "download",
                "prod",
                "/tmp/config.tar.gz",
                "/tmp/local-config.tar.gz",
                "--menu-target",
                "cpp.a108-26-4.live.volc-bj-a",
                "--timeout",
                "120",
            ]
        )

        self.assertEqual("cpp.a108-26-4.live.volc-bj-a", args.menu_target)
        self.assertEqual(120, args.timeout)

    def test_menu_download_rejects_resume_recursive_and_progress(self):
        for flag in ("--resume", "--recursive", "--progress"):
            with self.subTest(flag=flag):
                args = build_parser().parse_args(
                    ["download", "prod", "/tmp/source", "/tmp/dest", "--menu-target", "host", flag]
                )
                with self.assertRaises(CLIUsageError):
                    _download_handler(args)

    def test_timeout_without_menu_target_is_rejected_before_transfer(self):
        args = build_parser().parse_args(
            ["download", "example-host", "/tmp/source", "/tmp/dest", "--timeout", "120"]
        )

        with self.assertRaises(CLIUsageError):
            _download_handler(args)


@unittest.skipUnless(sys.platform == "darwin" and shutil.which("expect"), "macOS Expect required")
class MenuDownloadIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        source = (ROOT / "scripts" / "douyu_bastion_exec.exp").read_text(encoding="utf-8")
        old_spawn = "spawn -noecho /usr/bin/ssh -tt -F $ssh_config $alias"
        fake_spawn = f"spawn -noecho /usr/bin/expect -f {ROOT / 'tests' / 'fake_douyu_download_menu.exp'}"
        self.assertIn(old_spawn, source)
        self.expect_script = self.root / "menu-download.exp"
        self.expect_script.write_text(source.replace(old_spawn, fake_spawn), encoding="utf-8")

    def download(self, scenario="success", destination=None):
        from ssh_menu_download import run_menu_download

        destination = destination or self.root / "archive.tar.gz"
        with patch("ssh_menu_download._EXPECT_SCRIPT", self.expect_script), patch.dict(
            os.environ, {"SSH_SKILL_TEST_CASE": scenario}
        ):
            return run_menu_download(
                "prod", "cpp.a108-26-4.live.volc-bj-a", "/tmp/remote archive.tar.gz", destination, 5
            )

    def test_verified_download_is_private_and_does_not_expose_contents(self):
        result = self.download()

        self.assertTrue(result["success"], result)
        destination = self.root / "archive.tar.gz"
        self.assertEqual(b"service-config-secret", destination.read_bytes())
        self.assertEqual(0o600, destination.stat().st_mode & 0o777)
        self.assertEqual(21, result["data"]["size_bytes"])
        self.assertEqual("470acd666041e0e792bf67fd943da9876998b394b1457f5dabc71cdb14d06034", result["data"]["sha256"])
        self.assertNotIn("service-config-secret", str(result))
        self.assertNotIn("c2VydmljZS1jb25maWctc2VjcmV0", str(result))
        self.assertEqual([destination.name, self.expect_script.name], sorted(path.name for path in self.root.iterdir()))

    def test_binary_archive_bytes_survive_the_menu_pty(self):
        result = self.download("binary")

        self.assertTrue(result["success"], result)
        self.assertEqual(b"\x00\xff\x80config\x00", (self.root / "archive.tar.gz").read_bytes())

    def test_cli_emits_one_json_result_without_file_content(self):
        output = io.StringIO()
        destination = self.root / "cli-archive.tar.gz"
        with patch("ssh_menu_download._EXPECT_SCRIPT", self.expect_script), patch.dict(
            os.environ, {"SSH_SKILL_TEST_CASE": "success"}
        ):
            code = main(
                ["download", "prod", "/tmp/config.tar.gz", str(destination),
                 "--menu-target", "cpp.a108-26-4.live.volc-bj-a", "--timeout", "5"],
                stdout=output,
            )

        self.assertEqual(0, code)
        self.assertEqual(1, len(output.getvalue().splitlines()))
        self.assertTrue(json.loads(output.getvalue())["success"])
        self.assertNotIn("service-config-secret", output.getvalue())
        self.assertNotIn("c2VydmljZS1jb25maWctc2VjcmV0", output.getvalue())
        self.assertEqual(b"service-config-secret", destination.read_bytes())

    def test_hash_mismatch_removes_partial_and_does_not_publish_destination(self):
        result = self.download("hash_mismatch")

        self.assertFalse(result["success"])
        self.assertEqual("checksum_mismatch", result["error"]["code"])
        self.assertFalse((self.root / "archive.tar.gz").exists())
        self.assertEqual([self.expect_script.name], [path.name for path in self.root.iterdir()])

    def test_remote_error_does_not_publish_destination(self):
        result = self.download("remote_missing")

        self.assertFalse(result["success"])
        self.assertEqual("remote_file_unavailable", result["error"]["code"])
        self.assertFalse((self.root / "archive.tar.gz").exists())

    def test_remote_size_limit_does_not_publish_destination(self):
        result = self.download("oversized")

        self.assertFalse(result["success"])
        self.assertEqual("file_too_large", result["error"]["code"])
        self.assertFalse((self.root / "archive.tar.gz").exists())

    def test_invalid_payload_does_not_publish_destination(self):
        result = self.download("invalid_payload")

        self.assertFalse(result["success"])
        self.assertEqual("invalid_payload", result["error"]["code"])
        self.assertFalse((self.root / "archive.tar.gz").exists())

    def test_truncated_transfer_is_unknown_and_leaves_no_destination(self):
        result = self.download("truncated")

        self.assertFalse(result["success"])
        self.assertEqual("outcome_unknown", result["error"]["code"])
        self.assertFalse(result["error"]["retryable"])
        self.assertTrue(result["meta"]["request_id"])
        self.assertFalse((self.root / "archive.tar.gz").exists())

    def test_existing_destination_is_not_overwritten(self):
        destination = self.root / "archive.tar.gz"
        destination.write_bytes(b"original")

        result = self.download(destination=destination)

        self.assertFalse(result["success"])
        self.assertEqual("local_file_exists", result["error"]["code"])
        self.assertEqual(b"original", destination.read_bytes())


if __name__ == "__main__":
    unittest.main()

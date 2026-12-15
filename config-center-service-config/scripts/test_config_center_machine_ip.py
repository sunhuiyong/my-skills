#!/usr/bin/env python3
import unittest
from unittest.mock import Mock

from config_center_machine_ip import resolve_machine


class ResolveMachineTest(unittest.TestCase):
    def test_resolves_domain_with_typed_and_deduplicated_ips(self):
        client = Mock()
        client.post.return_value = {
            "data": {
                "id": "cpp.a108-26-4.live.volc-bj-a",
                "ip": [
                    {"type": 0, "ip": "10.108.26.4"},
                    {"type": 1, "ip": "10.108.26.4"},
                ],
                "status": "online",
            }
        }

        result = resolve_machine(client, "cpp.a108-26-4.live.volc-bj-a")

        client.post.assert_called_once_with(
            "machine/getmachineinfo", {"id": "cpp.a108-26-4.live.volc-bj-a"}
        )
        self.assertEqual(result["primary_ip"], "10.108.26.4")
        self.assertEqual(result["unique_ips"], ["10.108.26.4"])
        self.assertEqual(len(result["ip_entries"]), 2)


if __name__ == "__main__":
    unittest.main()

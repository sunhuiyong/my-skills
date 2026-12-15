"""Offline tests: no HTTP dependency, network, clipboard or Keychain access."""
import contextlib
import copy
import io
import json
import unittest
from unittest.mock import Mock, patch

import read_deployed_database as helper


SECRET = "DO_NOT_OUTPUT_PASSWORD"
BASE = ["--site", "live", "--server-name", "svc", "--filename", "config.json",
        "--connection-path", "MysqlConfig0", "--host-key", "Host", "--port-key", "Port",
        "--schema-key", "DbName"]


class Client:
    def __init__(self):
        self.calls = []
        self.closed = False
        self.responses = {
            "getserverlist": {"serverList": [{"gid": 1000, "serverName": "svc"}], "count": 1},
            "getserverdeployinfo": {"deploy": [{"sid": 1001, "procName": "p1"}, {"sid": 1002, "procName": "p2"}], "count": 2},
            "getserverconfigfiledeploy": {"deploy": [{"sid": 1001, "version": 2, "revision": 9}, {"sid": 1002, "version": 2, "revision": 9}]},
            "getserverconfigfileinfo": {"version": 2, "content": json.dumps({"MysqlConfig0": {"Host": "DB.Example.", "Port": "3306", "DbName": "db", "Password": SECRET}})},
        }

    def post(self, endpoint, payload):
        self.calls.append((endpoint, payload))
        response = self.responses[endpoint.removeprefix("server/")]
        if callable(response):
            response = response(payload)
        return {"error": 0, "data": copy.deepcopy(response)}

    def close(self):
        self.closed = True


class Tests(unittest.TestCase):
    def setUp(self):
        self.client = Client()
        self.args = helper.parse_args(BASE)

    def read(self):
        return helper.read_targets(self.client, self.args)

    def fails(self):
        with self.assertRaises(helper.DeploymentError) as caught:
            self.read()
        self.assertNotIn(SECRET, str(caught.exception))

    def test_sites_and_auth_close(self):
        for site in ("live", "online"):
            with self.subTest(site=site):
                argv = BASE.copy()
                argv[1] = site
                out, err = io.StringIO(), io.StringIO()
                with patch.object(helper, "open_client", return_value=self.client) as auth, contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                    self.assertEqual(helper.main(argv), 0)
                self.assertEqual(auth.call_args.args[0].site, site)
                result = json.loads(out.getvalue())
                self.assertEqual(result["site"], site)
                self.assertEqual(set(result), {"site", "service", "config_file", "key_paths", "targets"})
                self.assertNotIn(SECRET, out.getvalue() + err.getvalue())
                self.assertTrue(self.client.closed)

    def test_lazy_auth_scope(self):
        scope = Mock()
        factory = Mock(return_value=self.client)
        with patch.dict("sys.modules", {"config_center_auth": Mock(CredentialScope=scope), "config_center_service_config": Mock(open_authenticated_client=factory)}):
            self.assertIs(helper.open_client(self.args), self.client)
        scope.assert_called_once_with("https://cpp.dz11.com", "live", "CONFIG_CENTER_COOKIE")
        factory.assert_called_once_with(scope.return_value, timeout=15)

    def test_shared_version_once(self):
        result = self.read()
        self.assertEqual(len(result["targets"]), 1)
        self.assertEqual(len(result["targets"][0]["processes"]), 2)
        self.assertEqual(sum(e.endswith("getserverconfigfileinfo") for e, _ in self.client.calls), 1)
        self.assertFalse(any(p.get("version") == 0 for _, p in self.client.calls))

    def test_multiple_versions_targets_and_normalization(self):
        self.client.responses["getserverconfigfiledeploy"]["deploy"][1]["version"] = 3
        def info(p):
            host = "db.example" if p["version"] == 3 else "DB.Example."
            return {"version": p["version"], "content": json.dumps({"MysqlConfig0": {"Host": host, "Port": 3306, "DbName": "db"}, "other": {"Host": "other", "Port": 3307, "DbName": "db2"}})}
        self.client.responses["getserverconfigfileinfo"] = info
        self.args.connection_path += ["other", "MysqlConfig0"]
        result = self.read()
        self.assertEqual(len(result["targets"]), 2)
        self.assertEqual(result["targets"][0]["host"], "DB.Example.")
        self.assertEqual(len(result["targets"][0]["processes"]), 2)
        self.assertEqual(len([1 for e, _ in self.client.calls if e.endswith("getserverconfigfileinfo")]), 2)

    def test_missing_and_undeployed(self):
        for sid in ([9999], [1001]):
            self.args.sid = sid
            self.client.responses["getserverconfigfiledeploy"]["deploy"][0]["version"] = 0
            self.fails()
        self.client.responses["getserverconfigfiledeploy"]["deploy"] = []
        self.fails()

    def test_duplicate_deployment(self):
        rows = self.client.responses["getserverconfigfiledeploy"]["deploy"]
        rows.append(dict(rows[0], version=3))
        self.fails()

    def test_exact_service_and_gid(self):
        rows = self.client.responses["getserverlist"]["serverList"]
        rows.append({"gid": 2000, "serverName": "svc-extra"})
        self.client.responses["getserverlist"]["count"] = 2
        self.assertEqual(self.read()["service"]["gid"], 1000)
        rows[1]["serverName"] = "svc"
        self.fails()
        self.args.gid, self.args.server_name = 2000, None
        self.assertEqual(self.read()["service"]["gid"], 2000)
        self.args.gid = 3000
        self.fails()

    def test_pagination(self):
        self.args.pagesize = 1
        self.client.responses["getserverlist"] = lambda p: {"count": 2, "serverList": [{"gid": p["curpage"] * 1000, "serverName": "svc" if p["curpage"] == 2 else "other"}]}
        self.client.responses["getserverdeployinfo"] = lambda p: {"count": 2, "deploy": [{"sid": 1000 + p["curpage"], "procName": "p"}]}
        self.assertEqual(self.read()["service"]["gid"], 2000)
        for mode in ("empty", "duplicate", "changed", "limit", "over", "shape"):
            with self.subTest(mode=mode):
                self.args.max_pages = 1 if mode == "limit" else 100
                def broken(p):
                    page = p["curpage"]
                    return {"count": (3 if page == 2 and mode == "changed" else 2),
                            "serverList": None if mode == "shape" else ([] if page == 2 and mode == "empty" else [{"gid": 1000 if mode == "duplicate" else page * 1000, "serverName": "svc"}] * (2 if mode == "over" else 1))}
                self.client.responses["getserverlist"] = broken
                self.fails()

    def test_paths_array_and_missing(self):
        self.client.responses["getserverconfigfileinfo"]["content"] = json.dumps({"array": [{"Host": "db", "Port": 1, "DbName": "db"}]})
        self.args.connection_path = ["array.0"]
        self.assertEqual(self.read()["targets"][0]["host"], "db")
        for path in ("array.1", "array.x", "missing", "array.0.Host.x"):
            self.args.connection_path = [path]
            self.fails()

    def test_invalid_connection_and_json(self):
        for host, port, schema in [("https://user:password@host/db", 3306, "db"), ("user@host", 3306, "db"), ("host?x", 3306, "db"), ("white space", 3306, "db"), ("", 3306, "db"), ("db", 65536, "db"), ("db", True, "db"), ("db", 0, "db"), ("db", 3306, "")]:
            self.client.responses["getserverconfigfileinfo"]["content"] = json.dumps({"MysqlConfig0": {"Host": host, "Port": port, "DbName": schema}})
            self.fails()
        self.client.responses["getserverconfigfileinfo"]["content"] = SECRET
        self.fails()

    def test_no_schema(self):
        self.args.schema_key = None
        self.assertIsNone(self.read()["targets"][0]["schema"])

    def test_invalid_cli_never_auth(self):
        for extra in (["--gid", "0"], ["--site", "dev"], ["--schema-key", "Password"], ["--connection-path", "bad..path"], ["--sid", "1", "--sid", "1"], ["--unknown", SECRET]):
            with patch.object(helper, "open_client") as auth, contextlib.redirect_stderr(io.StringIO()) as err:
                self.assertEqual(helper.main(BASE + extra), 2)
                auth.assert_not_called()
                self.assertNotIn(SECRET, err.getvalue())
        with patch.object(helper, "open_client") as auth, contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(helper.main([]), 2)
            auth.assert_not_called()

    def test_errors_sanitized_and_close(self):
        for auth_failure in (False, True):
            out, err = io.StringIO(), io.StringIO()
            self.client.post = Mock(side_effect=RuntimeError(SECRET))
            with patch.object(helper, "open_client", side_effect=RuntimeError(SECRET) if auth_failure else None, return_value=self.client), contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                self.assertEqual(helper.main(BASE), 2)
            self.assertEqual(out.getvalue(), "")
            self.assertIn("config-center:", err.getvalue())
            self.assertNotIn(SECRET, err.getvalue())
            if not auth_failure:
                self.assertTrue(self.client.closed)


if __name__ == "__main__":
    unittest.main()

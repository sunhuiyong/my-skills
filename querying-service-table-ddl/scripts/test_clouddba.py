"""Offline routing and response-contract tests; no real credentials or network."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

HERE = Path(__file__).resolve().parent


class RoutingTests(unittest.TestCase):
    def run_script(self, args, response=None, stdin=''):
        with tempfile.TemporaryDirectory() as directory:
            curl = Path(directory) / 'curl'
            curl.write_text('#!/usr/bin/env python3\nimport json,os,sys\nconfig=sys.stdin.read()\nparams=dict(json.loads(line.split(" = ",1)[1]).split("=",1) for line in config.splitlines() if line.startswith("data-urlencode = "))\nprint("QUERY="+json.dumps(params),file=sys.stderr)\nprint(os.environ["TEST_RESPONSE"])\nprint(sys.argv[-3],file=sys.stderr)\n')
            curl.chmod(0o700)
            env = dict(os.environ, PATH=directory + os.pathsep + os.environ['PATH'],
                       CLOUDDBA_X_TOKEN='offline-token', CLOUDDBA_AUTHORIZATION='offline-cookie',
                       TEST_RESPONSE=json.dumps(response or {}))
            return subprocess.run(['bash', str(HERE / 'clouddba.sh'), *args],
                                  input=stdin, capture_output=True, text=True, env=env)

    def test_live(self):
        row = {'table_name': 'example', 'table_schema': 'test_db'}
        result = self.run_script(['--site', 'live', 'tables', 'example'],
                                {'code': 0, 'data': {'items': [row], 'total': 1}})
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('/DBTestTable', result.stderr)
        query = json.loads(next(line[6:] for line in result.stderr.splitlines() if line.startswith('QUERY=')))
        self.assertEqual(query, {'page': '1', 'limit': '10', 'ip_dns': '', 'db_type': 'mysql',
                                 'table_name': 'example', 'table_schema': ''})
        self.assertEqual(json.loads(result.stdout)['items'], [row])

    def test_online(self):
        row = {'Name': 'example', 'db': 'prod_db', 'instance_id': 123}
        result = self.run_script(['--site', 'online', 'tables', 'example'],
                                {'code': 0, 'data': {'items': [row], 'total': 1}})
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('/getTableInfo', result.stderr)
        self.assertEqual(json.loads(result.stdout)['items'], [row])

    def test_online_filtered(self):
        row = {'Name': 'example', 'db': 'prod_db', 'instance_id': 123}
        result = self.run_script(['--site', 'online', 'tables', 'example', '1', '10',
                                  '--db', 'prod_db', '--instance-id', '123'],
                                {'code': 0, 'data': {'items': [row], 'total': 1}})
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('/getTableInfo', result.stderr)
        self.assertNotIn('unfiltered', result.stderr)
        self.assertEqual(json.loads(result.stdout)['items'], [row])

    def test_live_rejects_online_selectors(self):
        result = self.run_script(['--site', 'live', 'tables', 'example', '1', '10',
                                  '--db', 'prod_db', '--instance-id', '123'])
        self.assertEqual(result.returncode, 2)
        self.assertNotIn('https://', result.stderr)

    def test_empty_live_result(self):
        result = self.run_script(['--site', 'live', 'tables', 'example'],
                                {'code': 0, 'data': {'items': None, 'total': 0}})
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout), {'items': [], 'total': 0})

    def test_null_items_with_positive_total_is_invalid(self):
        result = self.run_script(['--site', 'live', 'tables', 'example'],
                                {'code': 0, 'data': {'items': None, 'total': 1}})
        self.assertNotEqual(result.returncode, 0)

    def test_missing_site(self):
        result = self.run_script(['tables', 'example'])
        self.assertEqual(result.returncode, 2)
        self.assertNotIn('https://', result.stderr)

    def test_live_ddl_preserves_selected_row_fields(self):
        row = {'create_time': 123, 'data_length': 100, 'db_host': '192.0.2.5',
               'db_port': 3327, 'db_title': '测试,数据库', 'dns': 'db.example.test',
               'index_length': 20, 'table_comment': '流水表', 'table_name': 'example',
               'table_rows': 12, 'table_schema': 'test_db', 'table_type': 'BASE TABLE',
               'update_time': 0}
        sql = 'CREATE TABLE `example` (`id` int)'
        result = self.run_script(['--site', 'live', 'ddl'],
                                {'code': 0, 'data': {'items': {'Table': 'example', 'tbDDL': sql}}},
                                json.dumps(row))
        self.assertEqual(result.returncode, 0, result.stderr)
        query = json.loads(next(line[6:] for line in result.stderr.splitlines() if line.startswith('QUERY=')))
        self.assertEqual(query, {key: str(value) for key, value in row.items()})
        self.assertIn('/DBTestTableDDL2', result.stderr)
        self.assertEqual(result.stdout.strip(), sql)

    def test_live_ddl_rejects_wrong_table(self):
        row = {'db_host': '192.0.2.5', 'db_port': 3327,
               'table_schema': 'test_db', 'table_name': 'example'}
        result = self.run_script(['--site', 'live', 'ddl'],
                                {'code': 0, 'data': {'items': {'Table': 'other',
                                  'tbDDL': 'CREATE TABLE `other` (`id` int)'}}}, json.dumps(row))
        self.assertNotEqual(result.returncode, 0)

    def test_live_ddl_rejects_sql_name_even_when_metadata_matches(self):
        row = {'db_host': '192.0.2.5', 'db_port': 3327,
               'table_schema': 'test_db', 'table_name': 'example'}
        result = self.run_script(['--site', 'live', 'ddl'],
                                {'code': 0, 'data': {'items': {'Table': 'example',
                                  'tbDDL': 'CREATE TABLE `other` (`id` int)'}}}, json.dumps(row))
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.stdout, '')

    def test_online_ddl(self):
        row = {'id': 1, 'instance_id': 2, 'db_host': 'offline', 'db_port': 3306,
               'db': 'example_db', 'Name': 'example'}
        sql = 'CREATE TABLE `example` (`id` int)'
        result = self.run_script(['--site', 'online', 'ddl'],
                                {'code': 0, 'data': sql}, json.dumps(row))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('/getTableDdl', result.stderr)
        self.assertEqual(result.stdout.strip(), sql)

    def test_online_ddl_rejects_wrong_table(self):
        row = {'id': 1, 'instance_id': 2, 'db_host': 'offline', 'db_port': 3306,
               'db': 'example_db', 'Name': 'example'}
        result = self.run_script(['--site', 'online', 'ddl'],
                                {'code': 0, 'data': 'CREATE TABLE `other` (`id` int)'},
                                json.dumps(row))
        self.assertNotEqual(result.returncode, 0)

    def test_online_ddl_requires_original_identity(self):
        result = self.run_script(['--site', 'online', 'ddl'], stdin='{"id":1}')
        self.assertNotEqual(result.returncode, 0)
        self.assertNotIn('https://', result.stderr)

    def test_business_error(self):
        result = self.run_script(['--site', 'online', 'tables', 'example'], {'code': 3})
        self.assertNotEqual(result.returncode, 0)


if __name__ == '__main__':
    unittest.main()

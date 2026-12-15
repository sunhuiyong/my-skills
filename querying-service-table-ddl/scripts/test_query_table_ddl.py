"""Offline pagination/matching checks; no real network, Keychain, or clipboard."""
import contextlib
import io
import json
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import query_table_ddl as q


def row(host='db.example.test', port=3323, schema='example_db'):
    return {'db_host': '192.0.2.5', 'dns': host, 'db_port': port,
            'table_schema': schema, 'table_name': 'example', 'table_rows': 10}


def args(**changes):
    return SimpleNamespace(**dict({'site': 'live', 'host': 'db.example.test', 'port': 3323,
                                   'schema': 'example_db', 'table': 'example',
                                   'page_size': 2, 'max_pages': 10, 'instance_id': None}, **changes))


def page(rows, total):
    return json.dumps({'items': rows, 'total': total})


def deployment():
    return {'site': 'live', 'service': {'gid': 38000, 'name': 'OwnerLevelServer'},
            'config_file': 'log_mysql_config.json',
            'key_paths': {'connections': ['MysqlConfig0'], 'host': 'Host', 'port': 'Port', 'schema': 'DbName'},
            'targets': [{'host': 'db.example.test', 'port': 3323, 'schema': 'example_db',
                         'processes': [{'sid': 38001, 'name': 'OwnerLevelServer1', 'version': 2, 'revision': 100}]}]}


class QueryTests(unittest.TestCase):
    def test_complete_pagination_before_ddl_and_preserve_original_row(self):
        selected = row()
        request = Mock(side_effect=[page([row('other.example.test'), selected], 3),
                                    page([row(port=3327)], 3), 'CREATE TABLE `example` (`id` int)'])
        result = q.query(args(), request)
        self.assertEqual(result['coverage'], {'total': 3, 'returned': 3, 'pages': 2,
                                              'complete': True, 'matched': 1})
        self.assertEqual(request.call_args_list[1].args[0], ['tables', 'example', '2', '2'])
        self.assertEqual(request.call_args_list[2].args[0], ['ddl'])
        self.assertEqual(json.loads(request.call_args_list[2].kwargs['stdin']), selected)

    def test_host_normalization_and_unknown_schema(self):
        request = Mock(side_effect=[page([row()], 1), 'CREATE TABLE `example` (`id` int)'])
        result = q.query(args(host='DB.EXAMPLE.TEST.', schema=None), request)
        self.assertEqual(result['database']['schema'], 'example_db')

    def test_zero_or_ambiguous_match_never_fetches_ddl(self):
        for rows, options in [([], {}), ([row('other.example.test')], {}),
                               ([row(), row(schema='second_db')], {'schema': None}),
                               ([row(port=3327)], {})]:
            with self.subTest(rows=rows):
                request = Mock(return_value=page(rows, len(rows)))
                with self.assertRaises(q.QueryError) as caught:
                    q.query(args(**options), request)
                self.assertTrue(caught.exception.coverage['complete'])
                self.assertEqual(request.call_count, 1)

    def test_incomplete_or_invalid_pagination_never_fetches_ddl(self):
        cases = [([page([row()], 2), page([], 2)], {}),
                 ([page([row()], 2), page([row()], 3)], {}),
                 ([page([row()], 2), page([row()], 2)], {}),
                 ([page([row()], 2)], {'max_pages': 1}),
                 ([json.dumps({'items': None, 'total': 1})], {}),
                 ([page([row()], 0)], {})]
        for responses, options in cases:
            with self.subTest(responses=responses):
                request = Mock(side_effect=responses)
                with self.assertRaises(q.QueryError) as caught:
                    q.query(args(**options), request)
                self.assertFalse(caught.exception.coverage['complete'])
                self.assertTrue(all(call.args[0][0] == 'tables' for call in request.call_args_list))

    def test_partially_overlapping_pages_are_incomplete(self):
        request = Mock(side_effect=[page([row(), row('second.example.test')], 4),
                                    page([row('second.example.test'), row('third.example.test')], 4)])
        with self.assertRaises(q.QueryError) as caught:
            q.query(args(), request)
        self.assertFalse(caught.exception.coverage['complete'])
        self.assertEqual(request.call_count, 2)

    def test_duplicate_records_in_one_page_are_deduplicated(self):
        request = Mock(side_effect=[page([row(), row()], 2), 'CREATE TABLE `example` (`id` int)'])
        self.assertEqual(q.query(args(), request)['coverage']['matched'], 1)

    def test_online_original_record_and_selectors(self):
        selected = {'Name': 'example', 'db': 'example_db', 'db_host': 'db.example.test',
                    'db_port': 3323, 'instance_id': 12, 'id': 34}
        request = Mock(side_effect=[page([selected], 1), 'CREATE TABLE `example` (`id` int)'])
        result = q.query(args(site='online', instance_id=12), request)
        self.assertEqual(request.call_args_list[0].args[0][-4:],
                         ['--db', 'example_db', '--instance-id', '12'])
        self.assertEqual(result['database']['record_id'], 34)
        self.assertEqual(json.loads(request.call_args.kwargs['stdin']), selected)

    def test_conflicting_online_record_ids_are_ambiguous(self):
        selected = {'Name': 'example', 'db': 'example_db', 'db_host': 'db.example.test',
                    'db_port': 3323, 'instance_id': 12, 'id': 34}
        request = Mock(return_value=page([selected, dict(selected, id=35)], 2))
        with self.assertRaises(q.QueryError):
            q.query(args(site='online', instance_id=12), request)
        self.assertEqual(request.call_count, 1)

    def test_ddl_failure_is_not_success(self):
        for response in ['', q.SessionError('offline DDL failure')]:
            request = Mock(side_effect=[page([row()], 1), response])
            with self.subTest(response=response), self.assertRaises(q.QueryError):
                q.query(args(), request)

    def test_invalid_arguments_never_resolve_credentials(self):
        base = ['--site', 'live', '--host', 'db.example.test', '--port', '3323', '--table', 'example']
        for extra in [['--page-size', '1001'], ['--instance-id', '1'], ['--port', '0'],
                      ['--max-pages', '0'], ['--schema', '']]:
            with self.subTest(extra=extra), patch.object(q, 'resolve_session') as session:
                with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                    q.main(base + extra)
                session.assert_not_called()

    def test_one_session_resolution_for_list_and_ddl(self):
        responses = [SimpleNamespace(returncode=0, stdout=page([row()], 1), stderr=''),
                     SimpleNamespace(returncode=0, stdout='CREATE TABLE `example` (`id` int)', stderr='')]
        argv = ['--site', 'live', '--host', 'db.example.test', '--port', '3323',
                '--schema', 'example_db', '--table', 'example']
        output = io.StringIO()
        with patch.object(q, 'resolve_session', return_value=('offline', 'offline')) as session, \
             patch.object(q.subprocess, 'run', side_effect=responses), contextlib.redirect_stdout(output):
            self.assertEqual(q.main(argv), 0)
        session.assert_called_once_with('live')
        self.assertEqual(json.loads(output.getvalue())['coverage']['matched'], 1)

    def test_deployment_input_merges_provenance_and_strips_unknown_fields(self):
        source = deployment()
        source['password'] = 'DO_NOT_OUTPUT'
        source['targets'][0]['password'] = 'DO_NOT_OUTPUT'
        responses = [SimpleNamespace(returncode=0, stdout=page([row()], 1), stderr=''),
                     SimpleNamespace(returncode=0, stdout='CREATE TABLE `example` (`id` int)', stderr='')]
        output = io.StringIO()
        with patch.object(q.sys, 'stdin', io.StringIO(json.dumps(source))), \
             patch.object(q, 'resolve_session', return_value=('offline', 'offline')) as session, \
             patch.object(q.subprocess, 'run', side_effect=responses), contextlib.redirect_stdout(output):
            self.assertEqual(q.main(['--site', 'live', '--deployment', '-', '--table', 'example']), 0)
        result = json.loads(output.getvalue())
        self.assertTrue(result['complete'])
        self.assertEqual(result['deployment']['service']['gid'], 38000)
        self.assertEqual(result['results'][0]['processes'][0]['version'], 2)
        self.assertNotIn('DO_NOT_OUTPUT', output.getvalue())
        session.assert_called_once_with('live')

    def test_invalid_deployment_never_authenticates(self):
        cases = []
        for mutate in [lambda s: s.update(site='online'), lambda s: s.update(targets=[]),
                       lambda s: s['targets'][0].update(port=65536),
                       lambda s: s['targets'][0].update(host='mysql://name:password@host'),
                       lambda s: s['targets'][0]['processes'][0].update(version=0)]:
            source = deployment()
            mutate(source)
            cases.append(json.dumps(source))
        cases += ['', '{DO_NOT_OUTPUT', 'null', '[]']
        for raw in cases:
            with self.subTest(raw=raw), patch.object(q.sys, 'stdin', io.StringIO(raw)), \
                 patch.object(q, 'resolve_session') as session, contextlib.redirect_stderr(io.StringIO()) as error:
                self.assertEqual(q.main(['--site', 'live', '--deployment', '-', '--table', 'example']), 2)
                session.assert_not_called()
                self.assertNotIn('DO_NOT_OUTPUT', error.getvalue())

    def test_deployment_schema_assertion_mismatch_never_authenticates(self):
        with patch.object(q.sys, 'stdin', io.StringIO(json.dumps(deployment()))), \
             patch.object(q, 'resolve_session') as session, contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(q.main(['--site', 'live', '--deployment', '-', '--table', 'example',
                                     '--schema', 'wrong_db']), 2)
        session.assert_not_called()

    def test_deployment_can_supply_schema_from_code_when_config_unknown(self):
        source = deployment()
        source['targets'][0]['schema'] = None
        source['key_paths']['schema'] = None
        options = q.parse_args(['--site', 'live', '--deployment', '-', '--table', 'example', '--schema', 'example_db'])
        with patch.object(q.sys, 'stdin', io.StringIO(json.dumps(source))):
            self.assertIsNone(q.load_deployment(options)['targets'][0]['schema'])

    def test_multiple_targets_share_session_and_preserve_completed_results_on_failure(self):
        source = deployment()
        source['targets'].append({'host': 'other.example.test', 'port': 3323, 'schema': 'example_db',
                                  'processes': [{'sid': 38002, 'name': 'OwnerLevelServer2', 'version': 3, 'revision': 101}]})
        successful = {'database': {'host': '192.0.2.5'}, 'ddl': 'CREATE TABLE `example` (`id` int)'}
        error = io.StringIO()
        with patch.object(q.sys, 'stdin', io.StringIO(json.dumps(source))), \
             patch.object(q, 'resolve_session', return_value=('offline', 'offline')) as session, \
             patch.object(q, 'query', side_effect=[successful, q.QueryError('offline failure', {'complete': False})]), \
             contextlib.redirect_stderr(error):
            self.assertEqual(q.main(['--site', 'live', '--deployment', '-', '--table', 'example']), 2)
        result = json.loads(error.getvalue())
        self.assertFalse(result['complete'])
        self.assertEqual(len(result['results']), 1)
        self.assertEqual(result['results'][0]['processes'][0]['sid'], 38001)
        self.assertEqual(result['pending_targets'], 1)
        session.assert_called_once_with('live')

    def test_one_online_selector_cannot_cover_distinct_instances(self):
        source = deployment()
        source['site'] = 'online'
        source['targets'].append(dict(source['targets'][0], host='other.example.test'))
        with patch.object(q.sys, 'stdin', io.StringIO(json.dumps(source))), \
             patch.object(q, 'resolve_session') as session, contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(q.main(['--site', 'online', '--deployment', '-', '--table', 'example', '--instance-id', '12']), 2)
        session.assert_not_called()

    def test_deployment_port_override_is_invalid_before_auth(self):
        with patch.object(q, 'resolve_session') as session, contextlib.redirect_stderr(io.StringIO()), \
             self.assertRaises(SystemExit):
            q.main(['--site', 'live', '--deployment', '-', '--port', '3323', '--table', 'example'])
        session.assert_not_called()


if __name__ == '__main__':
    unittest.main()

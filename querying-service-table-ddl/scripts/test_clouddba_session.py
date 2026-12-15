"""Offline tests: no network, Keychain, clipboard, or shell execution."""
import contextlib
import io
import json
import os
import unittest
import urllib.error
from unittest.mock import patch

import clouddba_session as session


class SessionTests(unittest.TestCase):
    def setUp(self):
        self.stack = contextlib.ExitStack()
        self.addCleanup(self.stack.close)
        self.stack.enter_context(patch.dict(os.environ, {}, clear=True))
        self.open = self.stack.enter_context(patch.object(session.urllib.request, 'build_opener')).return_value.open
        self.clipboard = self.stack.enter_context(patch.object(session, '_clipboard', return_value="x-token: fresh Authorization=new"))
        self.store = {}
        self.read = self.stack.enter_context(patch.object(session, 'read_password', side_effect=lambda service, account: self.store.get((service, account))))
        self.write = self.stack.enter_context(patch.object(session, 'write_password', side_effect=lambda service, account, value: self.store.__setitem__((service, account), value)))
        self.delete = self.stack.enter_context(patch.object(session, 'delete_password', side_effect=lambda service, account: self.store.pop((service, account), None)))
        self.execv = self.stack.enter_context(patch.object(session.os, 'execv'))
        self.execve = self.stack.enter_context(patch.object(session.os, 'execve'))
        self.stack.enter_context(patch.object(session.time, 'time', return_value=100))

    def response(self, body):
        self.open.side_effect = None
        self.open.return_value.__enter__.return_value = io.StringIO(json.dumps(body))

    def cached(self):
        session._save_cached('cached-token', 'cached-auth')
        self.delete.reset_mock()
        self.write.reset_mock()
        return dict(self.store)

    def test_non_auth_failures_retain_cache(self):
        original = self.cached()
        for failure in ('business', '403', '302', '500', 'network', 'format', 'shape', 'string-code', 'bool-code'):
            with self.subTest(failure=failure):
                self.response({'code': 31000, 'message': 'SECRET'})
                if failure.isdigit():
                    self.open.side_effect = urllib.error.HTTPError('SECRET', int(failure), 'SECRET', {}, None)
                elif failure == 'network':
                    self.open.side_effect = urllib.error.URLError('SECRET')
                elif failure == 'format':
                    self.open.return_value.__enter__.return_value = io.StringIO('SECRET')
                elif failure == 'shape':
                    self.response([])
                elif failure == 'string-code':
                    self.response({'code': '3'})
                elif failure == 'bool-code':
                    self.response({'code': False})
                with self.assertRaises(session.SessionError) as error:
                    session.resolve_session()
                self.assertNotIn('SECRET', str(error.exception))
                self.assertEqual(self.store, original)
                self.delete.assert_not_called()
                self.clipboard.assert_not_called()

    def test_explicit_auth_failures(self):
        self.response({'code': 3})
        self.assertFalse(session.verify('t', 'a'))
        self.open.side_effect = urllib.error.HTTPError('url', 401, 'unauthorized', {}, None)
        self.assertFalse(session.verify('t', 'a'))

    def test_rejected_cache_is_replaced(self):
        for failure in (3, 401):
            with self.subTest(failure=failure):
                self.cached()
                first = io.StringIO('{"code":3}') if failure == 3 else urllib.error.HTTPError('url', 401, 'unauthorized', {}, None)
                if failure == 3:
                    self.open.side_effect = None
                    self.open.return_value.__enter__.side_effect = [first, io.StringIO('{"code":0}')]
                else:
                    opener_result = self.open.return_value
                    opener_result.__enter__.side_effect = None
                    opener_result.__enter__.return_value = io.StringIO('{"code":0}')
                    self.open.side_effect = [first, opener_result]
                self.assertEqual(session.resolve_session(), ('fresh', 'new'))
                self.assertTrue(self.delete.called)
                self.assertEqual(session._load_cached()[:2], ('fresh', 'new'))

    def test_expired_cache_refresh(self):
        self.cached()
        self.response({'code': 0})
        with patch.object(session.time, 'time', return_value=100 + session.TTL_SECONDS):
            self.assertEqual(session.resolve_session(), ('fresh', 'new'))
        self.clipboard.assert_called_once()
        self.assertEqual(self.open.call_count, 1)

    def test_sites_share_cache(self):
        original = self.cached()
        for site in ('live', 'online'):
            self.response({'code': 0})
            self.assertEqual(session.resolve_session(site), ('cached-token', 'cached-auth'))
        self.assertEqual(self.store, original)
        self.assertEqual({key[0] for key in self.store}, {session.SERVICE})
        self.clipboard.assert_not_called()
        self.delete.assert_not_called()

    def test_invalid_arguments_do_not_authenticate(self):
        invalid = [[], ['--site'], ['--site', 'pre', 'ddl'], ['ddl'],
                   ['--site', 'live', 'unknown']]
        invalid += [['--site', site, *args] for site in ('live', 'online') for args in (
            ['tables'], ['tables', ''], ['tables', 't', '0'], ['tables', 't', '-1'],
            ['tables', 't', '1', '1001'], ['tables', 't', '1', 'x'],
            ['tables', 't', '1', '1', '--db', 's'], ['ddl', 'extra'],
            ['tables', 't', '1', '1', '--db', 's', '--instance-id', '0'],
            ['tables', 't', '1', '1', '--db', '', '--instance-id', '1'])]
        invalid.append(['--site', 'live', 'tables', 't', '1', '1', '--db', 's', '--instance-id', '1'])
        with patch.object(session, 'resolve_session') as resolve, contextlib.redirect_stderr(io.StringIO()):
            for args in invalid:
                with self.subTest(args=args):
                    self.assertEqual(session.main(args), 2)
            resolve.assert_not_called()
        self.execve.assert_not_called()
        self.read.assert_not_called()
        self.clipboard.assert_not_called()

    def test_valid_commands_forwarded_unchanged(self):
        commands = [['--site', site, *args] for site in ('live', 'online') for args in (
            ['ddl'], ['tables', 't'], ['tables', 't', '2'], ['tables', 't', '2', '1000'])]
        commands.append(['--site', 'online', 'tables', 't', '1', '10', '--db', 's', '--instance-id', '42'])
        with patch.object(session, 'resolve_session', return_value=('t', 'a')) as resolve:
            for args in commands:
                self.assertEqual(session.main(args), 0)
                resolve.assert_called_with(args[1])
                executable, forwarded, env = self.execve.call_args.args
                self.assertEqual(executable, '/bin/bash')
                self.assertEqual(forwarded[2:], args)
                self.assertEqual(env['CLOUDDBA_X_TOKEN'], 't')

    def test_help_does_not_authenticate(self):
        with patch.object(session, 'resolve_session') as resolve:
            for args in (['--help'], ['-h'], ['--site', 'online', '--help']):
                self.assertEqual(session.main(args), 0)
            resolve.assert_not_called()
        self.read.assert_not_called()
        self.clipboard.assert_not_called()


if __name__ == '__main__':
    unittest.main()

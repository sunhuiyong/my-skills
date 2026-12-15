#!/usr/bin/env python3
"""Fetch a DDL after complete pagination and exact deployed-database matching."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

from clouddba_session import KeychainUnlockRequired, SessionError, resolve_session

HERE = Path(__file__).resolve().parent


class QueryError(RuntimeError):
    def __init__(self, message, coverage):
        super().__init__(message)
        self.coverage = dict(coverage)


def normalized_host(host):
    return str(host).lower().rstrip('.')


def query(args, request):
    """request(command, stdin=None) uses the existing read-only shell implementation."""
    coverage = {'total': None, 'returned': 0, 'pages': 0, 'complete': False}
    seen_pages, seen_rows, matches, candidates = set(), set(), {}, []
    table_key, schema_key = ('table_name', 'table_schema') if args.site == 'live' else ('Name', 'db')
    for page in range(1, args.max_pages + 1):
        command = ['tables', args.table, str(page), str(args.page_size)]
        if args.instance_id is not None:
            command += ['--db', args.schema, '--instance-id', str(args.instance_id)]
        try:
            data = json.loads(request(command))
        except (ValueError, SessionError) as exc:
            raise QueryError('Table-list request or JSON decoding failed: ' + str(exc), coverage) from exc
        if not isinstance(data, dict):
            raise QueryError('Invalid table-list response', coverage)
        rows, total = data.get('items'), data.get('total')
        if not isinstance(rows, list) or type(total) is not int or total < 0:
            raise QueryError('Invalid items/total in table-list response', coverage)
        if coverage['total'] is not None and coverage['total'] != total:
            raise QueryError('Table-list total changed during pagination; retry the query', coverage)
        coverage['total'] = total
        coverage['pages'] = page
        if len(rows) > args.page_size or coverage['returned'] + len(rows) > total:
            raise QueryError('Returned row count contradicts page size or total', coverage)
        if not rows and coverage['returned'] < total:
            raise QueryError('Premature empty page; pagination incomplete', coverage)
        fingerprint = hashlib.sha256(json.dumps(rows, sort_keys=True).encode()).digest()
        if rows and fingerprint in seen_pages:
            raise QueryError('Repeated page; pagination incomplete', coverage)
        seen_pages.add(fingerprint)
        row_fingerprints = {hashlib.sha256(json.dumps(row, sort_keys=True).encode()).digest() for row in rows}
        if row_fingerprints & seen_rows:
            raise QueryError('Overlapping pages; pagination completeness cannot be established', coverage)
        seen_rows.update(row_fingerprints)
        coverage['returned'] += len(rows)
        for row in rows:
            if not isinstance(row, dict):
                raise QueryError('Table-list row is not an object', coverage)
            if row.get(table_key) != args.table:
                continue
            identity = {key: row.get(key) for key in ('db_host', 'dns', 'db_port', schema_key, table_key)}
            if len(candidates) < 20 and identity not in candidates:
                candidates.append(identity)
            hosts = [normalized_host(row.get(key, '')) for key in ('db_host', 'dns')]
            if normalized_host(args.host) not in hosts:
                continue
            if str(row.get('db_port')) != str(args.port):
                continue
            if args.schema is not None and row.get(schema_key) != args.schema:
                continue
            if args.instance_id is not None and str(row.get('instance_id')) != str(args.instance_id):
                continue
            if not row.get('db_host') or not row.get(schema_key):
                raise QueryError('Matching row lacks host/schema identity', coverage)
            key = (normalized_host(row['db_host']), args.port, row[schema_key], args.table)
            if key in matches and row.get('id') != matches[key].get('id'):
                raise QueryError('Conflicting record IDs for one database/table identity', coverage)
            matches[key] = row
        if coverage['returned'] == total:
            coverage['complete'] = True
            break
    if not coverage['complete']:
        raise QueryError('Page limit reached; pagination incomplete (increase --max-pages)', coverage)
    if len(matches) != 1:
        coverage['matched'] = len(matches)
        coverage['candidate_sample'] = candidates
        raise QueryError('Expected one matching database/table; check configuration or provide verified alias mapping', coverage)
    row = next(iter(matches.values()))
    try:
        ddl = request(['ddl'], stdin=json.dumps(row))
    except SessionError as exc:
        raise QueryError('DDL request failed: ' + str(exc), coverage) from exc
    if not ddl.strip():
        raise QueryError('DDL response is empty', coverage)
    return {'site': args.site, 'configured_host': args.host,
            'database': {'host': row['db_host'], 'dns': row.get('dns'), 'port': args.port,
                         'schema': row[schema_key], 'table': args.table,
                         'instance_id': row.get('instance_id'), 'record_id': row.get('id')},
            'coverage': dict(coverage, matched=1), 'ddl': ddl.strip()}


def positive_int(value):
    number = int(value)
    if number <= 0:
        raise argparse.ArgumentTypeError('must be a positive integer')
    return number


def parse_args(argv):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--site', choices=('live', 'online'), required=True)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument('--host', help='Exact deployed host/IP; aliases require external evidence')
    source.add_argument('--deployment', metavar='FILE|-', help='JSON from read_deployed_database.py; - reads stdin')
    parser.add_argument('--port', type=positive_int)
    parser.add_argument('--schema', help='Optional only when code/configuration leaves schema unknown')
    parser.add_argument('--table', required=True)
    parser.add_argument('--instance-id', type=positive_int, help='Online list selector, not the DDL record ID')
    parser.add_argument('--page-size', type=positive_int, default=1000)
    parser.add_argument('--max-pages', type=positive_int, default=100)
    args = parser.parse_args(argv)
    if not args.table.strip() or args.schema == '' or (args.host is not None and not args.host.strip()):
        parser.error('host/table and any supplied schema must be nonempty')
    if args.page_size > 1000 or (args.port is not None and args.port > 65535):
        parser.error('page size must be <= 1000 and port must be <= 65535')
    if (args.host is not None and args.port is None) or (args.deployment is not None and args.port is not None):
        parser.error('--host requires --port; --deployment supplies its own ports')
    if args.instance_id is not None and (args.site != 'online' or (args.host is not None and not args.schema)):
        parser.error('--instance-id requires online and a known schema')
    return args


def load_deployment(args):
    """Accept only the documented, non-secret evidence fields before authentication."""
    def fail():
        raise QueryError('Invalid deployment evidence or environment/selector mismatch', {})

    def text(value):
        if not isinstance(value, str) or not value.strip() or any(ord(c) < 32 for c in value):
            fail()
        return value

    def number(value, minimum=1):
        if type(value) is not int or value < minimum:
            fail()
        return value

    try:
        raw = sys.stdin.read() if args.deployment == '-' else Path(args.deployment).read_text()
        data = json.loads(raw)
        if not isinstance(data, dict) or data.get('site') != args.site:
            fail()
        service, keys = data['service'], data['key_paths']
        evidence = {'site': args.site,
                    'service': {'gid': number(service['gid']), 'name': text(service['name'])},
                    'config_file': text(data['config_file']),
                    'key_paths': {'connections': [text(x) for x in keys['connections']],
                                  'host': text(keys['host']), 'port': text(keys['port']),
                                  'schema': text(keys['schema']) if keys.get('schema') is not None else None},
                    'targets': []}
        if not isinstance(keys['connections'], list) or not keys['connections'] or not isinstance(data['targets'], list):
            fail()
        seen = set()
        for item in data['targets']:
            host, port = text(item['host']), number(item['port'])
            if port > 65535 or any(c.isspace() or c in ':/@?\\#%' for c in host) or not host.rstrip('.'):
                fail()
            schema = text(item['schema']) if item.get('schema') is not None else None
            if args.schema is not None and schema is not None and args.schema != schema:
                fail()
            processes = [{'sid': number(p['sid']), 'name': text(p['name']),
                          'version': number(p['version']), 'revision': number(p['revision'], 0)}
                         for p in item['processes']]
            identity = (normalized_host(host), port, schema)
            if identity in seen or not isinstance(item['processes'], list) or not processes:
                fail()
            if len({p['sid'] for p in processes}) != len(processes):
                fail()
            seen.add(identity)
            evidence['targets'].append({'host': host, 'port': port, 'schema': schema, 'processes': processes})
        if not evidence['targets']:
            fail()
        if args.instance_id is not None:
            instances = {(normalized_host(x['host']), x['port']) for x in evidence['targets']}
            if len(instances) != 1 or any(not (x['schema'] or args.schema) for x in evidence['targets']):
                fail()
        return evidence
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        fail()


def main(argv=None):
    args = parse_args(argv)
    deployment, results = None, []
    try:
        if args.deployment is not None:
            deployment = load_deployment(args)
        token, auth = resolve_session(args.site)
        env = dict(os.environ, CLOUDDBA_X_TOKEN=token, CLOUDDBA_AUTHORIZATION=auth)

        def request(command, stdin=None):
            try:
                result = subprocess.run(['bash', str(HERE / 'clouddba.sh'), '--site', args.site, *command],
                                        input=stdin, capture_output=True, text=True, env=env, timeout=40)
            except (OSError, subprocess.TimeoutExpired) as exc:
                raise SessionError('CloudDBA script failed to start or timed out') from exc
            if result.returncode:
                raise SessionError('CloudDBA script exited with status ' + str(result.returncode)
                                   + ': ' + result.stderr[:500].strip())
            return result.stdout

        if deployment is None:
            result = query(args, request)
        else:
            for target in deployment['targets']:
                job = argparse.Namespace(**dict(vars(args), host=target['host'], port=target['port'],
                                                schema=target['schema'] or args.schema))
                item = query(job, request)
                item['processes'] = target['processes']
                results.append(item)
            result = {'site': args.site, 'deployment': deployment, 'results': results, 'complete': True}
    except (QueryError, SessionError, KeychainUnlockRequired) as exc:
        error = {'error': str(exc), 'complete': False}
        if isinstance(exc, QueryError):
            error['coverage'] = exc.coverage
        if deployment is not None:
            error.update(deployment=deployment, results=results, pending_targets=len(deployment['targets']) - len(results))
        print(json.dumps(error, ensure_ascii=False), file=sys.stderr)
        return 2
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())

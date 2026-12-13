"""Offline tests for aigo_gotrue.py against a local fake GoTrue admin API."""
import contextlib
import io
import json
import os
import stat
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import jwt
import aigo_gotrue as g

HASH_A = '$2a$10$abcdefghijklmnopqrstuuSECRETHASHAAAAAAAAAAAAAAAAAAAAAA'
HASH_B = '$2a$10$abcdefghijklmnopqrstuuSECRETHASHBBBBBBBBBBBBBBBBBBBBBB'
ID_A = '11111111-1111-4111-8111-111111111111'
ID_B = '22222222-2222-4222-8222-222222222222'
ID_C = '33333333-3333-4333-8333-333333333333'


class FakeGoTrue:
    """Records POST /admin/users bodies; GET /admin/users lists `existing` emails."""

    def __init__(self, existing=(), race_exists=(), echo_hash_in_error_code=False, drop_post_after=None):
        self.existing = list(existing)
        self.echo = echo_hash_in_error_code
        self.drop_post_after = drop_post_after
        self.pages = []
        self.race_exists = set(race_exists)
        self.posts = []
        self.auth_headers = []
        fake = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def _send(self, status, data):
                raw = json.dumps(data).encode()
                self.send_response(status)
                self.send_header('Content-Type', 'application/json')
                self.send_header('Content-Length', str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)

            def do_GET(self):
                fake.auth_headers.append(self.headers.get('Authorization'))
                parts = urlsplit(self.path)
                if parts.path == '/admin/users':
                    q = parse_qs(parts.query)
                    page, per_page = int(q['page'][0]), int(q['per_page'][0])
                    fake.pages.append(page)
                    chunk = fake.existing[(page - 1) * per_page:page * per_page]
                    self._send(200, {'aud': 'authenticated',
                                     'users': [{'id': 'x', 'email': e} for e in chunk]})
                else:
                    self._send(404, {})

            def do_POST(self):
                fake.auth_headers.append(self.headers.get('Authorization'))
                body = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
                fake.posts.append(body)
                if fake.drop_post_after is not None and len(fake.posts) > fake.drop_post_after:
                    self.close_connection = True
                    self.connection.shutdown(2)
                    return
                if fake.echo:
                    self._send(500, {'code': 500, 'error_code': body.get('password_hash', ''), 'msg': 'x'})
                elif body['email'] in fake.race_exists:
                    self._send(422, {'code': 422, 'error_code': 'email_exists', 'msg': body['email']})
                else:
                    self._send(200, {'id': body['id'], 'email': body['email']})

        self.server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        self.url = f'http://127.0.0.1:{self.server.server_address[1]}'
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def close(self):
        self.server.shutdown()
        self.server.server_close()


def rows():
    return [
        {'id': ID_A, 'email': 'a@example.com', 'encrypted_password': HASH_A,
         'email_confirmed_at': '2026-01-01T00:00:00Z', 'raw_user_meta_data': {'name': 'A'}},
        {'id': ID_B, 'email': 'B@example.com', 'encrypted_password': HASH_B,
         'email_confirmed_at': '2026-01-01T00:00:00Z'},
        {'id': ID_C, 'email': 'c@example.com', 'encrypted_password': None, 'email_confirmed_at': None},
    ]


class GoTrueTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.keyfile = Path(self.tmp.name) / 'jwt_keys.json'
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(g.main(['keygen', '--out', str(self.keyfile)]), 0)
        self.keygen_out = out.getvalue()

    def run_import(self, fake, data, suffix='.json'):
        users = Path(self.tmp.name) / f'users{suffix}'
        users.write_text(data if isinstance(data, str) else json.dumps(data), encoding='utf-8')
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = g.main(['import', '--gotrue-url', fake.url, '--keys', str(self.keyfile),
                           '--users', str(users)])
        return code, out.getvalue() + err.getvalue()

    @unittest.skipIf(os.name == 'nt', 'posix only')
    def test_keygen_file_is_600_and_key_not_printed(self):
        self.assertEqual(stat.S_IMODE(os.stat(self.keyfile).st_mode), 0o600)
        keys = json.loads(self.keyfile.read_text())
        self.assertEqual(len(keys), 1)
        jwk = keys[0]
        self.assertEqual((jwk['kty'], jwk['crv'], jwk['alg']), ('EC', 'P-256', 'ES256'))
        self.assertIn('sign', jwk['key_ops'])
        self.assertNotIn(jwk['d'], self.keygen_out)
        self.assertNotIn(jwk['x'], self.keygen_out)

    def test_keygen_refuses_existing_file(self):
        before = self.keyfile.read_bytes()
        err = io.StringIO()
        with contextlib.redirect_stderr(err), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(g.main(['keygen', '--out', str(self.keyfile)]), 2)
        self.assertEqual(self.keyfile.read_bytes(), before)

    def test_import_sends_id_email_password_hash_with_service_role_token(self):
        fake = FakeGoTrue()
        self.addCleanup(fake.close)
        code, output = self.run_import(fake, rows())
        self.assertEqual(code, 0)
        self.assertEqual(len(fake.posts), 3)
        a, b, c = fake.posts
        self.assertEqual((a['id'], a['email'], a['password_hash']), (ID_A, 'a@example.com', HASH_A))
        self.assertEqual((b['id'], b['email'], b['password_hash']), (ID_B, 'B@example.com', HASH_B))
        self.assertTrue(a['email_confirm'])
        self.assertEqual(a['user_metadata'], {'name': 'A'})
        self.assertNotIn('password_hash', c)
        self.assertFalse(c['email_confirm'])
        self.assertIn('建立 3、跳過 0、失敗 0', output)
        # token 用 keygen 的公鑰驗得過，role=service_role、短效
        jwk = json.loads(self.keyfile.read_text())[0]
        token = fake.auth_headers[0].removeprefix('Bearer ')
        claims = jwt.decode(token, jwt.PyJWK(jwk, algorithm='ES256').key, algorithms=['ES256'])
        self.assertEqual(claims['role'], 'service_role')
        self.assertLessEqual(claims['exp'] - claims['iat'], 300)
        self.assertEqual(jwt.get_unverified_header(token)['kid'], jwk['kid'])

    def test_import_skips_existing_email(self):
        fake = FakeGoTrue(existing=['b@example.com'], race_exists=['c@example.com'])
        self.addCleanup(fake.close)
        code, output = self.run_import(fake, rows())
        self.assertEqual(code, 0)
        self.assertNotIn('B@example.com', [p['email'] for p in fake.posts])
        self.assertIn('建立 1、跳過 2、失敗 0', output)

    def test_output_has_no_hash_token_or_email(self):
        fake = FakeGoTrue(race_exists=['c@example.com'])
        self.addCleanup(fake.close)
        data = rows() + [{'id': '', 'email': 'broken@example.com', 'encrypted_password': HASH_A}]
        code, output = self.run_import(fake, data)
        self.assertEqual(code, 1)
        self.assertIn('建立 2、跳過 1、失敗 1', output)
        token = fake.auth_headers[0].removeprefix('Bearer ')
        jwk = json.loads(self.keyfile.read_text())[0]
        for secret in (HASH_A, HASH_B, '$2a$', token, jwk['d'], 'example.com'):
            self.assertNotIn(secret, output)

    def test_server_echoed_error_code_is_not_printed(self):
        fake = FakeGoTrue(echo_hash_in_error_code=True)
        self.addCleanup(fake.close)
        code, output = self.run_import(fake, rows()[:2])
        self.assertEqual(code, 1)
        self.assertIn('建立 0、跳過 0、失敗 2', output)
        self.assertNotIn('$2a$', output)

    def test_transport_error_still_prints_counts(self):
        fake = FakeGoTrue(drop_post_after=1)
        self.addCleanup(fake.close)
        code, output = self.run_import(fake, rows())
        self.assertEqual(code, 1)
        self.assertIn('中斷', output)
        self.assertIn('建立 1、跳過 0、失敗 1', output)

    def test_existing_emails_are_paged(self):
        fake = FakeGoTrue(existing=['a@example.com', 'x@example.com', 'b@example.com'])
        self.addCleanup(fake.close)
        with patch.object(g, 'ADMIN_PAGE_SIZE', 2):
            code, output = self.run_import(fake, rows())
        self.assertEqual(code, 0)
        self.assertEqual(fake.pages, [1, 2])
        self.assertIn('建立 1、跳過 2、失敗 0', output)

    def test_import_reads_csv_export(self):
        fake = FakeGoTrue()
        self.addCleanup(fake.close)
        csv_text = ('\ufeffid,email,encrypted_password,email_confirmed_at,raw_user_meta_data\n'
                    f'{ID_A},a@example.com,{HASH_A},2026-01-01 00:00:00+00,"{{""name"": ""A""}}"\n'
                    f'{ID_C},c@example.com,,,\n')
        code, output = self.run_import(fake, csv_text, suffix='.csv')
        self.assertEqual(code, 0)
        a, c = fake.posts
        self.assertEqual((a['id'], a['password_hash'], a['user_metadata']), (ID_A, HASH_A, {'name': 'A'}))
        self.assertNotIn('password_hash', c)
        self.assertFalse(c['email_confirm'])

    def test_rejects_plain_http_to_remote_host(self):
        jwk = g.load_signing_jwk(self.keyfile)
        with self.assertRaises(ValueError):
            g.import_users('http://gotrue.example.com', jwk, rows(), out=io.StringIO())


if __name__ == '__main__':
    unittest.main()

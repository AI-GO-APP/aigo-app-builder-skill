"""平台世代閘門（aigo_platform.py）與它在 aigo_auth／aigo_cli_check 的接點。全部離線：探針用假的 fetcher 或本機伺服器。"""
import json
import os
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import aigo_auth as a  # noqa: E402
import aigo_cli_check as cli  # noqa: E402
import aigo_platform as p  # noqa: E402
import httpx  # noqa: E402

V1_URL = 'https://acme.ai-go.app'
V2_URL = 'https://acme.example-v2.test'
V1_REPLY = (404, '{"detail":"Not Found"}')
V2_REPLY = (200, '{"mode":"cloud_saas","exposes_cluster_admin":false,"password_recovery_enabled":true,"base_domain":"example-v2.test"}')


def fetcher(reply, calls=None):
    def _fetch(url):
        if calls is not None:
            calls.append(url)
        if isinstance(reply, Exception):
            raise reply
        return reply
    return _fetch


def no_network(url):
    raise AssertionError(f'不該連線：{url}')


class StoreCase(unittest.TestCase):
    """每個測試一份獨立的紀錄檔，並清掉行程內的 unknown 暫存。"""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.store = Path(self.tmp.name) / 'tenants.json'
        patcher = patch.object(p, 'STORE_FILE', self.store)
        patcher.start()
        self.addCleanup(patcher.stop)
        p._UNKNOWN_MEMO.clear()
        self.addCleanup(p._UNKNOWN_MEMO.clear)


class ClassifyTests(unittest.TestCase):
    def test_v2_is_200_json_with_mode(self):
        r = p.classify(*V2_REPLY)
        self.assertEqual((r['generation'], r['mode'], r['password_recovery_enabled']), ('v2', 'cloud_saas', True))

    def test_v2_accepts_modes_added_later(self):
        self.assertEqual(p.classify(200, '{"mode":"some_new_mode"}')['generation'], 'v2')

    def test_v1_is_fastapi_404(self):
        self.assertEqual(p.classify(*V1_REPLY)['generation'], 'v1')

    def test_everything_else_is_unknown(self):
        cases = [
            (404, '{"type":"https://aigo.dev/problems/not-found","title":"Not Found","status":404,"detail":"Not Found"}'),
            (401, '{"error":"請先登入"}'),
            (200, '<!doctype html><html></html>'),
            (200, '{"exists":true}'),
            (200, '{"mode":""}'),
            (404, '<html>404</html>'),
            (502, ''),
            (404, '{"detail":"App 不存在"}'),
        ]
        for status, body in cases:
            with self.subTest(status=status, body=body[:30]):
                self.assertEqual(p.classify(status, body)['generation'], 'unknown')

    def test_only_https_non_local_urls_are_tenants(self):
        self.assertTrue(p.is_tenant_url('https://acme.ai-go.app'))
        for url in ('http://acme.ai-go.app', 'http://127.0.0.1:8080', 'https://localhost:8443', 'https://127.0.0.1', '', 'acme'):
            with self.subTest(url=url):
                self.assertFalse(p.is_tenant_url(url))

    def test_tenant_key_drops_path_and_case(self):
        self.assertEqual(p.tenant_key('HTTPS://Acme.AI-GO.app/login?x=1'), 'https://acme.ai-go.app')
        self.assertEqual(p.tenant_key('https://acme.test:8443/'), 'https://acme.test:8443')
        with self.assertRaises(ValueError):
            p.tenant_key('acme')


class CheckTests(StoreCase):
    def test_v1_is_recorded_and_reused_within_ttl(self):
        calls = []
        self.assertEqual(p.check(V1_URL, fetcher=fetcher(V1_REPLY, calls), now=1000)['generation'], 'v1')
        self.assertEqual(len(calls), 1)
        again = p.check(V1_URL, fetcher=no_network, now=1000 + p.V1_TTL_SECONDS - 1)
        self.assertEqual((again['generation'], again['from_store']), ('v1', True))

    def test_v1_is_probed_again_after_ttl_and_catches_takeover(self):
        p.check(V1_URL, fetcher=fetcher(V1_REPLY), now=1000)
        later = p.check(V1_URL, fetcher=fetcher(V2_REPLY), now=1000 + p.V1_TTL_SECONDS + 1)
        self.assertEqual(later['generation'], 'v2')
        self.assertEqual(p.get_record(V1_URL)['mode'], 'cloud_saas')

    def test_v2_record_never_goes_to_network(self):
        p.check(V2_URL, fetcher=fetcher(V2_REPLY), now=1000)
        years_later = p.check(V2_URL, fetcher=no_network, now=1000 + 10 ** 9)
        self.assertEqual(years_later['generation'], 'v2')

    def test_unknown_is_not_stored_and_probed_once_per_process(self):
        calls = []
        self.assertEqual(p.check(V1_URL, fetcher=fetcher(TimeoutError('slow'), calls))['generation'], 'unknown')
        self.assertEqual(p.check(V1_URL, fetcher=fetcher(V2_REPLY, calls))['generation'], 'unknown')
        self.assertEqual(len(calls), 1)
        self.assertFalse(self.store.exists())

    def test_stale_v1_survives_a_failed_probe_without_refreshing(self):
        p.check(V1_URL, fetcher=fetcher(V1_REPLY), now=1000)
        later = p.check(V1_URL, fetcher=fetcher(OSError('down')), now=1000 + p.V1_TTL_SECONDS + 1)
        self.assertEqual((later['generation'], later['stale']), ('v1', True))
        self.assertEqual(p.get_record(V1_URL)['checked_at'], 1000)

    def test_forced_probe_failure_does_not_unblock_a_v2_tenant(self):
        p.check(V2_URL, fetcher=fetcher(V2_REPLY), now=1000)
        self.assertEqual(p.check(V2_URL, force=True, fetcher=fetcher(OSError('down')))['generation'], 'v2')

    def test_forced_probe_can_correct_a_probe_sourced_record(self):
        p.check(V2_URL, fetcher=fetcher(V2_REPLY), now=1000)
        self.assertEqual(p.check(V2_URL, force=True, fetcher=fetcher(V1_REPLY))['generation'], 'v1')

    def test_non_tenant_urls_are_skipped_entirely(self):
        r = p.check('http://127.0.0.1:8080', fetcher=no_network)
        self.assertEqual((r['generation'], r['skipped']), ('unknown', True))
        self.assertFalse(self.store.exists())

    def test_corrupt_store_is_treated_as_empty(self):
        self.store.write_text('{not json', encoding='utf-8')
        self.assertEqual(p.check(V1_URL, fetcher=fetcher(V1_REPLY))['generation'], 'v1')
        self.assertEqual(json.loads(self.store.read_text(encoding='utf-8'))['tenants'][V1_URL]['generation'], 'v1')

    def test_ensure_v1_raises_handoff_as_runtime_error(self):
        with self.assertRaises(RuntimeError) as ctx:
            p.ensure_v1(V2_URL, fetcher=fetcher(V2_REPLY))
        self.assertIsInstance(ctx.exception, p.PlatformMovedError)
        text = str(ctx.exception)
        self.assertIn(p.HANDOFF_DOC, text)
        self.assertIn('線上託管', text)
        self.assertEqual(p.ensure_v1(V1_URL, fetcher=fetcher(V1_REPLY))['generation'], 'v1')
        p._UNKNOWN_MEMO.clear()
        self.assertEqual(p.ensure_v1('https://other.ai-go.app', fetcher=fetcher(OSError('down')))['generation'], 'unknown')


class MovedTests(StoreCase):
    def test_moved_needs_a_target_that_probes_as_v2(self):
        with self.assertRaises(ValueError):
            p.declare_moved(V1_URL, 'https://still-v1.ai-go.app', fetcher=fetcher(V1_REPLY))
        with self.assertRaises(ValueError):
            p.declare_moved(V1_URL, 'http://127.0.0.1:8080', fetcher=no_network)
        self.assertFalse(self.store.exists())

    def test_moved_blocks_the_old_url_and_survives_forced_probe(self):
        rec = p.declare_moved(V1_URL, V2_URL + '/console', fetcher=fetcher(V2_REPLY), now=1000)
        self.assertEqual((rec['generation'], rec['source'], rec['v2_url']), ('v2', 'user', V2_URL))
        self.assertEqual(p.get_record(V2_URL)['source'], 'probe')
        # 舊網址仍然回 v1：強制重探也不能把使用者告知的搬遷蓋掉
        self.assertEqual(p.check(V1_URL, force=True, fetcher=fetcher(V1_REPLY))['generation'], 'v2')
        with self.assertRaises(p.PlatformMovedError) as ctx:
            p.ensure_v1(V1_URL, fetcher=no_network)
        self.assertIn(V2_URL, str(ctx.exception))

    def test_forget_restores_probing(self):
        p.declare_moved(V1_URL, V2_URL, fetcher=fetcher(V2_REPLY))
        self.assertTrue(p.forget(V1_URL))
        self.assertFalse(p.forget(V1_URL))
        self.assertEqual(p.check(V1_URL, fetcher=fetcher(V1_REPLY))['generation'], 'v1')


class ProbeOverHttpTests(unittest.TestCase):
    """真的走一次 urllib：確認 4xx 的 body 讀得到、連不上不丟例外。"""

    def serve(self, status, body, content_type='application/json'):
        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                self.send_response(status if self.path == p.PROBE_PATH else 500)
                self.send_header('Content-Type', content_type)
                self.end_headers()
                self.wfile.write(body.encode())

            def log_message(self, *args):
                pass

        server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        return f'http://127.0.0.1:{server.server_address[1]}'

    def test_reads_v1_and_v2_shapes(self):
        self.assertEqual(p.probe(self.serve(*V1_REPLY))['generation'], 'v1')
        self.assertEqual(p.probe(self.serve(*V2_REPLY))['mode'], 'cloud_saas')
        self.assertEqual(p.probe(self.serve(200, '<html></html>', 'text/html'))['generation'], 'unknown')

    def test_connection_refused_is_unknown(self):
        self.assertEqual(p.probe('http://127.0.0.1:1')['generation'], 'unknown')


class AuthIntegrationTests(StoreCase):
    def setUp(self):
        super().setUp()
        for target, value in ((a, 'load_env_file'), (a, '_save_token_cache')):
            patcher = patch.object(target, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        env = patch.dict(os.environ, {'AIGO_EMAIL': 'dev@example.test', 'AIGO_PASSWORD': 'pw'})
        env.start()
        self.addCleanup(env.stop)

    def get_token(self, url, replies, login):
        calls = []
        replies = list(replies)

        def fake_fetch(u, timeout=p.PROBE_TIMEOUT):
            calls.append(u)
            return replies.pop(0)

        with patch.object(a, 'resolve_base_url', return_value=url), patch.object(a, '_load_token_cache', return_value={}), \
                patch.object(p, 'fetch', fake_fetch), patch.object(a, 'login', login):
            return a.get_token('.'), calls

    def test_v2_tenant_stops_before_login_even_with_a_cached_token(self):
        def login(*args):
            raise AssertionError('不該登入')

        cached = {'access_token': 'still-valid', 'expires_at': 9e12, 'base_url': V2_URL}
        with patch.object(a, 'resolve_base_url', return_value=V2_URL), patch.object(a, '_load_token_cache', return_value=cached), \
                patch.object(p, 'fetch', lambda u, timeout=0: V2_REPLY), patch.object(a, 'login', login):
            with self.assertRaises(p.PlatformMovedError):
                a.get_token('.')

    def test_v1_tenant_logs_in_as_before(self):
        token, calls = self.get_token(V1_URL, [V1_REPLY], lambda *args: {'access_token': 'tok', 'expires_in': 3600})
        self.assertEqual(token, 'tok')
        self.assertEqual(calls, [V1_URL + p.PROBE_PATH])

    def test_login_failure_reprobes_and_reports_takeover_instead_of_401(self):
        def login(base_url, email, password):
            request = httpx.Request('POST', base_url)
            raise httpx.HTTPStatusError('401', request=request, response=httpx.Response(401, request=request))

        # 第一次探測還是 v1（紀錄有效期內被接手），登入失敗後重探才看到 v2
        with self.assertRaises(p.PlatformMovedError):
            self.get_token(V1_URL, [V1_REPLY, V2_REPLY], login)

    def test_login_failure_on_a_real_v1_tenant_still_raises_the_http_error(self):
        def login(base_url, email, password):
            request = httpx.Request('POST', base_url)
            raise httpx.HTTPStatusError('401', request=request, response=httpx.Response(401, request=request))

        with self.assertRaises(httpx.HTTPStatusError):
            self.get_token(V1_URL, [V1_REPLY, V1_REPLY], login)

    def test_run_refuses_to_launch_the_v1_cli_against_a_v2_tenant(self):
        p.check(V2_URL, fetcher=fetcher(V2_REPLY))
        app = a.AppRef(alias='site', id='x', kind='hosted', base_url=V2_URL, workspace=self.tmp.name)
        with patch.object(a.subprocess, 'call') as call, self.assertRaises(p.PlatformMovedError):
            a.run_with_app(app, ['aigo', 'hosted', 'list'])
        call.assert_not_called()


class CliGenerationTests(unittest.TestCase):
    def test_v2_binary_is_reported_before_the_version_check(self):
        r = cli.evaluate(local='0.1.0', latest='0.15.0', found=True, generation='v2')
        self.assertEqual(r['status'], 'wrong_generation')
        self.assertTrue(r['browser_login_blocked'])
        self.assertIn('AIGO_V1_CLI', r['message'])
        self.assertNotIn('低於', r['message'])

    def test_default_and_unknown_generation_keep_the_old_behaviour(self):
        self.assertEqual(cli.evaluate(local='0.15.0', latest='0.15.0', found=True)['status'], 'ok')
        self.assertEqual(cli.evaluate(local='0.4.0', latest=None, found=True, generation='unknown')['status'], 'incompatible')

    def test_generation_is_decided_by_subcommands_not_version(self):
        def runs(ok_args):
            return lambda path, *args: args in ok_args

        with patch.object(cli, '_runs_ok', runs({('hosted', '--help')})):
            self.assertEqual(cli.cli_generation('aigo'), 'v1')
        with patch.object(cli, '_runs_ok', runs({('skills', 'list')})):
            self.assertEqual(cli.cli_generation('aigo'), 'v2')
        with patch.object(cli, '_runs_ok', runs(set())):
            self.assertEqual(cli.cli_generation('aigo'), 'unknown')

    def test_explicit_v1_cli_path_wins_over_path(self):
        with tempfile.TemporaryDirectory() as d:
            binary = Path(d) / 'aigo'
            binary.write_text('', encoding='utf-8')
            with patch.dict(os.environ, {'AIGO_V1_CLI': str(binary)}), patch.object(cli.shutil, 'which', return_value='/usr/bin/aigo'):
                self.assertEqual(cli.find_cli(), str(binary))


if __name__ == '__main__':
    unittest.main()

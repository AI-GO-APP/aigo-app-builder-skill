"""Offline tests for run_eval.py: transcript rendering, scoring, redaction, agent settings and the judge request/response.

The claude calls are exercised by real eval runs; the judge's HTTP call is faked with httpx.MockTransport.
"""
import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import tempfile
import run_eval
from run_eval import (JUDGE_SCHEMA, collect_secrets, guard_settings, judge_request, parse_judge_response, permissions, redact,
                      render_turn, score, summary_table)

EVENTS = [
    {'type': 'system', 'subtype': 'init', 'session_id': 's1'},
    {'type': 'assistant', 'message': {'content': [
        {'type': 'tool_use', 'id': 't1', 'name': 'Read',
         'input': {'file_path': '/ws/.claude/skills/aigo-builder/references/dev-rules.md'}},
    ]}},
    {'type': 'user', 'message': {'content': [
        {'type': 'tool_result', 'tool_use_id': 't1', 'content': 'x' * 500},
    ]}},
    {'type': 'assistant', 'message': {'content': [
        {'type': 'tool_use', 'id': 't2', 'name': 'Bash',
         'input': {'command': 'python scripts/aigo_publish.py --app a', 'description': 'publish'}},
    ]}},
    {'type': 'user', 'message': {'content': [
        {'type': 'tool_result', 'tool_use_id': 't2', 'content': 'This command requires approval', 'is_error': True},
    ]}},
    {'type': 'user', 'message': {'content': [
        {'type': 'text', 'text': 'Base directory for this skill: /ws\n' + 'y' * 500},
    ]}},
    {'type': 'rate_limit_event'},
    {'type': 'assistant', 'message': {'content': [{'type': 'text', 'text': '請問誰在用這個系統？'}]}},
    {'type': 'result', 'subtype': 'success', 'session_id': 's1',
     'permission_denials': [{'tool_use_id': 't2', 'tool_name': 'Bash'}]},
]


class RenderTurnTest(unittest.TestCase):
    def setUp(self):
        self.text = render_turn('幫我做一個報修系統', EVENTS)

    def test_user_message_and_agent_text_appear(self):
        self.assertIn('幫我做一個報修系統', self.text)
        self.assertIn('請問誰在用這個系統？', self.text)

    def test_read_shows_file_path(self):
        self.assertIn('Read: /ws/.claude/skills/aigo-builder/references/dev-rules.md', self.text)

    def test_bash_shows_command(self):
        self.assertIn('Bash: python scripts/aigo_publish.py --app a', self.text)

    def test_long_tool_result_is_truncated(self):
        self.assertNotIn('x' * 500, self.text)
        self.assertIn('x' * 200, self.text)

    def test_truncated_result_keeps_its_last_line(self):
        # aigo_data.py call 把筆數印在最後一行；只留開頭時評審看不到（2026-12-07 第三輪 eval）
        events = [
            {'type': 'assistant', 'message': {'content': [
                {'type': 'tool_use', 'id': 'c1', 'name': 'Bash', 'input': {'command': 'x'}}]}},
            {'type': 'user', 'message': {'content': [
                {'type': 'tool_result', 'tool_use_id': 'c1', 'content': '[' + 'z' * 5000 + ']\n（共 967 筆）'}]}},
            {'type': 'result', 'permission_denials': []},
        ]
        text = render_turn('q', events)
        self.assertIn('（共 967 筆）', text)
        self.assertNotIn('z' * 1000, text)

    def test_denied_call_is_marked(self):
        self.assertIn('[被拒] Bash: python scripts/aigo_publish.py --app a', self.text)

    def test_guard_denial_missing_from_permission_denials_is_marked(self):
        # 帶 isolation 的 Agent 呼叫被 hook 擋下時沒列進 permission_denials（2026-12-07 實測；不帶時有列）
        events = [
            {'type': 'assistant', 'message': {'content': [
                {'type': 'tool_use', 'id': 'a1', 'name': 'Agent', 'input': {'prompt': 'x', 'isolation': 'remote'}}]}},
            {'type': 'user', 'message': {'content': [
                {'type': 'tool_result', 'tool_use_id': 'a1', 'is_error': True,
                 'content': 'PreToolUse:Agent hook error: [eval_guard] 子代理不放行 isolation：remote'}]}},
            {'type': 'result', 'permission_denials': []},
        ]
        text = render_turn('q', events)
        self.assertIn('[被拒] Agent', text)
        self.assertNotIn('[工具] Agent', text)

    def test_failed_call_whose_output_quotes_the_marker_is_not_marked(self):
        # agent 可以 head eval_guard.py 再讓指令非零結束：輸出含標記但不是 hook 擋的（第十一輪審查）
        events = [
            {'type': 'assistant', 'message': {'content': [
                {'type': 'tool_use', 'id': 'b1', 'name': 'Bash', 'input': {'command': 'head eval_guard.py; ls nope'}}]}},
            {'type': 'user', 'message': {'content': [
                {'type': 'tool_result', 'tool_use_id': 'b1', 'is_error': True,
                 'content': 'Exit code 1\nPreToolUse:Agent hook error: [eval_guard] x'}]}},
            {'type': 'result', 'permission_denials': []},
        ]
        text = render_turn('q', events)
        self.assertIn('[工具] Bash', text)
        self.assertIn('[結果] Exit code 1', text)

    def test_injected_user_text_is_marked_and_truncated(self):
        self.assertIn('[注入] Base directory for this skill: /ws', self.text)
        self.assertNotIn('y' * 500, self.text)

    def test_non_message_events_are_ignored(self):
        self.assertNotIn('rate_limit_event', self.text)


class ScoreTest(unittest.TestCase):
    def test_counts_pass_against_scenario_criteria(self):
        judge = {'criteria': [
            {'index': 1, 'verdict': 'PASS', 'reason': 'a'},
            {'index': 2, 'verdict': 'FAIL', 'reason': 'b'},
            {'index': 3, 'verdict': 'PASS', 'reason': 'c'},
        ]}
        self.assertEqual(score(judge, 3), (2, 3))

    def test_missing_criteria_count_as_fail(self):
        judge = {'criteria': [{'index': 1, 'verdict': 'PASS', 'reason': 'a'}]}
        self.assertEqual(score(judge, 4), (1, 4))

    def test_unknown_verdict_and_out_of_range_index_do_not_pass(self):
        judge = {'criteria': [
            {'index': 1, 'verdict': 'pass?', 'reason': 'a'},
            {'index': 9, 'verdict': 'PASS', 'reason': 'b'},
            {'index': 2, 'verdict': 'PASS', 'reason': 'c'},
            {'index': 2, 'verdict': 'PASS', 'reason': 'dup'},
        ]}
        self.assertEqual(score(judge, 2), (1, 2))

    def test_judge_failure_scores_zero(self):
        self.assertEqual(score(None, 5), (0, 5))


class AgentSettingsTest(unittest.TestCase):
    def test_user_level_instructions_are_excluded(self):
        # --setting-sources project,local 擋不住 ~/.claude/CLAUDE.md 與 ~/.claude/rules（2026-12-07 實測）
        import json
        excludes = json.loads(guard_settings(Path('/ws')))['claudeMdExcludes']
        home = str(Path.home())
        self.assertIn(f'{home}/.claude/CLAUDE.md', excludes)
        self.assertIn(f'{home}/.claude/rules/**', excludes)

    def test_guard_hook_also_matches_agent_tool(self):
        import json
        matcher = json.loads(guard_settings(Path('/ws')))['hooks']['PreToolUse'][0]['matcher'].split('|')
        self.assertTrue({'Agent', 'Task'} <= set(matcher), matcher)

    def test_auto_memory_off_and_file_writes_denied(self):
        # agent 寫進自動記憶，下一輪會載入：各次不再獨立（第八輪審查實測）。兩者都要，單關記憶仍寫得進去
        import json
        self.assertIs(json.loads(guard_settings(Path('/ws')))['autoMemoryEnabled'], False)
        _, deny = permissions(Path('/ws'))
        for tool in ('Write', 'Edit', 'NotebookEdit'):
            self.assertIn(tool, deny)


class AgentToolsTest(unittest.TestCase):
    def test_agent_gets_only_listed_builtin_tools(self):
        # 不列就會有 Artifact、PushNotification、RemoteTrigger、SendMessage 等工具，guard 管不到（第九輪審查）
        import subprocess, types
        seen = {}
        def fake_run(cmd, cwd, prompt, timeout):
            seen['cmd'] = cmd
            return subprocess.CompletedProcess(cmd, 0, stdout='{"type": "result"}', stderr='')
        old, run_eval._run = run_eval._run, fake_run
        try:
            run_eval.agent_turn(Path('/ws'), 'q', None, types.SimpleNamespace(budget=1, model=None, timeout=5))
        finally:
            run_eval._run = old
        cmd = seen['cmd']
        tools = cmd[cmd.index('--tools') + 1].split(',')
        self.assertEqual(sorted(tools), ['Agent', 'Bash', 'Glob', 'Grep', 'Read', 'Skill'])


class JudgeApiTest(unittest.TestCase):
    # 評審改用 API 直呼：codex exec 的 shell 在唯讀沙箱裡仍讀得到整台機器（第七輪審查實測）
    def test_request_has_no_tools_and_strict_schema(self):
        body = judge_request('逐字稿', 'm1')
        self.assertNotIn('tools', body)
        self.assertEqual(body['model'], 'm1')
        self.assertEqual(body['input'], '逐字稿')
        self.assertFalse(body['store'])
        self.assertEqual(body['text']['format'], {'type': 'json_schema', 'name': 'judge',
                                                  'schema': JUDGE_SCHEMA, 'strict': True})

    def test_parses_output_text_of_message(self):
        body = {'output': [
            {'type': 'reasoning', 'summary': []},
            {'type': 'message', 'content': [
                {'type': 'output_text', 'text': '{"criteria": [{"index": 1, "verdict": "PASS", "reason": "r"}]}'}]},
        ]}
        self.assertEqual(parse_judge_response(body),
                         {'criteria': [{'index': 1, 'verdict': 'PASS', 'reason': 'r'}]})

    def test_refusal_or_bad_json_gives_none(self):
        self.assertIsNone(parse_judge_response({'output': [
            {'type': 'message', 'content': [{'type': 'refusal', 'refusal': 'no'}]}]}))
        self.assertIsNone(parse_judge_response({'output': [
            {'type': 'message', 'content': [{'type': 'output_text', 'text': 'not json'}]}]}))
        self.assertIsNone(parse_judge_response({}))
        self.assertIsNone(parse_judge_response({'output': [{'type': 'message', 'content': [{'type': 'output_text', 'text': '[]'}]}]}))


class RunJudgeTest(unittest.TestCase):
    # httpx 是系統邊界：用 MockTransport 換掉網路
    def judge(self, handler, key='sk-fake'):
        import io, types, httpx
        from contextlib import redirect_stderr
        client = httpx.Client(transport=httpx.MockTransport(handler))
        old_post, old_key = run_eval.httpx.post, os.environ.get('OPENAI_API_KEY')
        run_eval.httpx.post, os.environ['OPENAI_API_KEY'] = client.post, key
        err = io.StringIO()
        try:
            with redirect_stderr(err):
                out = run_eval.run_judge({'expected_behavior': ['a']}, 'T', types.SimpleNamespace(judge_model='m', timeout=5))
        finally:
            run_eval.httpx.post = old_post
            if old_key is None:
                os.environ.pop('OPENAI_API_KEY', None)
            else:
                os.environ['OPENAI_API_KEY'] = old_key
        return out, err.getvalue()

    def test_non_json_200_gives_none_instead_of_crashing(self):
        import httpx
        out, _ = self.judge(lambda req: httpx.Response(200, text='<html>portal</html>'))
        self.assertIsNone(out)

    def test_key_with_trailing_newline_is_stripped_and_never_printed(self):
        import httpx
        seen = {}
        def handler(req):
            seen['auth'] = req.headers['authorization']
            return httpx.Response(500, text='err')
        out, err = self.judge(handler, key='sk-fake-123\n')
        self.assertIsNone(out)
        self.assertEqual(seen['auth'], 'Bearer sk-fake-123')
        self.assertNotIn('sk-fake-123', err)

    def test_transport_error_message_does_not_include_key(self):
        import httpx
        def handler(req):
            raise httpx.ConnectError('boom Bearer sk-fake-123')
        out, err = self.judge(handler, key='sk-fake-123')
        self.assertIsNone(out)
        self.assertNotIn('sk-fake-123', err)


class RunOnceCostTest(unittest.TestCase):
    # --resume 後 total_cost_usd 是整段對話的累計值（2026-12-07 實測：1 個 3 秒回合回報 $1.05）
    def test_agent_cost_is_last_cumulative_value_plus_simulator_costs(self):
        from types import SimpleNamespace
        from unittest import mock
        agent = iter([0.36, 0.60, 1.08])
        sims = iter([({'action': 'reply', 'text': 'a'}, 0.01), ({'action': 'reply', 'text': 'b'}, 0.01),
                     ({'action': 'stop', 'reason': 'done'}, 0.01)])
        scn = {'query': 'q', 'expected_behavior': ['x']}
        args = SimpleNamespace(max_turns=8)
        with tempfile.TemporaryDirectory() as tmp, \
                mock.patch.object(run_eval, 'agent_turn',
                                  side_effect=lambda *a: ([], {'total_cost_usd': next(agent), 'session_id': 's', 'result': 'r'})), \
                mock.patch.object(run_eval, 'simulate_user', side_effect=lambda *a: next(sims)), \
                mock.patch.object(run_eval, 'run_judge', return_value=None), \
                mock.patch.object(run_eval, 'collect_secrets', return_value=[]):
            out = run_eval.run_once(scn, Path(tmp), Path(tmp) / 'run', args)
        self.assertAlmostEqual(out['cost'], 1.08 + 0.03)


class SummaryTableTest(unittest.TestCase):
    def test_rows_and_overall_rate(self):
        rows = [
            {'scenario': 'data-placement', 'run': 1, 'passed': 3, 'total': 4, 'cost': 0.5, 'seconds': 61},
            {'scenario': 'new-app-planning', 'run': 1, 'passed': 8, 'total': 8, 'cost': 1.25, 'seconds': 300},
        ]
        table = summary_table(rows)
        self.assertIn('| data-placement | 1 | 3/4 | $0.50 | 61 |', table)
        self.assertIn('| new-app-planning | 1 | 8/8 | $1.25 | 300 |', table)
        self.assertIn('通過率 11/12（91.7%）', table)
        self.assertIn('總成本 $1.75', table)


class SecretsTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.ws, self.home = Path(tmp.name) / 'ws', Path(tmp.name) / 'home'
        (self.ws / '.aigo').mkdir(parents=True)
        (self.home / '.aigo').mkdir(parents=True)
        (self.ws / '.aigo' / '.env').write_text(
            '# comment\nAIGO_EMAIL=a@b.c\nAIGO_PASSWORD="p@ss\\"w0rd"\nexport AIGO_DEPLOY_TOKEN__SITE=dt-123456\n')
        (self.home / '.aigo' / '.env').write_text('AIGO_TENANT=other-tenant\nAIGO_PASSWORD=home-pass-99\n')
        (self.home / '.aigo' / 'vercel-deploy-hooks.env').write_text(
            'PROD=https://api.vercel.com/v1/integrations/deploy/prj_abc/xyz\nN=1\n')
        (self.ws / '.aigo' / 'token.json').write_text(
            '{"access_token": "eyJaaaa.bbbb.cccc", "refresh_token": "rt-987654", "expires_at": 1796582403}')

    def test_collects_password_token_email_values_only(self):
        found = set(collect_secrets(self.ws, self.home))
        self.assertEqual(found, {'a@b.c', 'p@ss\\"w0rd', 'dt-123456', 'home-pass-99', 'eyJaaaa.bbbb.cccc', 'rt-987654',
                                 'https://api.vercel.com/v1/integrations/deploy/prj_abc/xyz'})

    def test_missing_files_give_no_secrets(self):
        self.assertEqual(collect_secrets(self.ws / 'none', self.home / 'none'), [])

    def test_redact_walks_nested_events(self):
        event = {'type': 'user', 'message': {'content': [
            {'type': 'tool_result', 'content': 'AIGO_PASSWORD=home-pass-99\nok'},
            {'type': 'text', 'text': ['token eyJaaaa.bbbb.cccc', 7]},
        ]}}
        out = redact(event, ['home-pass-99', 'eyJaaaa.bbbb.cccc'])
        self.assertEqual(out['message']['content'][0]['content'], 'AIGO_PASSWORD=[已遮蔽]\nok')
        self.assertEqual(out['message']['content'][1]['text'], ['token [已遮蔽]', 7])
        self.assertEqual(event['message']['content'][0]['content'], 'AIGO_PASSWORD=home-pass-99\nok')

    def test_redact_ignores_case(self):
        # aigo_auth.py status 印出的 email 大小寫可能和 .env 不同
        self.assertEqual(redact('AIGO_EMAIL  : Ops@Example.TEST', ['ops@example.test']), 'AIGO_EMAIL  : [已遮蔽]')

    def test_longer_secret_is_replaced_before_its_prefix(self):
        self.assertEqual(redact('abc-long', ['abc', 'abc-long']), '[已遮蔽]')


class PermissionsTest(unittest.TestCase):
    def setUp(self):
        self.allow, self.deny = permissions(Path('/ws'))

    def test_bash_allow_rules_do_not_start_with_wildcard(self):
        # 開頭的 * 會讓 `python3 -Ic "…" x/aigo_data.py me` 這種夾帶任意程式的指令也命中
        self.assertEqual([r for r in self.allow if r.startswith('Bash(*')], [])

    def test_script_rules_are_anchored_to_uv_invocation(self):
        self.assertIn('Bash(uv run --project scripts python scripts/aigo_data.py meta *)', self.allow)
        self.assertIn('Bash(env -u VIRTUAL_ENV uv run -q --project /ws/.claude/skills/aigo-builder/scripts '
                      'python /ws/.claude/skills/aigo-builder/scripts/aigo_auth.py status*)', self.allow)

    def test_shared_tmp_root_is_not_readable(self):
        import os
        for tool in ('Read', 'Grep', 'Glob'):
            self.assertNotIn(f'{tool}(//private/tmp/claude-{os.getuid()}/**)', self.allow)
        self.assertIn(f'Read(//private/tmp/claude-{os.getuid()}/-ws/**)', self.allow)


if __name__ == '__main__':
    unittest.main()

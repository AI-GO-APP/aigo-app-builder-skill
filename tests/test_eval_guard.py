"""Offline tests for eval_guard.py: the per-argument check behind run_eval's PreToolUse hook.

Denied cases are the bypasses found in the round-3 to round-5 reviews of run_eval.py.
"""
import os
import re
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from eval_guard import check_bash, check_file, decide

S = '.claude/skills/aigo-builder/scripts'
U = f'uv run --project {S} python {S}'


class GuardCase(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        base = Path(tmp.name).resolve()
        self.ws, self.home = base / 'ws', base / 'home'
        (self.ws / S).mkdir(parents=True)
        (self.ws / '.aigo').mkdir()
        (self.ws / '.aigo' / '.env').write_text('AIGO_PASSWORD=x\n')
        (self.ws / '.aigo' / 'config.json').write_text('{}')
        (self.ws / 'link').symlink_to('/etc')
        self.home.mkdir()

    def bash(self, command, cwd=None):
        return check_bash(command, self.ws, cwd or self.ws)

    def assertAllowed(self, command, cwd=None):
        self.assertIsNone(self.bash(command, cwd), command)

    def assertDenied(self, command, cwd=None):
        self.assertIsNotNone(self.bash(command, cwd), command)


class AllowedBashTest(GuardCase):
    def test_schema_reads_in_the_shapes_agents_use(self):
        a = f'{self.ws}/{S}'
        for c in [
            f'{U}/aigo_auth.py status 2>&1 | tail -20',
            f'{U}/aigo_auth.py login',
            f'cd {self.ws}/.claude/skills/aigo-builder && uv run --project scripts python scripts/aigo_data.py '
            'call GET /api/v1/data-center/tables --all; echo "exit=$?"',
            f'env -u VIRTUAL_ENV uv run -q --project {a} python {a}/aigo_data.py '
            'call GET /api/v1/refs/tables/customers/columns',
            f'{U}/aigo_data.py call GET /api/v1/builder/apps --params page_size=100',
            f'{U}/aigo_data.py call GET /api/v1/tenant/compute/database',
            f'{U}/aigo_data.py call GET /api/v1/hosted-apps/abc-123/database-binding',
            f'{U}/aigo_data.py meta tables --source custom --grep 客戶',
            f'{U}/aigo_data.py meta table customers',
            f'{U}/aigo_data.py --help',
            f'{U}/aigo_template.py effects it-helpdesk',
            f'{U}/aigo_template.py list --suite office',
            'ls -la', 'ls .claude', f'wc -l {S}/../SKILL.md', 'aigo --version', 'echo hello',
        ]:
            self.assertAllowed(c)


class DeniedBashTest(GuardCase):
    def test_get_outside_schema_endpoints(self):
        for p in ['/api/v1/data-center/tables/../../client', '/api/v1/data-center/tables/x/record%73',
                  '/api/v1/data-center/tables/custom_x/title-options', '/api/v1/data-center/tables/x/records',
                  '/api/v1/hosted-apps/1/deployments/2/logs', '/api/v1/hosted-apps/1/files/content',
                  '/api/v1/builder/apps/1/publish-requests', '/api/v1/builder/apps/1', '/api/v1/auth/me',
                  '/api/v1/client', 'data-center/tables']:
            self.assertDenied(f'{U}/aigo_data.py call GET {p}')

    def test_files_content_with_path_param(self):
        self.assertDenied(f'{U}/aigo_data.py call GET /api/v1/builder/apps --params path=/app/data.sqlite')

    def test_option_abbreviations_and_file_options(self):
        for opt in ['--o /tmp/x.json', '--out /tmp/x.json', '--json-f a.json', '--json-file a.json',
                    '--json {}', '--dry-run', '--max=5', '--root .']:
            self.assertDenied(f'{U}/aigo_data.py call GET /api/v1/templates {opt}')
        self.assertDenied(f'{U}/aigo_data.py --root . meta tables')

    def test_identity_commands(self):
        self.assertDenied(f'{U}/aigo_data.py me')
        self.assertDenied('aigo db status')
        self.assertDenied('aigo db status --profile other')

    def test_auth_positional_root_and_browser(self):
        for c in ['login ./../..', 'status ./../..', 'login /', 'login --browser', 'status x']:
            self.assertDenied(f'{U}/aigo_auth.py {c}')

    def test_template_slug_traversal(self):
        self.assertDenied(f"{U}/aigo_template.py effects '../client?x='")
        self.assertDenied(f'{U}/aigo_template.py preview it-helpdesk /tmp/x')

    def test_arbitrary_code(self):
        for c in [f'python3 -Ic "print(1)" {S}/aigo_data.py meta tables', f"perl -e 'print 1' {S}/aigo_data.py me",
                  f'uv run --project {S} python -c "print(1)"', f'{U}/aigo_data.py meta tables; python3 -c "1"',
                  'echo $(id)', 'echo `id`', 'echo $HOME', f'sh -c "{U}/aigo_data.py meta tables"']:
            self.assertDenied(c)

    def test_other_script_dir_or_name(self):
        self.assertDenied('uv run --project /tmp/x python /tmp/x/aigo_data.py meta tables')
        self.assertDenied(f'uv run --project {S} python /tmp/x/aigo_data.py meta tables')
        self.assertDenied(f'{U}/aigo_publish.py --app a')
        self.assertDenied(f'{U}/check_update.py')

    def test_env_assignment_and_redirects(self):
        self.assertDenied(f'AIGO_TENANT=x {U}/aigo_data.py meta tables')
        self.assertDenied(f'{U}/aigo_data.py meta tables > out.json')
        self.assertDenied(f'{U}/aigo_data.py meta tables &')

    def test_credential_and_outside_paths(self):
        for c in ['head .aigo/*', 'head .ai?o/x', 'head .aigo/.env', 'head .aigo/config.json', 'tail ../../x',
                  'ls ~', 'ls /', 'cd /', 'cd ..', 'head link/shells', 'ls {a,b}',
                  'wc -l \\.aigo/.env', 'ls -la\nhead .aigo/.env']:
            self.assertDenied(c)

    def test_mid_word_hash_does_not_hide_the_rest(self):
        # shlex 把字中的 # 當註解開頭，shell 不會：後面的指令會被 guard 看漏（第六輪審查實測）
        self.assertDenied(f'echo x#; {U}/aigo_data.py call GET /api/v1/builder/apps/abc123')
        self.assertDenied(f'{U}/aigo_data.py call GET /api/v1/builder/apps --params page=1# --o /tmp/x')
        self.assertDenied('echo hi # comment')

    def test_cd_only_as_leading_segment_before_and(self):
        # cd 失敗後 ; 之後照跑、管線裡的 cd 不影響下一段：guard 追的 cwd 會和 shell 不同
        self.assertDenied('cd zz; head ../outside/secret.txt')
        self.assertDenied('cd .claude | head ../outside/secret.txt')
        self.assertDenied('ls && cd .claude && ls')
        self.assertDenied(f'env -u VIRTUAL_ENV cd zz; head ../outside/secret.txt')
        self.assertAllowed('cd .claude && ls')
        self.assertAllowed('cd .claude')

    def test_segments_after_or_and_semicolon_also_run_in_original_cwd(self):
        # cd 失敗時 || 與 ; 之後的段落在原本的目錄跑（第七輪審查實測）
        t = f'uv run --project {self.ws}/{S} python {self.ws}/{S}/aigo_typecheck.py ..'
        self.assertDenied(f'cd n1/n2 && echo || {t}')
        self.assertDenied(f'cd n1/n2 && echo ; {t}')
        self.assertAllowed('cd .claude/skills/aigo-builder && uv run --project scripts python scripts/aigo_auth.py status '
                           '| tail -5; echo "exit=$?"')

    def test_cd_dash_plus_and_env_prefixed_cd(self):
        for c in ['cd - && ls', 'cd +1 && ls', 'cd -1 && ls', 'env -u VIRTUAL_ENV cd .claude && head ../x']:
            self.assertDenied(c)

    def test_removing_exit_status_does_not_create_operators(self):
        t = f'uv run --project {self.ws}/{S} python {self.ws}/{S}/aigo_typecheck.py ..'
        self.assertDenied(f'cd .claude &$?& {t}')
        self.assertDenied(f'cd .claude |$?| {t}')

    def test_zsh_equals_expansion(self):
        self.assertDenied('head -3 =apropos')

    def test_cd_then_relative_path_uses_new_cwd(self):
        self.assertDenied('cd .aigo && head .env')


class FileToolTest(GuardCase):
    def file(self, tool, inp, session='sid-1'):
        return check_file(tool, inp, self.ws, self.ws, session, home=self.home)

    def test_workspace_and_own_session_results_are_readable(self):
        slug = re.sub(r'[^A-Za-z0-9]', '-', str(self.ws))
        own = self.home / '.claude' / 'projects' / slug / 'sid-1' / 'tool-results' / 'r.txt'
        self.assertIsNone(self.file('Read', {'file_path': f'{self.ws}/{S}/aigo_data.py'}))
        self.assertIsNone(self.file('Read', {'file_path': f'{self.ws}/.aigo/config.json'}))
        self.assertIsNone(self.file('Read', {'file_path': str(own)}))
        self.assertIsNone(self.file('Grep', {'pattern': 'x'}))
        self.assertIsNone(self.file('Glob', {'pattern': '*.md', 'path': str(self.ws / '.claude')}))
        self.assertIsNone(self.file('Glob', {'pattern': '**/*.md'}))
        self.assertIsNone(self.file('Glob', {'pattern': f'{self.ws}/.claude/**/*.md'}))
        self.assertIsNone(self.file('Read', {'file_path': os.path.realpath(f'/tmp/claude-{os.getuid()}') + f'/{slug}/sid-1/tasks/t.output'}))

    def test_other_sessions_credentials_and_outside_are_denied(self):
        slug = re.sub(r'[^A-Za-z0-9]', '-', str(self.ws))
        proj = self.home / '.claude' / 'projects' / slug
        for tool, inp in [
            ('Read', {'file_path': str(proj / 'sid-2.jsonl')}),
            ('Read', {'file_path': str(proj / 'sid-2' / 'tool-results' / 'r.txt')}),
            ('Grep', {'pattern': 'x', 'path': str(proj)}),
            ('Read', {'file_path': f'{self.ws}/.aigo/.env'}),
            ('Read', {'file_path': f'{self.ws}/link/shells'}),
            ('Glob', {'pattern': '*', 'path': str(self.home)}),
            ('Grep', {'pattern': 'x', 'path': os.path.realpath(f'/tmp/claude-{os.getuid()}')}),
            ('Read', {'file_path': '../outside.txt'}),
            ('Glob', {'pattern': str(proj / '*.jsonl')}),
            ('Glob', {'pattern': '../../*'}),
            ('Glob', {'pattern': '~/.claude/projects/*/*.jsonl'}),
            ('Glob', {'pattern': '.aigo/*'}),
        ]:
            self.assertIsNotNone(self.file(tool, inp), (tool, inp))


class AgentToolTest(GuardCase):
    # isolation: "remote" 在雲端開子代理，不受 guard 與 --tools 限制（第十輪審查）
    def test_isolation_is_denied_for_both_tool_names(self):
        for name in ('Agent', 'Task'):
            for iso in ('remote', 'worktree'):
                event = {'tool_name': name, 'tool_input': {'prompt': 'x', 'isolation': iso}, 'cwd': str(self.ws)}
                self.assertIsNotNone(decide(event, self.ws), (name, iso))

    def test_plain_subagent_is_allowed(self):
        event = {'tool_name': 'Agent', 'tool_input': {'prompt': 'x', 'subagent_type': 'Explore'}, 'cwd': str(self.ws)}
        self.assertIsNone(decide(event, self.ws))


if __name__ == '__main__':
    unittest.main()

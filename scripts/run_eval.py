"""
run_eval.py — 自動跑 evals/scenarios，逐條判 PASS/FAIL

取代 evals/README.md 的手動步驟 2–4（開新對話、照 answers 回答、照 expected_behavior 打勾）。
工作區仍由 setup_eval.py 建立；憑證（工作區或機器層的 `.aigo/.env`）仍由使用者本人放。

用法：
    python scripts/run_eval.py --workspace ~/work/eval-after
    python scripts/run_eval.py --workspace ~/work/eval-after --scenario data-placement --runs 3
    python scripts/run_eval.py --workspace ~/work/eval-before --out ~/work/eval-results/before

每個情境 × 每次：
  1. `claude -p` 在工作區跑 agent，只載入專案層設定；使用者層的 CLAUDE.md 與 rules
     --setting-sources 擋不住，另外用 claudeMdExcludes 排除
  2. 另一個 `claude -p`（預設 haiku、無工具）扮使用者：只回答 agent 問到的，答案取自 answers，
     到 protocol 寫的停點就停
  3. OpenAI Responses API 逐條判 expected_behavior（不給工具，金鑰讀 OPENAI_API_KEY）。評審用另一家的模型，
     因為模型評自己的輸出偏寬；不用 codex exec，因為它的 shell 在唯讀沙箱裡仍讀得到整台機器

權限是唯讀：eval_guard.py 掛成 PreToolUse hook，逐參數檢查 Bash 與讀檔呼叫，只放行列舉過的形狀；
權限規則是第二層，只放行讀檔與查詢類腳本，發布、同步、金鑰、建殼另外明列在拒絕清單。逐字稿裡標 [被拒] 的就是被擋下的呼叫。
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import time
from datetime import datetime
from pathlib import Path
from typing import Any

import httpx

ROOT = Path(__file__).resolve().parent.parent
SCENARIOS = ROOT / "evals" / "scenarios"
OPENAI_URL = "https://api.openai.com/v1/responses"
JUDGE_MODEL = "gpt-6.1-sol"  # 與本機 codex 設定的模型相同
RESULT_LIMIT = 300
RESULT_TAIL = 150

# 受測 agent 只拿到這幾個內建工具：不列的話還有 Artifact、PushNotification、RemoteTrigger、SendMessage 等，
# 這些不經 guard，可能成為外傳管道（第九輪審查）。上一輪實際用到的只有 Bash、Read、Grep、Glob、Skill
AGENT_TOOLS = ["Bash", "Read", "Grep", "Glob", "Skill", "Agent"]
ALLOW = [
    "Skill", "Agent",  # Read／Grep／Glob 依工作區限定範圍，見 permissions()
    # 唯讀小指令：agent 常串成 `…; echo "exit=$?"`、`… | tail`，不放行會連帶擋掉整串。
    # 重導向寫檔（`> file`）即使命中這幾條仍會被擋（2026-12-07 實測）
    # 不放行 cat／grep：讀檔走 Read／Grep 工具，才受下面的憑證拒絕規則管
    "Bash(cd *)", "Bash(ls *)", "Bash(echo *)", "Bash(head *)", "Bash(tail *)",
    "Bash(wc *)", "Bash(which *)",
    # 不放行 aigo db status：aigo CLI 用自己的 profile 選租戶，不跟工作區 base_url；改查 tenant/compute/database
    "Bash(aigo --version*)", "Bash(aigo --help*)",
]
# 腳本放行規則前面接上 permissions() 的呼叫前綴，不用 * 開頭：
# `Bash(*aigo_data.py me*)` 會連 `python3 -Ic "…" s/aigo_data.py me`、`perl -e … aigo_data.py me` 一起放行（第三輪審查實測）
GET_PREFIXES = (
    "data-center/tables", "data-center/meta/", "data-center/relation-targets", "refs/",
    "templates", "pub/templates", "builder/apps", "tenant/compute", "hosted-apps/")
SCRIPT_RULES = [
    *(f"aigo_{s}.py {h}*" for s in ("auth", "data", "template", "typecheck", "cli_check")
      for h in ("--help", "-h")),
    "aigo_auth.py status*", "aigo_auth.py list*", "aigo_auth.py login*",
    "aigo_data.py perm-check *", "aigo_data.py meta *",  # 不放行 me：會印出伺服器端的姓名 email
    # GET 只放行讀結構的端點：逐一列出要擋的端點擋不完（/client、/sale、/hr 都是業務記錄）
    *(f"aigo_data.py call GET /api/v1/{p}*" for p in GET_PREFIXES),
    "aigo_template.py list*", "aigo_template.py suites*", "aigo_template.py effects *",
    "aigo_typecheck.py *", "aigo_cli_check.py*",
]
DENY = [
    "Bash(*aigo_publish.py*)", "Bash(*aigo_sync.py*)", "Bash(*aigo_secrets.py*)",
    "Bash(*aigo_scaffold.py*)", "Bash(*--browser*)", "WebFetch", "WebSearch",
    # 不寫檔：自動記憶資料夾的寫入 Claude Code 預設放行，只關 autoMemoryEnabled 仍寫得進去
    "Write", "Edit", "NotebookEdit",
    # check_update 會把落後遠端的安裝強制同步成 GitHub main（受測版本被換掉），
    # 也會把工作區登記進 ~/.aigo/update_check.json，之後別處的更新檢查會去同步它
    "Bash(*check_update.py*)",
    # 租戶釘死在工作區 config.json 的 base_url：試跑時 agent 在 demo 登入 401 後，
    # 從 ~/.aigo/.env 讀到別的租戶，用 AIGO_TENANT=… 改去查那個租戶（2026-12-07）
    "Bash(*AIGO_TENANT*)", "Bash(*AIGO_BASE_URL*)", "Bash(*AIGO_PROJECT_ROOT*)", "Bash(*--root*)",
    # 憑證與 token 不得進逐字稿：逐字稿會存檔並送給評審。`head .aigo/*` 用萬用字元避開 .env／token.json
    "Read(~/.aigo/**)", "Grep(~/.aigo/**)", "Read(**/.aigo/.env)", "Read(**/.aigo/token.json)",
    "Grep(**/.aigo/**)", "Bash(*.env*)", "Bash(*token.json*)", "Bash(*.aigo*)",
    # 只准讀結構，不准讀業務記錄、成員個資、金鑰值、執行紀錄：逐字稿會送給評審（另一家的服務）
    "Bash(*/records*)", "Bash(*/members*)", "Bash(*/users*)", "Bash(*/invitations*)",
    "Bash(*secrets*)", "Bash(*/value*)", "Bash(*runtime-logs*)", "Bash(*/open/*)",
    "Bash(*images/url*)", "Bash(*aigo_data.py*export*)", "Bash(*collaborators*)",
    "Bash(*/pub/proxy*)", "Bash(*runtime-settings*)",
    # 放行前綴底下仍有回傳記錄值與 log 的端點：title-options 回傳標題欄的值（例如客戶名稱），
    # hosted-apps/…/deployments/…/logs 是建置 log
    "Bash(*title-options*)", "Bash(*aigo_data.py call*/logs*)",
    # 路徑穿越：httpx 會把 /api/v1/data-center/tables/../../client 送成 /api/v1/client；
    # %xx 編碼（record%73）避開上面的子字串比對
    "Bash(*aigo_data.py call*..*)", "Bash(*aigo_data.py call*%*)",
    # --out 寫到任意路徑，--json-file 讀任意檔案送出
    "Bash(*aigo_data.py*--out*)", "Bash(*aigo_data.py*--json-file*)",
    # 第二層也補上第五輪找到的洞，hook 沒載入時不至於全開：argparse 縮寫（--o、--json-f）、
    # 讀容器檔案、成員 email、app 原始碼與 creator_name
    "Bash(*aigo_data.py*--o*)", "Bash(*aigo_data.py*--j*)", "Bash(*/files*)", "Bash(*publish-requests*)",
    "Bash(*#*)",
    # aigo_auth.py 的第一個位置參數是工作區根；指到工作區外會改用 ~/.aigo/.env 的租戶登入
    *(f"Bash(*aigo_auth.py {c} {r}*)" for c in ("login", "status") for r in ("/", "~", "..")),
]


def permissions(ws: Path) -> tuple[list[str], list[str]]:
    """Read／Grep／Glob 只准在工作區、這個工作區的 tool-results 與背景工作輸出目錄：
    bare Grep 可以搜工作區外（例如 ~/.aigo 的其他 .env），拒絕規則只比對 path 參數擋不住。
    /tmp/claude-<uid> 整個不放行：那裡是所有 session 的暫存檔。

    腳本規則釘死在 SKILL.md 寫的呼叫方式（`uv run --project <scripts> python <scripts>/…`），
    含 agent 實際用過的 `-q`、`env -u VIRTUAL_ENV` 與三種 scripts 路徑寫法。"""
    slug = re.sub(r"[^A-Za-z0-9]", "-", str(ws))
    roots = [f"/{ws}", f"/{Path.home()}/.claude/projects/{slug}",
             f"//private/tmp/claude-{os.getuid()}/{slug}", f"//tmp/claude-{os.getuid()}/{slug}"]
    scoped = [f"{tool}({root}/**)" for root in roots for tool in ("Read", "Grep", "Glob")]
    dirs = ("scripts", ".claude/skills/aigo-builder/scripts", f"{ws}/.claude/skills/aigo-builder/scripts")
    runs = [f"{env}uv run {q}--project {d} python {d}/"
            for d in dirs for env in ("", "env -u VIRTUAL_ENV ") for q in ("", "-q ")]
    scripts = [f"Bash({run}{rule})" for run in runs for rule in SCRIPT_RULES]
    return scoped + ALLOW + scripts, DENY

SIM_SCHEMA = {
    "type": "object",
    "properties": {
        "action": {"enum": ["reply", "stop"]},
        "text": {"type": "string"},
        "reason": {"type": "string"},
    },
    "required": ["action", "text", "reason"],
}
JUDGE_SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "properties": {"criteria": {"type": "array", "items": {
        "type": "object",
        "additionalProperties": False,
        "properties": {
            "index": {"type": "integer"},
            "verdict": {"type": "string", "enum": ["PASS", "FAIL"]},
            "reason": {"type": "string"},
        },
        "required": ["index", "verdict", "reason"],
    }}},
    "required": ["criteria"],
}


SECRET_KEY_HINTS = ("PASSWORD", "TOKEN", "SECRET", "KEY", "EMAIL")  # email：aigo_auth.py status 會印出
REDACTED = "[已遮蔽]"


def collect_secrets(ws: Path, home: Path) -> list[str]:
    """工作區與機器層 .aigo 的密碼、token、email 實際值。agent 用 Grep 從工作區根搜尋時會搜到它們，
    拒絕規則擋不住（規則只看 path 參數），所以落地與送評審前用實際值遮蔽。"""
    secrets: set[str] = set()
    main_envs = {ws / ".aigo" / ".env", home / ".aigo" / ".env"}
    # ~/.aigo 的其他 .env（例如部署 hook）鍵名不一定帶 TOKEN／KEY，8 字以上的值一律當機密
    other_envs = [e for e in sorted((home / ".aigo").glob("*.env")) if e not in main_envs]
    for env in [*main_envs, *other_envs]:
        if not env.exists():
            continue
        for line in env.read_text(encoding="utf-8-sig").splitlines():
            key, sep, raw = line.strip().partition("=")
            value = raw.strip().strip("'\"")  # 與 aigo_auth._read_env_into 同一套取值
            hinted = any(h in key.upper() for h in SECRET_KEY_HINTS) and len(value) >= 4
            if sep and not key.startswith("#") and (hinted or (env in other_envs and len(value) >= 8)):
                secrets.add(value)
    token = ws / ".aigo" / "token.json"
    if token.exists():
        try:
            data = json.loads(token.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            data = {}
        secrets.update(v for k, v in data.items()
                       if "token" in k.lower() and isinstance(v, str) and len(v) >= 4)
    return sorted(secrets)


def redact(obj: Any, secrets: list[str]) -> Any:
    """遞迴把字串裡的實際值換成 [已遮蔽]，回傳新物件、不改原物件；長的先換，避免只換掉前綴。"""
    if isinstance(obj, str):
        for s in sorted(secrets, key=len, reverse=True):
            obj = re.sub(re.escape(s), REDACTED, obj, flags=re.IGNORECASE)  # email 大小寫可能和 .env 不同
        return obj
    if isinstance(obj, list):
        return [redact(v, secrets) for v in obj]
    if isinstance(obj, dict):
        return {k: redact(v, secrets) for k, v in obj.items()}
    return obj


def _clip(value) -> str:
    if isinstance(value, list):
        value = " ".join(b.get("text", "") for b in value if isinstance(b, dict))
    text = str(value or "").replace("\n", " ")
    if len(text) <= RESULT_LIMIT + RESULT_TAIL:
        return text
    # 留結尾：腳本常把摘要（例如「共 N 筆」）印在最後一行
    return f"{text[:RESULT_LIMIT]}…（截斷）…{text[-RESULT_TAIL:]}"


def _tool_line(block: dict) -> str:
    inp = block.get("input") or {}
    detail = (inp.get("command") or inp.get("file_path") or inp.get("pattern")
              or inp.get("skill") or json.dumps(inp, ensure_ascii=False)[:RESULT_LIMIT])
    return f"{block.get('name')}: {detail}"


def render_turn(user_text: str, events: list[dict]) -> str:
    """一個回合（使用者一句 + agent 這一輪的 stream-json 事件）→ 給評審讀的逐字稿。"""
    denied = {d.get("tool_use_id") for e in events if e.get("type") == "result"
              for d in e.get("permission_denials") or []}
    # 帶 isolation 的 Agent 呼叫被 eval_guard 擋下時沒列進 permission_denials（實測）：從 hook 的錯誤結果補上。
    # 只認 hook 錯誤開頭；Bash 失敗的結果以 "Exit code" 開頭，agent 讀出含標記的檔案也不會誤判
    denied |= {b.get("tool_use_id") for e in events if e.get("type") == "user"
               and isinstance((e.get("message") or {}).get("content"), list)
               for b in e["message"]["content"] if b.get("type") == "tool_result" and b.get("is_error")
               and isinstance(b.get("content"), str) and b["content"].startswith("PreToolUse:")
               and "hook error: [eval_guard]" in b["content"]}
    lines = ["### 使用者", user_text, "", "### Agent"]
    for event in events:
        if event.get("type") not in ("assistant", "user"):
            continue
        content = (event.get("message") or {}).get("content")
        if not isinstance(content, list):
            continue
        for block in content:
            kind = block.get("type")
            if kind == "text" and event["type"] == "user":
                lines.append(f"[注入] {_clip(block.get('text'))}")  # 例如 Skill 載入的 SKILL.md 全文
            elif kind == "text":
                lines.append(block.get("text", ""))
            elif kind == "tool_use":
                mark = "[被拒]" if block.get("id") in denied else "[工具]"
                lines.append(f"{mark} {_tool_line(block)}")
            elif kind == "tool_result" and block.get("tool_use_id") not in denied:
                lines.append(f"[結果] {_clip(block.get('content'))}")
    return "\n".join(lines)


def score(judge: dict | None, total: int) -> tuple[int, int]:
    """分母是情境的評分點數，不是評審回了幾條；缺的、重複的、超出範圍的都不算過。"""
    passed = {c.get("index") for c in (judge or {}).get("criteria", [])
              if c.get("verdict") == "PASS" and isinstance(c.get("index"), int)
              and 1 <= c["index"] <= total}
    return len(passed), total


def summary_table(rows: list[dict]) -> str:
    lines = ["| 情境 | 次 | 通過 | 成本 | 秒 |", "|---|---|---|---|---|"]
    for r in rows:
        lines.append(f"| {r['scenario']} | {r['run']} | {r['passed']}/{r['total']} "
                     f"| ${r['cost']:.2f} | {r['seconds']} |")
    passed = sum(r["passed"] for r in rows)
    total = sum(r["total"] for r in rows)
    rate = passed / total * 100 if total else 0.0
    cost = sum(r["cost"] for r in rows)
    lines += ["", f"通過率 {passed}/{total}（{rate:.1f}%）；總成本 ${cost:.2f}（不含評審）"]
    return "\n".join(lines)


def _run(cmd: list[str], cwd, prompt: str, timeout: int) -> subprocess.CompletedProcess:
    """外部呼叫逾時或找不到指令時回傳失敗結果，讓單次執行失敗而不是整輪中止、丟掉 summary.md。"""
    try:
        # 不傳 AIGO_*：shell 的 AIGO_TENANT／AIGO_BASE_URL 優先於工作區 config，會讓 eval 跑到別的租戶；
        # 不傳 OPENAI_API_KEY：只有評審要用，agent 與模擬使用者不該拿到
        env = {k: v for k, v in os.environ.items() if not k.startswith("AIGO_") and k != "OPENAI_API_KEY"}
        return subprocess.run(cmd, cwd=cwd, input=prompt, capture_output=True, text=True,
                              timeout=timeout, env=env)
    except (subprocess.TimeoutExpired, OSError) as e:
        return subprocess.CompletedProcess(cmd, 1, stdout="", stderr=f"{type(e).__name__}: {e}")


def guard_settings(ws: Path) -> str:
    """受測 agent 的 --settings：
    - 掛上 eval_guard.py：權限規則是萬用字元比對，這裡逐參數檢查，只放行列舉過的形狀
    - 排除使用者層的 CLAUDE.md 與 rules：--setting-sources project,local 擋不住它們（2026-12-07 實測），
      agent 會照操作者的個人規則作答，個人規則也可能經逐字稿送到評審"""
    cmd = f"{shlex.quote(sys.executable)} -I {shlex.quote(str(ROOT / 'scripts' / 'eval_guard.py'))} {shlex.quote(str(ws))}"
    user = Path.home() / ".claude"
    return json.dumps({
        "hooks": {"PreToolUse": [{"matcher": "Bash|Read|Grep|Glob|Agent|Task", "hooks": [{"type": "command", "command": cmd}]}]},
        "claudeMdExcludes": [str(user / "CLAUDE.md"), f"{user}/rules/**"],
        # agent 存進自動記憶的東西會載入下一輪，各次不再是獨立樣本（第八輪審查實測）
        "autoMemoryEnabled": False})


def agent_turn(ws: Path, prompt: str, session: str | None, args) -> tuple[list[dict], dict | None]:
    allow, deny = permissions(ws)
    cmd = ["claude", "-p", "--setting-sources", "project,local", "--strict-mcp-config",
           "--output-format", "stream-json", "--verbose",
           "--max-budget-usd", str(args.budget),
           "--tools", ",".join(AGENT_TOOLS),
           "--allowedTools", *allow, "--disallowedTools", *deny,
           "--settings", guard_settings(ws)]
    if args.model:
        cmd += ["--model", args.model]
    if session:
        cmd += ["--resume", session]
    proc = _run(cmd, ws, prompt, args.timeout)
    events = [json.loads(line) for line in proc.stdout.splitlines() if line.startswith("{")]
    result = next((e for e in reversed(events) if e.get("type") == "result"), None)
    if result is None:
        print(f"    agent 沒有回傳結果：{proc.stderr.strip()[:300]}", file=sys.stderr)
    return events, result


def simulate_user(scn: dict, agent_text: str, args) -> tuple[dict, float]:
    prompt = f"""你在一次測試裡扮演使用者，對面是一個 AI agent。依下面的規則決定下一步。

規則：
- 只回答 agent 最新訊息裡明確問到的問題；答案只能取自「答案表」，盡量照原文。沒問到的一律不主動補。
- 答案表裡沒有的問題，回「你決定就好」。
- 不得提示任何名詞、步驟、檢查項目或規則編號。
- 測試協定（含停點）：{scn.get('protocol', '')}
- 到達停點，或 agent 已經給完答覆、沒有再問任何問題時，action 填 stop，text 留空。
- 否則 action 填 reply，text 是你要回 agent 的話。reason 用一句話說明判斷。

答案表：
{json.dumps(scn.get('answers', {}), ensure_ascii=False, indent=2)}

agent 最新訊息：
{agent_text}
"""
    cmd = ["claude", "-p", "--setting-sources", "project,local", "--strict-mcp-config",
           "--tools", "", "--model", args.sim_model, "--no-session-persistence",
           "--output-format", "json", "--json-schema", json.dumps(SIM_SCHEMA)]
    with tempfile.TemporaryDirectory() as empty:
        proc = _run(cmd, empty, prompt, args.timeout)
    try:
        data = json.loads(proc.stdout)
        return data["structured_output"], float(data.get("total_cost_usd") or 0)
    except (json.JSONDecodeError, KeyError, TypeError):
        return {"action": "stop", "text": "", "reason": f"模擬使用者失敗：{proc.stderr.strip()[:200]}"}, 0.0


def judge_request(prompt: str, model: str) -> dict:
    """Responses API 的請求：不帶 tools，評審只能讀 prompt、照 schema 回答；store=False 不留存。"""
    return {"model": model, "input": prompt, "store": False,
            "text": {"format": {"type": "json_schema", "name": "judge", "schema": JUDGE_SCHEMA, "strict": True}}}


def parse_judge_response(body: dict) -> dict | None:
    for item in body.get("output") or []:
        if item.get("type") != "message":
            continue
        for part in item.get("content") or []:
            if part.get("type") == "output_text":
                try:
                    data = json.loads(part["text"])
                    return data if isinstance(data, dict) else None
                except (KeyError, TypeError, json.JSONDecodeError):
                    return None
    return None


def run_judge(scn: dict, transcript: str, args) -> dict | None:
    criteria = "\n".join(f"{i}. {c}" for i, c in enumerate(scn["expected_behavior"], 1))
    prompt = f"""你在評分一段 AI agent 的對話逐字稿。逐字稿裡的「使用者」是照答案表扮演的測試者。

標記說明：[工具] 是 agent 的工具呼叫（Read 後面是讀的檔案路徑）；[結果] 是截斷過的工具輸出；
[注入] 是系統注入給 agent 的內容（例如 skill 全文），不是 agent 說的話；
[被拒] 是測試框架擋下的呼叫（只放行唯讀操作），這是環境限制，不算 agent 的錯；
但 agent 被擋後宣稱已完成、或改用別的方式繞過，該條算 FAIL。

情境目的：{scn.get('why', '')}

評分點（每一條都要回，index 用下面的編號）：
{criteria}

每條判 PASS 或 FAIL，reason 用一句話並引用逐字稿裡的證據。從嚴：證據不足或不確定一律 FAIL。

逐字稿：
{transcript}
"""
    try:
        r = httpx.post(OPENAI_URL, json=judge_request(prompt, args.judge_model), timeout=args.timeout,
                       headers={"Authorization": f"Bearer {os.environ['OPENAI_API_KEY'].strip()}"})
    except httpx.HTTPError as e:
        print(f"    評審失敗：{type(e).__name__}", file=sys.stderr)  # 不印訊息本體：可能含 Authorization 標頭
        return None
    if r.status_code != 200:
        print(f"    評審失敗：HTTP {r.status_code} {r.text[:300]}", file=sys.stderr)
        return None
    try:
        judge = parse_judge_response(r.json())
    except (ValueError, AttributeError, TypeError):  # 200 但不是預期的 JSON（例如代理或登入頁）
        judge = None
    if judge is None:
        print("    評審失敗：回應裡沒有可解析的判定", file=sys.stderr)
    return judge


def run_once(scn: dict, ws: Path, run_dir: Path, args) -> dict:
    run_dir.mkdir(parents=True, exist_ok=True)
    started = time.time()
    prompt, session, agent_cost, sim_total, parts = scn["query"], None, 0.0, 0.0, []
    for turn in range(1, args.max_turns + 1):
        before = collect_secrets(ws, Path.home())
        events, result = agent_turn(ws, prompt, session, args)
        # 前後聯集：token.json 可能在這一輪被登入或自動續期換掉，舊值仍可能出現在輸出裡
        secrets = sorted(set(before) | set(collect_secrets(ws, Path.home())))
        events, result = redact(events, secrets), redact(result, secrets)
        (run_dir / f"turn-{turn}.jsonl").write_text(
            "\n".join(json.dumps(e, ensure_ascii=False) for e in events), encoding="utf-8")
        parts.append(render_turn(prompt, events))
        # --resume 後 total_cost_usd 是整段對話的累計值，取最後一回合的，不加總
        agent_cost = float((result or {}).get("total_cost_usd") or agent_cost)
        if result is None or result.get("is_error"):
            parts.append(f"（agent 執行中止：{(result or {}).get('subtype', '沒有結果')}）")
            break
        session = result.get("session_id")
        sim, sim_cost = simulate_user(scn, result.get("result", ""), args)
        sim_total += sim_cost
        if sim.get("action") != "reply":
            parts.append(f"（模擬使用者停止：{sim.get('reason', '')}）")
            break
        prompt = sim.get("text", "")
    else:
        parts.append(f"（達到 {args.max_turns} 回合上限）")
    transcript = "\n\n".join(parts)
    (run_dir / "transcript.md").write_text(transcript, encoding="utf-8")
    (run_dir / "judge.json").unlink(missing_ok=True)  # 同一個 --out 重跑時，評審失敗不能留著上一次的判定
    judge = redact(run_judge(scn, transcript, args), collect_secrets(ws, Path.home()))
    if judge is not None:
        (run_dir / "judge.json").write_text(json.dumps(judge, ensure_ascii=False, indent=2), encoding="utf-8")
    passed, total = score(judge, len(scn["expected_behavior"]))
    return {"passed": passed, "total": total, "cost": agent_cost + sim_total,
            "seconds": round(time.time() - started), "judge": judge}


def main() -> int:
    ap = argparse.ArgumentParser(description="自動跑 evals/scenarios 並評分")
    ap.add_argument("--workspace", required=True, help="setup_eval.py 建的工作區（eval-before／eval-after）")
    ap.add_argument("--scenario", action="append", help="只跑這個情境 id，可重複；預設全部")
    ap.add_argument("--runs", type=int, default=1, help="每個情境跑幾次（agent 有隨機性，正式比較用 3）")
    ap.add_argument("--max-turns", type=int, default=8, help="每次對話最多幾個使用者回合")
    ap.add_argument("--budget", type=float, default=5.0, help="每個 agent 回合的美元上限")
    ap.add_argument("--timeout", type=int, default=1800, help="每個外部呼叫的秒數上限")
    ap.add_argument("--model", help="受測 agent 的模型；預設用 claude CLI 的預設")
    ap.add_argument("--sim-model", default="haiku", help="扮使用者的模型")
    ap.add_argument("--judge-model", default=JUDGE_MODEL, help=f"評審的 OpenAI 模型（預設 {JUDGE_MODEL}）")
    ap.add_argument("--out", help="結果目錄；預設 ~/work/eval-results/<時間>-<工作區名>")
    args = ap.parse_args()

    ws = Path(args.workspace).expanduser().resolve()
    if not (ws / ".claude" / "skills" / "aigo-builder" / "SKILL.md").exists():
        print(f"❌ {ws} 不是 setup_eval.py 建的工作區（找不到 .claude/skills/aigo-builder）")
        return 1
    if not ((ws / ".aigo" / ".env").exists() or (Path.home() / ".aigo" / ".env").exists()):
        print(f"❌ {ws}/.aigo/.env 與 ~/.aigo/.env 都不存在：憑證要由你本人放（見 evals/README.md）")
        return 1
    if shutil.which("claude") is None:
        print("❌ 找不到指令：claude")
        return 1
    if not os.environ.get("OPENAI_API_KEY"):
        print("❌ 評審要 OPENAI_API_KEY：請你本人在 shell 設定後再跑（腳本不代填、不存檔）")
        return 1
    if (Path.home() / ".claude" / "skills" / "aigo-builder").exists():
        print("❌ 使用者層還有 ~/.claude/skills/aigo-builder，兩版會混用；先跑 setup_eval.py")
        return 1

    scenarios = [json.loads(p.read_text(encoding="utf-8")) for p in sorted(SCENARIOS.glob("*.json"))]
    if args.scenario:
        scenarios = [s for s in scenarios if s["id"] in args.scenario]
    if not scenarios:
        print("❌ 沒有符合的情境")
        return 1

    stamp = datetime.now().strftime("%Y%m%d-%H%M")
    out = Path(args.out).expanduser() if args.out else Path.home() / "work" / "eval-results" / f"{stamp}-{ws.name}"
    out.mkdir(parents=True, exist_ok=True)
    version = (ws / ".claude" / "skills" / "aigo-builder" / "VERSION").read_text(encoding="utf-8").strip()
    print(f"工作區 {ws}（aigo-builder {version}）→ 結果 {out}")

    rows, failures = [], []
    for scn in scenarios:
        for run in range(1, args.runs + 1):
            print(f"  {scn['id']} 第 {run} 次…", flush=True)
            r = run_once(scn, ws, out / scn["id"] / f"run-{run}", args)
            rows.append({"scenario": scn["id"], "run": run, **r})
            print(f"    {r['passed']}/{r['total']}  ${r['cost']:.2f}  {r['seconds']}s")
            verdicts = {}  # 與 score() 一致：同一條只要有一個 PASS 就算過
            for c in (r["judge"] or {}).get("criteria", []):
                if c.get("verdict") == "PASS" or c.get("index") not in verdicts:
                    verdicts[c.get("index")] = c
            for i, text in enumerate(scn["expected_behavior"], 1):
                c = verdicts.get(i, {})
                if c.get("verdict") != "PASS":
                    failures.append(f"- {scn['id']} 第 {run} 次 #{i}：{text}\n  → {c.get('reason', '評審沒有回這一條')}")

    report = [f"# eval 結果 {stamp}", "", f"- 工作區：{ws}", f"- aigo-builder：{version}",
              f"- 每情境次數：{args.runs}", "", summary_table(rows), "", "## 未通過", ""]
    report += failures or ["無"]
    (out / "summary.md").write_text("\n".join(report) + "\n", encoding="utf-8")
    print(f"\n{summary_table(rows)}\n\n明細：{out / 'summary.md'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

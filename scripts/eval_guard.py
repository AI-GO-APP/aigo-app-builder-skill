"""
eval_guard.py — run_eval.py 掛給受測 agent 的 PreToolUse hook：逐參數檢查 Bash 與讀檔呼叫

權限規則用萬用字元比對整串指令，擋不住縮寫選項（`--o` 等於 `--out`）、相對路徑（`./../..`）、
放行前綴底下的其他端點（第三到第五輪審查每輪都找到新的）。這裡把指令拆成參數，
只放行完全列舉的形狀，不認得的一律拒絕。權限規則留著當第二層。

    python3 -I eval_guard.py <工作區>    # stdin：hook 的 JSON

拒絕時輸出 permissionDecision=deny；放行時不輸出，交給權限規則。檢查本身出錯也拒絕。
"""

from __future__ import annotations

import json
import os
import re
import shlex
import sys
from pathlib import Path

SCRIPTS = Path(".claude/skills/aigo-builder/scripts")
SEG = r"[A-Za-z0-9_-]+"
# 只讀結構：回傳欄位已對過後端 schema（2026-12-07，AI-GO d76702637）。
# builder/apps/{id} 有 creator_name 與原始碼、auth/me 有姓名 email，所以不在這裡
GET_ENDPOINTS = [re.compile(f"/api/v1/{p}") for p in (
    "data-center/tables", f"data-center/tables/{SEG}", "data-center/meta/tables",
    f"data-center/meta/tables/{SEG}", "data-center/relation-targets",
    "refs/available-tables", f"refs/tables/{SEG}/columns", f"refs/apps/{SEG}",
    "templates", f"templates/{SEG}", "pub/templates", f"pub/templates/{SEG}",
    "builder/apps", "tenant/compute", "tenant/compute/database",
    f"hosted-apps/{SEG}/database-binding")]
PARAM_KEYS = {"page", "page_size", "per_page", "limit", "offset", "skip", "source", "search", "q", "category"}
SLUG = re.compile(r"[a-z0-9][a-z0-9_-]*")
# 字元層先擋：$（`$?` 除外）、反引號、萬用字元、大括號、跳脫、換行、#（shlex 把字中的 # 當註解，shell 不會）
BAD_CHARS = re.compile(r"[`*?\[\]{}~\\\n\r#]|\$")
REDIRECTS = re.compile(r"(?<=\s)2>(&1|/dev/null)(?=\s|$)")
SEPARATORS = {"&&", "||", ";", "|"}


def _inside(path: Path, root: Path) -> bool:
    return path == root or root in path.parents


def _resolve(arg: str, cwd: Path) -> Path:
    return Path(os.path.realpath(cwd / arg))


def _ws_path(arg: str, ws: Path, cwd: Path) -> str | None:
    p = _resolve(arg, cwd)
    if not _inside(p, ws):
        return f"路徑在工作區外：{arg}"
    if _inside(p, ws / ".aigo"):
        return f"不讀 .aigo（憑證）：{arg}"
    return None


def _options(args: list[str], spec: dict[str, re.Pattern | None]) -> str | None:
    """args 只能是 spec 裡的選項；值為 None 的是旗標，否則下一個參數要 fullmatch 該樣式。"""
    i = 0
    while i < len(args):
        opt = args[i]
        if opt not in spec:
            return f"不認得的參數：{opt}"
        pattern = spec[opt]
        if pattern is not None:
            if i + 1 >= len(args) or not pattern.fullmatch(args[i + 1]):
                return f"{opt} 的值不合格"
            i += 1
        i += 1
    return None


ANY = re.compile(r"[^-].*")
CALL_VALUES = {"--paging": re.compile(r"[a-z]+"), "--max": re.compile(r"\d+")}


def _call(args: list[str]) -> str | None:
    if len(args) < 2 or args[0] != "GET":
        return "call 只放行 GET"
    if not any(e.fullmatch(args[1]) for e in GET_ENDPOINTS):
        return f"端點不在結構類清單：{args[1]}"
    rest, i = args[2:], 0
    while i < len(rest):
        opt = rest[i]
        if opt == "--all":
            i += 1
        elif opt in CALL_VALUES and i + 1 < len(rest) and CALL_VALUES[opt].fullmatch(rest[i + 1]):
            i += 2
        elif opt == "--params":
            i += 1
            while i < len(rest) and not rest[i].startswith("-"):
                key, sep, _ = rest[i].partition("=")
                if not sep or key not in PARAM_KEYS:
                    return f"不放行的查詢參數：{rest[i]}"
                i += 1
        else:
            return f"不認得的參數：{opt}"  # 含 --out／--json-file 與它們的縮寫
    return None


def _script(name: str, args: list[str], ws: Path, cwd: Path) -> str | None:
    if args in (["--help"], ["-h"]):
        return None
    sub, rest = (args[0], args[1:]) if args else ("", [])
    if name == "aigo_auth.py":
        return None if args in (["status"], ["list"], ["login"]) else "aigo_auth.py 只放行 status／list／login（不帶參數）"
    if name == "aigo_data.py":
        if sub == "call":
            return _call(rest)
        if sub == "meta" and rest[:1] == ["tables"]:
            return _options(rest[1:], {"--source": re.compile("erp|custom"), "--grep": ANY})
        if sub == "meta" and len(rest) == 2 and rest[0] == "table" and re.fullmatch(SEG, rest[1]):
            return None
        if sub == "perm-check" and len(rest) == 2 and re.fullmatch(r"GET|POST|PUT|PATCH|DELETE", rest[0]) \
                and re.fullmatch(r"/api/v1(/[A-Za-z0-9_-]+)+", rest[1]):
            return None
        return "aigo_data.py 只放行 call GET（結構端點）、meta、perm-check"
    if name == "aigo_template.py":
        if sub in ("list", "suites"):
            return _options(rest, {"--suite": SLUG, "--category": ANY} if sub == "list" else {})
        if sub == "effects" and len(rest) == 1 and SLUG.fullmatch(rest[0]):
            return None
        return "aigo_template.py 只放行 list／suites／effects <slug>"
    if name == "aigo_typecheck.py":
        paths = [a for a in args if not a.startswith("-")]
        if len(paths) > 1:
            return "只能給一個專案路徑"
        return _options([a for a in args if a.startswith("-")], {"--strict": None, "--json": None}) \
            or (_ws_path(paths[0], ws, cwd) if paths else None)
    if name == "aigo_cli_check.py":
        return _options(args, {"--json": None})
    return f"不放行的腳本：{name}"


def _uv(argv: list[str], ws: Path, cwd: Path) -> str | None:
    rest = argv[2:] if argv[:2] == ["uv", "run"] else None
    if rest is None:
        return "uv 只放行 uv run"
    if rest[:1] == ["-q"]:
        rest = rest[1:]
    if len(rest) < 4 or rest[0] != "--project" or rest[2] != "python":
        return "只放行 uv run [-q] --project <scripts> python <scripts>/aigo_….py"
    scripts = Path(os.path.realpath(ws / SCRIPTS))
    script = _resolve(rest[3], cwd)
    if _resolve(rest[1], cwd) != scripts or script.parent != scripts:
        return "--project 與腳本必須是工作區裡的 aigo-builder/scripts"
    return _script(script.name, rest[4:], ws, cwd)


def _simple(argv: list[str], ws: Path, cwd: Path) -> tuple[str | None, Path]:
    if argv[:3] == ["env", "-u", "VIRTUAL_ENV"]:
        argv = argv[3:]
    if not argv:
        return "空指令", cwd
    head, args = argv[0], argv[1:]
    if "=" in head:
        return f"不放行環境變數指定：{head}", cwd
    if head == "cd":
        if len(args) != 1 or args[0][:1] in ("-", "+"):
            return "cd 只能給一個路徑（不接受 - 與 + 開頭：OLDPWD 與目錄堆疊）", cwd
        target = _resolve(args[0], cwd)
        return (None, target) if _inside(target, ws) and not _inside(target, ws / ".aigo") else \
            (f"cd 到工作區外或 .aigo：{args[0]}", cwd)
    if head in ("ls", "head", "tail", "wc"):
        return next((w for a in args if not a.startswith("-") and (w := _ws_path(a, ws, cwd))), None), cwd
    if head in ("echo", "which"):
        return None, cwd
    if head == "aigo":
        return (None if args in (["--version"], ["--help"]) else "aigo 只放行 --version／--help"), cwd
    if head == "uv":
        return _uv(argv, ws, cwd), cwd
    return f"不放行的指令：{head}", cwd


def check_bash(command: str, ws: Path, cwd: Path) -> str | None:
    """回傳拒絕理由；None 表示每一段都是列舉過的形狀。"""
    ws, cwd = Path(os.path.realpath(ws)), Path(os.path.realpath(cwd))
    flat = REDIRECTS.sub("", command.replace("$?", "0"))  # 換成 0 而不是刪掉：刪掉會讓 &$?& 變成 &&
    if m := BAD_CHARS.search(flat):
        return f"不放行的字元：{m.group()!r}"
    lex = shlex.shlex(flat, posix=True, punctuation_chars=True)
    lex.whitespace_split = True
    lex.commenters = ""
    try:
        tokens = list(lex)
    except ValueError as e:
        return f"無法解析：{e}"
    segments: list[tuple[list[str], str]] = []  # （argv, 後面接的分隔符）
    argv: list[str] = []
    for tok in [*tokens, ";"]:
        if tok in SEPARATORS:
            if not argv:
                return "空的指令段"
            segments.append((argv, tok))
            argv = []
        elif tok and set(tok) <= set("();<>|&"):
            return f"不放行的運算子：{tok}"
        elif tok.startswith("="):
            return f"不放行 = 開頭的字（zsh 會展開成指令路徑）：{tok}"
        else:
            argv.append(tok)
    start, broken = cwd, False
    for i, (argv, sep) in enumerate(segments):
        if argv[:3] == ["env", "-u", "VIRTUAL_ENV"] and argv[3:4] == ["cd"]:
            return "env 後面的 cd 不會改變目錄"  # macOS 的 /usr/bin/cd 在子程序跑
        if argv[0] == "cd":
            # cd 只准單獨一段，或當第一段、後面接 &&：管線裡的 cd 不影響下一段
            if i != 0 or (sep != "&&" and len(segments) > 1):
                return "cd 只能單獨下，或放在最前面並用 && 接下一段"
            why, cwd = _simple(argv, ws, cwd)
        else:
            # cd 失敗時，|| 與 ; 之後的段落在原本的目錄跑：兩個目錄都要過
            for c in dict.fromkeys([cwd, start] if broken else [cwd]):
                why, _ = _simple(argv, ws, c)
                if why:
                    break
        if why:
            return why
        broken = broken or sep in (";", "||")
    return None


def allowed_roots(ws: Path, session_id: str, home: Path) -> list[Path]:
    """工作區，加上本次 session 自己的 tool-results 與背景工作輸出（不含其他 session 的記錄）。"""
    slug = re.sub(r"[^A-Za-z0-9]", "-", str(ws))
    roots = [ws]
    if re.fullmatch(r"[A-Za-z0-9-]+", session_id or ""):
        roots += [home / ".claude" / "projects" / slug / session_id,
                  Path(os.path.realpath(f"/tmp/claude-{os.getuid()}")) / slug / session_id]
    return [Path(os.path.realpath(r)) for r in roots]


def check_file(tool: str, inp: dict, ws: Path, cwd: Path, session_id: str, home: Path = Path.home()) -> str | None:
    ws, cwd = Path(os.path.realpath(ws)), Path(os.path.realpath(cwd))
    raw = inp.get("file_path") if tool == "Read" else inp.get("path")
    target = _resolve(raw, cwd) if raw else cwd
    if tool == "Glob":
        # 絕對路徑或含 .. 的 pattern 會搜到 path 以外：取第一個萬用字元前的目錄一起檢查
        fixed = re.split(r"[*?\[{]", str(inp.get("pattern", "")), maxsplit=1)[0]
        base = _resolve(os.path.expanduser(fixed), target) if fixed else target
        if not any(_inside(base, r) for r in allowed_roots(ws, session_id, home)):
            return f"讀取範圍外：{inp.get('pattern')}"
        if _inside(base, ws / ".aigo"):
            return f"不讀 .aigo（憑證）：{inp.get('pattern')}"
    if not any(_inside(target, r) for r in allowed_roots(ws, session_id, home)):
        return f"讀取範圍外：{raw}"
    aigo = ws / ".aigo"
    if _inside(target, aigo) and target != aigo / "config.json":
        return f"不讀 .aigo（憑證）：{raw}"
    return None


def decide(event: dict, ws: Path) -> str | None:
    tool, inp = event.get("tool_name"), event.get("tool_input") or {}
    cwd = Path(event.get("cwd") or ws)
    if tool == "Bash":
        return check_bash(str(inp.get("command", "")), ws, cwd)
    if tool in ("Read", "Grep", "Glob"):
        return check_file(tool, inp, ws, cwd, str(event.get("session_id", "")))
    if tool in ("Agent", "Task") and inp.get("isolation"):
        # remote 在雲端開子代理，不受這個 hook 與 --tools 限制；worktree 也用不到
        return f"子代理不放行 isolation：{inp.get('isolation')}"
    return None


def main() -> int:
    try:
        why = decide(json.load(sys.stdin), Path(sys.argv[1]))
    except Exception as e:  # 檢查出錯就拒絕：hook 非 0 結束會被當成「放行」
        why = f"eval_guard 出錯：{type(e).__name__}: {e}"
    if why:
        print(json.dumps({"hookSpecificOutput": {
            "hookEventName": "PreToolUse", "permissionDecision": "deny",
            "permissionDecisionReason": f"[eval_guard] {why}"}}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())

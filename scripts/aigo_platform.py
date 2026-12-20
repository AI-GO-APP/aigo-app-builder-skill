"""
aigo_platform.py — 租戶的平台世代判定（AI GO v1／v2）與本機紀錄

本 skill 只適用 AI GO v1。客戶陸續升級到 v2，兩代會並行一段時間，所以每次呼叫平台前
都要先確認「這個租戶現在是哪一代」。v2 的租戶一律停下來交接（`references/v2-handoff.md`），
不對它送任何 v1 請求。

判定方式（2026-12-16 對正式環境與 UAT 實打）：對租戶網址打 `GET /api/v1/system/mode`，免登入。
  - v2：200，JSON 帶 `mode`（`cloud_saas`／`managed_dedicated`／`self_hosted`）
  - v1：404 `{"detail":"Not Found"}`
  - 其他（逾時、401、HTML、憑證錯誤…）：無法判定

不能拿來判定的（都實測過）：
  - `/api/v1` 前綴與 `POST /api/v1/auth/login`——兩代同形
  - 網域尾碼——同一個網域底下，個別租戶的網址可以被指到 v2
  - v1 的 `GET /api/v1/pub/workspaces/<名稱>`——租戶的網址已被 v2 接手時仍回 exists=true

設計約束（改動前先讀）：
- **零相依**：只用標準函式庫，給了 `--url` 就不需要 uv。只有從工作區解析租戶時才載入 aigo_auth。
- **不因網路擋工作**：無法判定一律放行、不寫紀錄。只有「確定是 v2」才擋。
- **只判 https 的租戶網址**：本機測試伺服器（http、127.0.0.1）不是租戶，不探測也不記錄。
- **紀錄放機器層** `~/.aigo/tenants.json`（環境變數 `AIGO_TENANTS_FILE` 可改位置，測試用）：
  同一個租戶可能有多個工作區，判定結果屬於租戶不屬於工作區。
- **v2 的紀錄不過期**：升級不會退回。v1 的紀錄超過 `V1_TTL_SECONDS` 重新探測；登入失敗時立刻重探。
- **使用者宣告的搬遷不會被探測蓋掉**：升級後換新網址時，舊網址仍然回 v1，
  探測看不出來，只能由使用者告知（`moved --to`）。這種紀錄只有 `forget` 能清。

用法：
    python scripts/aigo_platform.py detect --url https://acme.ai-go.app      # 判定並寫紀錄
    uv run --project scripts python scripts/aigo_platform.py detect          # 用目前工作區的租戶
    python scripts/aigo_platform.py detect --url <網址> --force --json
    python scripts/aigo_platform.py moved --url <v1 網址> --to <v2 網址>      # 租戶已升級且換了網址
    python scripts/aigo_platform.py list
    python scripts/aigo_platform.py forget --url <網址>                      # 判定有誤時清掉紀錄

exit code：0 ＝ v1 或無法判定（放行）；3 ＝ v2（停止，照交接流程）；2 ＝ 用法或驗證錯誤。
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import ssl
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import urlsplit

# === 常數 ===
PROBE_PATH = "/api/v1/system/mode"
PROBE_TIMEOUT = 4.0  # 秒；每次呼叫前都可能跑，寧可放棄也不要卡住
V1_TTL_SECONDS = 60 * 60  # v1 的判定多久重探一次；要每次都實打就設 0
BODY_LIMIT = 4096  # 判定只需要開頭一小段

STORE_SCHEMA = 1
STORE_FILE = Path(os.environ.get("AIGO_TENANTS_FILE") or (Path.home() / ".aigo" / "tenants.json"))

V1, V2, UNKNOWN = "v1", "v2", "unknown"
EXIT_V2 = 3

# v2 的部署模式 → 對使用者的說法。未列出的值照原樣顯示（平台之後可能加新模式）。
MODE_LABELS = {
    # 未登入時託管專機也會回 cloud_saas，所以這個值只能說到「線上託管」
    "cloud_saas": "線上託管",
    "managed_dedicated": "線上託管（專機）",
    "self_hosted": "自管",
}

HANDOFF_DOC = "references/v2-handoff.md"

# 同一個行程內「無法判定」只探一次——離線時不要每個 API 呼叫都等一次逾時
_UNKNOWN_MEMO: dict[str, dict] = {}


class PlatformMovedError(RuntimeError):
    """租戶在 AI GO v2 上。訊息本身就是給 agent 的交接指示。"""

    def __init__(self, message: str, record: dict):
        super().__init__(message)
        self.record = record


# ---------------------------------------------------------------------------
# 純函式
# ---------------------------------------------------------------------------


def tenant_key(base_url: str) -> str:
    """紀錄的鍵：`scheme://host[:port]`，小寫、不含路徑。"""
    parts = urlsplit((base_url or "").strip())
    if not parts.scheme or not parts.hostname:
        raise ValueError(f"不是合法的網址：{base_url!r}")
    port = f":{parts.port}" if parts.port else ""
    return f"{parts.scheme.lower()}://{parts.hostname.lower()}{port}"


def is_tenant_url(base_url: str) -> bool:
    """只有 https、非本機位址才當成租戶網址。"""
    try:
        parts = urlsplit((base_url or "").strip())
    except ValueError:
        return False
    host = (parts.hostname or "").lower()
    if parts.scheme.lower() != "https" or not host:
        return False
    return host not in ("localhost", "127.0.0.1", "::1") and not host.endswith(".localhost")


def classify(status: int, body: str) -> dict:
    """把探針的回應判成 v1／v2／unknown。不碰網路。"""
    snippet = " ".join((body or "").split())[:160]
    evidence = f"GET {PROBE_PATH} → {status} {snippet}".strip()
    try:
        data = json.loads(body) if body else None
    except ValueError:
        data = None
    if status == 200 and isinstance(data, dict) and isinstance(data.get("mode"), str) and data["mode"]:
        return {
            "generation": V2,
            "mode": data["mode"],
            "password_recovery_enabled": data.get("password_recovery_enabled"),
            "evidence": f'GET {PROBE_PATH} → 200 {{"mode":"{data["mode"]}",…}}',
        }
    # v1 的 FastAPI 對不存在的路由固定回這個形狀；v2 對未知 API 路由回的是 problem+json（有 type）
    if status == 404 and isinstance(data, dict) and data.get("detail") == "Not Found" and "type" not in data:
        return {"generation": V1, "evidence": evidence}
    return {"generation": UNKNOWN, "evidence": evidence}


def mode_label(mode: str | None) -> str:
    if not mode:
        return "模式未知"
    return MODE_LABELS.get(mode, mode)


def handoff_message(base_url: str, record: dict) -> str:
    """確定是 v2 時印給 agent 的訊息：停止、依據、下一步。"""
    when = time.strftime("%Y-%m-%d %H:%M", time.localtime(float(record.get("checked_at") or 0)))
    lines = [
        "⛔ 這個租戶已經在 AI GO v2 上，本 skill（AI GO v1）不適用。已停止，沒有對它送出任何 v1 請求。",
        f"   租戶：{base_url} → v2，{mode_label(record.get('mode'))}",
    ]
    if record.get("v2_url"):
        lines.append(f"   v2 網址：{record['v2_url']}（使用者提供，已驗證是 v2）")
    lines += [
        f"   依據：{record.get('evidence') or '（無）'}（判定於 {when}）",
        f"   下一步：讀 {HANDOFF_DOC}，照交接流程改用 v2 技能；不要重試、不要換方式登入。",
        f"   使用者說沒有升級時：python scripts/aigo_platform.py detect --url {base_url} --force 重探一次；"
        f"仍判成 v2 就以探測為準，照 {HANDOFF_DOC} §1 處理，不要清紀錄。",
    ]
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# 探針
# ---------------------------------------------------------------------------


def _fetch_urllib(url: str, timeout: float) -> tuple[int, str]:
    req = urllib.request.Request(url, headers={"User-Agent": "aigo-builder-skill", "Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, resp.read(BODY_LIMIT).decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, e.read(BODY_LIMIT).decode("utf-8", "replace")


def _fetch_curl(url: str, timeout: float) -> tuple[int, str] | None:
    """Python 的憑證庫驗不過時改用系統的 curl（仍然驗證憑證，只是換成系統的信任庫）。"""
    curl = shutil.which("curl")
    if not curl:
        return None
    try:
        proc = subprocess.run(
            [curl, "-sS", "-m", str(int(timeout) + 1), "-H", "Accept: application/json",
             "-w", "\n%{http_code}", url],
            capture_output=True, timeout=timeout + 3, check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if proc.returncode != 0:
        return None
    body, _, code = proc.stdout.decode("utf-8", "replace").rpartition("\n")
    return (int(code), body[:BODY_LIMIT]) if code.strip().isdigit() else None


def fetch(url: str, timeout: float = PROBE_TIMEOUT) -> tuple[int, str]:
    """GET 一個網址，回 (status, body 開頭)。連不上時丟例外。"""
    try:
        return _fetch_urllib(url, timeout)
    except urllib.error.URLError as e:
        # Windows 上的 Python 對部分憑證鏈會誤報過期（2026-12-16 實測），系統的 curl 驗得過
        if isinstance(e.reason, ssl.SSLError):
            via_curl = _fetch_curl(url, timeout)
            if via_curl is not None:
                return via_curl
        raise


def probe(base_url: str, fetcher=None) -> dict:
    """實打一次探針。任何連線失敗都回 unknown，不丟例外。"""
    url = tenant_key(base_url) + PROBE_PATH
    try:
        status, body = (fetcher or fetch)(url)  # 呼叫時才取 fetch，測試才換得掉
    except Exception as e:  # fail-open：逾時、DNS、憑證、連線被拒都只算無法判定
        return {"generation": UNKNOWN, "evidence": f"GET {PROBE_PATH} 失敗：{type(e).__name__}"}
    return classify(status, body)


# ---------------------------------------------------------------------------
# 本機紀錄
# ---------------------------------------------------------------------------


def load_store(path: Path | None = None) -> dict:
    path = path or STORE_FILE
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        data = None
    if not isinstance(data, dict) or not isinstance(data.get("tenants"), dict):
        return {"schema": STORE_SCHEMA, "tenants": {}}
    return data


def save_store(store: dict, path: Path | None = None) -> bool:
    """寫回紀錄檔；寫不進去（唯讀、權限）回 False，不丟例外。"""
    path = path or STORE_FILE
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(path.suffix + f".{os.getpid()}.tmp")
        tmp.write_text(json.dumps(store, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        os.replace(tmp, path)
        return True
    except OSError:
        return False


def get_record(base_url: str, path: Path | None = None) -> dict | None:
    rec = load_store(path)["tenants"].get(tenant_key(base_url))
    return rec if isinstance(rec, dict) else None


def _write_record(base_url: str, record: dict, path: Path | None = None) -> dict:
    store = load_store(path)
    store["tenants"][tenant_key(base_url)] = record
    save_store(store, path)
    return record


def forget(base_url: str, path: Path | None = None) -> bool:
    store = load_store(path)
    hit = store["tenants"].pop(tenant_key(base_url), None) is not None
    if hit:
        save_store(store, path)
    _UNKNOWN_MEMO.pop(tenant_key(base_url), None)
    return hit


# ---------------------------------------------------------------------------
# 判定（紀錄 ＋ 探針）
# ---------------------------------------------------------------------------


def check(base_url: str, *, force: bool = False, fetcher=None, now: float | None = None,
          path: Path | None = None) -> dict:
    """回這個租戶目前的判定：`{"generation": v1|v2|unknown, ...}`。

    每次呼叫都讀本機紀錄；需要時才打探針。不丟例外。
    """
    if not is_tenant_url(base_url):
        return {"generation": UNKNOWN, "evidence": "不是 https 的租戶網址，略過判定", "skipped": True}
    now = time.time() if now is None else now
    key = tenant_key(base_url)
    rec = get_record(base_url, path)

    if rec and rec.get("generation") == V2:
        # 使用者宣告的搬遷：舊網址還會回 v1，探測蓋掉它就等於把人送回舊平台
        if rec.get("source") == "user" or not force:
            return dict(rec, from_store=True)
    if rec and rec.get("generation") == V1 and not force:
        if now - float(rec.get("checked_at") or 0) < V1_TTL_SECONDS:
            return dict(rec, from_store=True)
    if not force and key in _UNKNOWN_MEMO:
        return _UNKNOWN_MEMO[key]

    result = probe(base_url, fetcher)
    if result["generation"] == UNKNOWN:
        if rec and rec.get("generation") in (V1, V2):
            # 探不到時沿用既有紀錄（v2 的紀錄尤其不能因為一次逾時就放行）；不更新時間，下次仍會再探
            return dict(rec, from_store=True, stale=True, probe_evidence=result["evidence"])
        _UNKNOWN_MEMO[key] = result
        return result
    _UNKNOWN_MEMO.pop(key, None)
    record = dict(result, checked_at=now, source="probe")
    return _write_record(base_url, record, path)


def ensure_v1(base_url: str, *, force: bool = False, fetcher=None, path: Path | None = None) -> dict:
    """呼叫平台前的閘門：確定是 v2 就丟 PlatformMovedError，其餘放行。"""
    rec = check(base_url, force=force, fetcher=fetcher, path=path)
    if rec.get("generation") == V2:
        raise PlatformMovedError(handoff_message(base_url, rec), rec)
    return rec


def declare_moved(v1_url: str, v2_url: str, *, fetcher=None, now: float | None = None,
                  path: Path | None = None) -> dict:
    """使用者告知「這個租戶已升級到 v2、新網址是 X」。新網址必須探得出是 v2 才記。"""
    if not is_tenant_url(v2_url):
        raise ValueError(f"v2 網址必須是 https 的租戶網址：{v2_url!r}")
    target = probe(v2_url, fetcher)
    if target["generation"] != V2:
        raise ValueError(
            f"{v2_url} 探不出是 AI GO v2（{target['evidence']}）。\n"
            "   確認網址是租戶自己的網址（不是主控台首頁或文件頁），再試一次。"
        )
    now = time.time() if now is None else now
    new_key = tenant_key(v2_url)
    _write_record(v2_url, dict(target, checked_at=now, source="probe"), path)
    record = dict(
        target, checked_at=now, source="user", v2_url=new_key,
        evidence=f"使用者告知已升級；{new_key} {target['evidence']}",
    )
    _UNKNOWN_MEMO.pop(tenant_key(v1_url), None)
    return _write_record(v1_url, record, path)


def describe(base_url: str, record: dict) -> str:
    """給 `status`／`detect` 的一行說明。"""
    gen = record.get("generation")
    if gen == V2:
        extra = f"，v2 網址 {record['v2_url']}" if record.get("v2_url") else ""
        return f"v2（{mode_label(record.get('mode'))}{extra}）——本 skill 不適用，照 {HANDOFF_DOC} 交接"
    if gen == V1:
        age = int((time.time() - float(record.get("checked_at") or 0)) // 60)
        stale = "，這次探不到、沿用舊判定" if record.get("stale") else ""
        return f"v1（{age} 分鐘前判定{stale}）"
    return f"無法判定（{record.get('evidence') or '無回應'}）——照 v1 繼續"


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def _resolve_url(args) -> str:
    if args.url:
        return args.url
    try:
        import aigo_auth  # 只有要從工作區解析租戶時才需要（它相依 httpx）
    except ImportError as e:
        raise RuntimeError(
            f"❌ 沒有給 --url，而從工作區解析租戶需要 uv 環境（{e}）。\n"
            "   改用：uv run --project scripts python scripts/aigo_platform.py ...，或直接給 --url"
        ) from e
    aigo_auth.load_env_file(args.root)
    return aigo_auth.resolve_base_url(args.root)


def main(argv: list[str] | None = None) -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except (AttributeError, OSError):
        pass

    parser = argparse.ArgumentParser(description="租戶的平台世代判定（AI GO v1／v2）")
    sub = parser.add_subparsers(dest="cmd", required=True)

    def _target(p):
        p.add_argument("--url", default="", help="租戶網址；不給就用工作區的租戶")
        p.add_argument("--root", default=".", help="工作區目錄（沒給 --url 時用）")

    p_detect = sub.add_parser("detect", help="判定並寫入本機紀錄")
    _target(p_detect)
    p_detect.add_argument("--force", action="store_true", help="忽略紀錄，重新探測")
    p_detect.add_argument("--json", action="store_true", help="機器可讀輸出")

    p_moved = sub.add_parser("moved", help="記錄租戶已升級到 v2 且換了網址")
    _target(p_moved)
    p_moved.add_argument("--to", required=True, help="v2 的租戶網址")

    p_forget = sub.add_parser("forget", help="清掉一筆紀錄")
    _target(p_forget)

    sub.add_parser("list", help="列出本機紀錄")
    args = parser.parse_args(argv)

    try:
        if args.cmd == "list":
            tenants = load_store()["tenants"]
            if not tenants:
                print(f"（沒有紀錄：{STORE_FILE}）")
            for key in sorted(tenants):
                print(f"{key}  {describe(key, tenants[key])}")
            return 0

        base_url = _resolve_url(args)
        if args.cmd == "forget":
            print(f"✅ 已清掉 {tenant_key(base_url)} 的紀錄" if forget(base_url) else "（本來就沒有這筆紀錄）")
            return 0
        if args.cmd == "moved":
            record = declare_moved(base_url, args.to)
            print(f"✅ 已記錄：{tenant_key(base_url)} 已升級到 v2（{record['v2_url']}，{mode_label(record.get('mode'))}）")
            print(f"   之後對這個租戶的 v1 操作都會停下來。下一步：讀 {HANDOFF_DOC}")
            return EXIT_V2

        record = check(base_url, force=args.force)
        if args.json:
            print(json.dumps(dict(record, url=base_url, mode_label=mode_label(record.get("mode"))
                                  if record.get("generation") == V2 else None), ensure_ascii=False, indent=2))
        elif record.get("generation") == V2:
            print(handoff_message(base_url, record))
        else:
            print(f"{base_url}：{describe(base_url, record)}")
        return EXIT_V2 if record.get("generation") == V2 else 0
    except (ValueError, RuntimeError) as e:
        print(e if str(e).startswith("❌") else f"❌ {e}")
        return 2


if __name__ == "__main__":
    sys.exit(main())

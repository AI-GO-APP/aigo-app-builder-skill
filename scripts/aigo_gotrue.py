"""aigo_gotrue.py — App 自己跑的 GoTrue：產生 ES256 簽章金鑰、從 Supabase 搬入使用者

設計見 AI-GO `docs/specs/2026-12-11-hosted-app-external-users-design.md` §5.2、§5.4。

keygen：產生一把 ES256（P-256）私鑰，以 JWK 陣列寫進新檔（權限 600），內容就是 GoTrue 的
`GOTRUE_JWT_KEYS` 值，放進 GoTrue App 的 `env_sensitive`。檔案已存在就拒絕，不覆寫。
金鑰內容不印到畫面，只印檔案路徑與 kid。

import：讀 Supabase `auth.users` 的匯出檔，用 GoTrue admin API（`POST /admin/users`）逐一建使用者，
沿用原 `id`、`email`、`encrypted_password`（bcrypt 雜湊，送成 `password_hash`）。
- 不直接寫 `auth.users`：token 欄位是 NULL 會讓 GoTrue 回 500（spec §5.4），一律走 admin API。
- 呼叫 admin API 的 token 由本腳本用同一把 JWK 自簽：`role=service_role`、效期 5 分鐘。
- GoTrue 上已有的 email 跳過、不重建（先列出既有使用者；建立時回 `email_exists` 也算跳過）。
- 只印筆數（建立、跳過、失敗）；失敗另印列號、HTTP 狀態與 GoTrue 的 error_code。
  不印 email、雜湊、token 或回應本體。有失敗時結束碼為 1。

匯出檔格式（擇一，依副檔名判斷）：
- `.json`：物件陣列，例如 `select json_agg(u) from (select id, email, encrypted_password,
  email_confirmed_at, raw_user_meta_data from auth.users) u`
- `.csv`：有標題列，例如 `\\copy (select id, email, encrypted_password, email_confirmed_at,
  raw_user_meta_data from auth.users) to 'users.csv' csv header`
必要欄位 `id`、`email`；`encrypted_password` 空值的使用者照建、不帶雜湊（只能用 OTP／magic link 登入）。
`email_confirmed_at` 欄位存在且為空時建成未驗證；欄位不存在時一律建成已驗證。
`raw_user_meta_data` 有值時帶成 `user_metadata`。

用法：
    uv run --project scripts python scripts/aigo_gotrue.py keygen --out <新檔路徑>
    uv run --project scripts python scripts/aigo_gotrue.py import --gotrue-url https://<gotrue> \\
        --keys <keygen 產生的檔> --users <users.json|users.csv>
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import re
import sys
import time
import uuid
from pathlib import Path
from urllib.parse import urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parent))
from aigo_secrets import SecretFileError, read_secret_file  # noqa: E402

TOKEN_TTL_SECONDS = 300
ADMIN_PAGE_SIZE = 1000
LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1"}
_ERROR_CODE = re.compile(r"[a-z0-9_]{1,64}")


# ---------- keygen ----------

def generate_jwk() -> dict:
    from cryptography.hazmat.primitives.asymmetric import ec
    from jwt.algorithms import ECAlgorithm

    key = ec.generate_private_key(ec.SECP256R1())
    jwk = ECAlgorithm.to_jwk(key, as_dict=True)
    jwk.update({"kid": str(uuid.uuid4()), "alg": "ES256", "use": "sig", "key_ops": ["sign", "verify"]})
    return jwk


def keygen(out: str | os.PathLike) -> str:
    """寫 `[jwk]` 到新檔，權限 600；檔案已存在就拒絕。回傳 kid。"""
    jwk = generate_jwk()
    data = json.dumps([jwk], separators=(",", ":")).encode("utf-8")
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0)
    try:
        fd = os.open(out, flags, 0o600)
    except FileExistsError:
        raise SecretFileError(f"檔案已存在，不覆寫：{out}") from None
    try:
        if hasattr(os, "fchmod"):  # umask 不影響結果；Windows 3.12 以前沒有 fchmod
            os.fchmod(fd, 0o600)
        os.write(fd, data)
    finally:
        os.close(fd)
    return jwk["kid"]


# ---------- service_role token ----------

def load_signing_jwk(path: str | os.PathLike) -> dict:
    """讀 keygen 的檔（600），回傳第一把含 `sign` 的私鑰 JWK。錯誤訊息不含金鑰內容。"""
    raw = read_secret_file(path)
    try:
        keys = json.loads(raw)
    except json.JSONDecodeError:
        raise SecretFileError(f"金鑰檔不是 JSON：{path}") from None
    if isinstance(keys, dict):
        keys = keys.get("keys", [keys])
    for k in keys if isinstance(keys, list) else []:
        if isinstance(k, dict) and "d" in k and "sign" in k.get("key_ops", ["sign"]):
            return k
    raise SecretFileError(f"金鑰檔裡沒有可簽章的私鑰：{path}")


def service_role_token(jwk: dict, now: int | None = None) -> str:
    import jwt

    now = int(time.time()) if now is None else now
    key = jwt.PyJWK(jwk, algorithm="ES256").key
    claims = {"role": "service_role", "iat": now, "exp": now + TOKEN_TTL_SECONDS}
    headers = {"kid": jwk["kid"]} if jwk.get("kid") else None
    return jwt.encode(claims, key, algorithm="ES256", headers=headers)


# ---------- users export ----------

def read_users(path: str | os.PathLike) -> list[dict]:
    p = Path(path)
    if p.suffix.lower() == ".csv":
        with p.open(newline="", encoding="utf-8-sig") as f:
            rows = list(csv.DictReader(f))
    elif p.suffix.lower() == ".json":
        rows = json.loads(p.read_text(encoding="utf-8-sig"))
        if not isinstance(rows, list):
            raise ValueError("JSON 匯出檔要是物件陣列")
    else:
        raise ValueError("匯出檔副檔名要是 .json 或 .csv")
    return [r for r in rows if isinstance(r, dict)]


def _blank(v) -> bool:
    return v is None or (isinstance(v, str) and v.strip() == "")


def build_admin_body(row: dict) -> dict:
    """Supabase auth.users 一列 → `POST /admin/users` 的 body。缺 id／email 時丟 ValueError。"""
    if _blank(row.get("id")) or _blank(row.get("email")):
        raise ValueError("缺 id 或 email")
    body: dict = {"id": str(row["id"]).strip(), "email": str(row["email"]).strip()}
    if not _blank(row.get("encrypted_password")):
        body["password_hash"] = row["encrypted_password"]
    body["email_confirm"] = not ("email_confirmed_at" in row and _blank(row["email_confirmed_at"]))
    meta = row.get("raw_user_meta_data")
    if isinstance(meta, str) and not _blank(meta):
        meta = json.loads(meta)
    if isinstance(meta, dict) and meta:
        body["user_metadata"] = meta
    return body


# ---------- GoTrue admin API ----------

def _check_base_url(url: str) -> str:
    base = url.rstrip("/")
    parts = urlsplit(base)
    if parts.scheme == "https" or (parts.scheme == "http" and parts.hostname in LOCAL_HOSTS):
        return base
    raise ValueError("GoTrue 網址要是 https（本機測試可用 http://localhost）")


def _error_code(resp) -> str:
    try:
        data = resp.json()
    except ValueError:
        return ""
    if not isinstance(data, dict):
        return ""
    code = data.get("error_code") or ""
    # 只印 GoTrue 的固定代碼形狀；伺服器回其他字串（可能回顯請求內容）一律不印
    return code if isinstance(code, str) and _ERROR_CODE.fullmatch(code) else ""


def list_existing_emails(client, base: str) -> set[str]:
    emails: set[str] = set()
    page = 1
    while True:
        resp = client.get(f"{base}/admin/users", params={"page": page, "per_page": ADMIN_PAGE_SIZE})
        if not resp.is_success:
            raise RuntimeError(f"列出 GoTrue 既有使用者失敗：HTTP {resp.status_code} {_error_code(resp)}".rstrip())
        users = (resp.json() or {}).get("users") or []
        emails.update(str(u.get("email", "")).lower() for u in users if u.get("email"))
        if len(users) < ADMIN_PAGE_SIZE:
            return emails
        page += 1


def import_users(gotrue_url: str, jwk: dict, rows: list[dict], out=None) -> dict:
    """逐一建使用者，回傳 {created, skipped, failed}。只把筆數與失敗的列號、狀態寫到 out。"""
    import httpx

    out = out or sys.stdout
    base = _check_base_url(gotrue_url)
    headers = {"Authorization": f"Bearer {service_role_token(jwk)}"}
    issued = time.monotonic()
    counts = {"created": 0, "skipped": 0, "failed": 0}
    try:
        with httpx.Client(headers=headers, timeout=30) as client:
            existing = list_existing_emails(client, base)
            for n, row in enumerate(rows, start=1):
                try:
                    body = build_admin_body(row)
                except (ValueError, TypeError):
                    counts["failed"] += 1
                    print(f"失敗：第 {n} 筆，匯出資料缺 id／email 或 metadata 不是 JSON", file=out)
                    continue
                email = body["email"].lower()
                if email in existing:
                    counts["skipped"] += 1
                    continue
                if time.monotonic() - issued > TOKEN_TTL_SECONDS / 2:  # 效期過半就換一張
                    client.headers["Authorization"] = f"Bearer {service_role_token(jwk)}"
                    issued = time.monotonic()
                resp = client.post(f"{base}/admin/users", json=body)
                if resp.is_success:
                    counts["created"] += 1
                    existing.add(email)
                elif _error_code(resp) == "email_exists":
                    counts["skipped"] += 1
                    existing.add(email)
                else:
                    counts["failed"] += 1
                    print(f"失敗：第 {n} 筆，HTTP {resp.status_code} {_error_code(resp)}".rstrip(), file=out)
    except httpx.HTTPError:
        print("中斷：連不上 GoTrue，未顯示底層內容；已建立的使用者重跑時會跳過", file=out)
        counts["failed"] += 1
    print(f"建立 {counts['created']}、跳過 {counts['skipped']}、失敗 {counts['failed']}", file=out)
    return counts


# ---------- CLI ----------

def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="GoTrue 金鑰產生與 Supabase 使用者搬遷")
    sub = ap.add_subparsers(dest="cmd", required=True)
    k = sub.add_parser("keygen", help="產生 ES256 JWK（GOTRUE_JWT_KEYS）寫進新檔，權限 600")
    k.add_argument("--out", required=True)
    i = sub.add_parser("import", help="用 GoTrue admin API 搬入 Supabase auth.users")
    i.add_argument("--gotrue-url", required=True)
    i.add_argument("--keys", required=True, help="keygen 產生的檔")
    i.add_argument("--users", required=True, help="auth.users 匯出檔（.json 或 .csv）")
    args = ap.parse_args(argv)

    try:
        if args.cmd == "keygen":
            kid = keygen(args.out)
            print(f"已寫入 {args.out}（權限 600，kid {kid}）。檔案內容是 GOTRUE_JWT_KEYS 的值，放進 env_sensitive；不要貼進對話或 commit。")
            return 0
        jwk = load_signing_jwk(args.keys)
        rows = read_users(args.users)
        counts = import_users(args.gotrue_url, jwk, rows)
        return 1 if counts["failed"] else 0
    except (SecretFileError, ValueError, RuntimeError, OSError) as e:
        print(f"錯誤：{e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())

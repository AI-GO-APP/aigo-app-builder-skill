#!/bin/sh
# GoTrue Hosted App 範本的啟動腳本。每次啟動依序做 5 步，任一步失敗就以非 0 結束，不啟動 GoTrue。
#   1. 用 DIRECT_URL（tenant_owner）建 auth schema（已存在則略過）。
#   2. 執行 GoTrue 的 migration。
#   3. 若 20240612123726 未套用：對 16 張 auth 表 enable row level security，寫入版本號，再執行一次 migration。
#      該 migration 另外對 postgres 角色 grant，專屬資料庫沒有這個角色，所以由這裡補做不涉及角色的部分。
#   4. 收回 tenant_app 對 auth schema、表、序列、函式的全部權限。
#      每次都做：GoTrue 升級新增的表會再從 tenant_owner 的預設權限拿到授權。
#   5. 以 GOTRUE_DB_DATABASE_URL=DIRECT_URL 加 search_path=auth 啟動 GoTrue。
# 步驟 1–4 在同一把 advisory lock 內做：平台可能同時啟動 2 個實例，不鎖會讓其中一個在 migration 或 REVOKE 撞到而結束。
# 金鑰（GOTRUE_JWT_KEYS 等）只從環境變數讀。本腳本不印出連線字串。
set -eu

log() { echo "[aigo-gotrue] $*" >&2; }
die() { log "FAIL: $*"; exit 1; }

[ -n "${DIRECT_URL:-}" ] || die "DIRECT_URL is not set; bind the tenant database first"

psql_owner() { psql -X -q -At -v ON_ERROR_STOP=1 -d "$DIRECT_URL" "$@"; }

case "$DIRECT_URL" in
  *\?*) GOTRUE_DB_DATABASE_URL="${DIRECT_URL}&search_path=auth" ;;
  *) GOTRUE_DB_DATABASE_URL="${DIRECT_URL}?search_path=auth" ;;
esac
GOTRUE_DB_DRIVER=postgres
GOTRUE_DB_NAMESPACE=auth
GOTRUE_API_HOST=0.0.0.0
PORT="${PORT:-8080}"
# 專屬資料庫的 tenant_owner 連線上限是 10；不設上限時 GoTrue 在尖峰會用光，連同其他用 DIRECT_URL 的連線一起被拒。
# 2 個實例各 3 條，留給啟動中的實例與其他用途。
GOTRUE_DB_MAX_POOL_SIZE="${GOTRUE_DB_MAX_POOL_SIZE:-3}"
export GOTRUE_DB_DATABASE_URL GOTRUE_DB_DRIVER GOTRUE_DB_NAMESPACE GOTRUE_API_HOST PORT GOTRUE_DB_MAX_POOL_SIZE

# 用一條背景 psql 連線持有 session 級 advisory lock，直到步驟 4 結束。腳本中途結束時連線跟著斷，鎖自動釋放。
lock_dir="$(mktemp -d)"
mkfifo "$lock_dir/in" "$lock_dir/out"
psql_owner <"$lock_dir/in" >"$lock_dir/out" 2>&1 &
lock_pid=$!
exec 3>"$lock_dir/in" 4<"$lock_dir/out"
rm -rf "$lock_dir"
log "waiting for startup lock"
echo "SELECT 'locked:' || pg_advisory_lock(hashtext('aigo-gotrue-startup'))::text;" >&3
IFS= read -r lock_line <&4 || lock_line=""
[ "$lock_line" = "locked:" ] || die "cannot take startup lock: $lock_line"

log "step 1: create schema auth if not exists"
psql_owner <<'SQL' || die "step 1: create schema auth"
BEGIN;
CREATE SCHEMA IF NOT EXISTS auth;
REVOKE ALL ON SCHEMA auth FROM tenant_app;
COMMIT;
SQL

log "step 2: run migrations"
if auth migrate; then
  first_migrate=ok
else
  first_migrate=failed
  log "step 2: migrate failed; checking whether it stopped at 20240612123726"
fi

versions=$(psql_owner -c "SELECT
  (SELECT count(*) FROM auth.schema_migrations WHERE version = '20240427152123')
  || ',' ||
  (SELECT count(*) FROM auth.schema_migrations WHERE version = '20240612123726')") \
  || die "step 3: cannot read auth.schema_migrations"
before=${versions%,*}
target=${versions#*,}

if [ "$target" = "1" ]; then
  [ "$first_migrate" = "ok" ] || die "step 2: migrate failed for a reason other than 20240612123726"
  log "step 3: skipped (20240612123726 already applied)"
else
  [ "$before" = "1" ] || die "step 3: 20240427152123 is not applied; not patching 20240612123726"
  log "step 3: applying 20240612123726 without role grants"
  psql_owner <<'SQL' || die "step 3: patch 20240612123726"
BEGIN;
SELECT pg_advisory_xact_lock(hashtext('aigo-gotrue-20240612123726'));
DO $$
BEGIN
  IF NOT EXISTS (SELECT 1 FROM auth.schema_migrations WHERE version = '20240427152123') THEN
    RAISE EXCEPTION '20240427152123 is not applied';
  END IF;
  IF EXISTS (SELECT 1 FROM auth.schema_migrations WHERE version = '20240612123726') THEN
    RETURN;
  END IF;
  ALTER TABLE auth.schema_migrations ENABLE ROW LEVEL SECURITY;
  ALTER TABLE auth.instances ENABLE ROW LEVEL SECURITY;
  ALTER TABLE auth.users ENABLE ROW LEVEL SECURITY;
  ALTER TABLE auth.audit_log_entries ENABLE ROW LEVEL SECURITY;
  ALTER TABLE auth.saml_relay_states ENABLE ROW LEVEL SECURITY;
  ALTER TABLE auth.refresh_tokens ENABLE ROW LEVEL SECURITY;
  ALTER TABLE auth.mfa_factors ENABLE ROW LEVEL SECURITY;
  ALTER TABLE auth.sessions ENABLE ROW LEVEL SECURITY;
  ALTER TABLE auth.sso_providers ENABLE ROW LEVEL SECURITY;
  ALTER TABLE auth.sso_domains ENABLE ROW LEVEL SECURITY;
  ALTER TABLE auth.mfa_challenges ENABLE ROW LEVEL SECURITY;
  ALTER TABLE auth.mfa_amr_claims ENABLE ROW LEVEL SECURITY;
  ALTER TABLE auth.saml_providers ENABLE ROW LEVEL SECURITY;
  ALTER TABLE auth.flow_state ENABLE ROW LEVEL SECURITY;
  ALTER TABLE auth.identities ENABLE ROW LEVEL SECURITY;
  ALTER TABLE auth.one_time_tokens ENABLE ROW LEVEL SECURITY;
  INSERT INTO auth.schema_migrations (version) VALUES ('20240612123726');
END
$$;
COMMIT;
SQL
  log "step 3: run migrations again"
  auth migrate || die "step 3: migrate after patch"
fi

log "step 4: revoke tenant_app privileges on schema auth"
psql_owner <<'SQL' || die "step 4: revoke tenant_app"
BEGIN;
REVOKE ALL ON ALL TABLES IN SCHEMA auth FROM tenant_app;
REVOKE ALL ON ALL SEQUENCES IN SCHEMA auth FROM tenant_app;
REVOKE ALL ON ALL ROUTINES IN SCHEMA auth FROM tenant_app;
REVOKE ALL ON SCHEMA auth FROM tenant_app;
COMMIT;
SQL

exec 3>&- 4<&-
wait "$lock_pid" || true

log "step 5: start GoTrue on port $PORT"
exec auth serve

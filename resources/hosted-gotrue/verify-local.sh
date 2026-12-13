#!/usr/bin/env bash
# 本機驗證 GoTrue 範本（Dockerfile＋start.sh）。需要 docker。
#
# 用 PG17 模擬租戶專屬資料庫：超級使用者叫 aigo_admin，庫裡沒有 postgres 角色；
# 角色與預設權限照專屬資料庫的 bootstrap 仿製（tenant_owner NOCREATEROLE、有 CREATE ON DATABASE；
# tenant_app；NOLOGIN 的 anon／authenticated／service_role；tenant_owner 的預設權限給 tenant_app 讀寫）。
# 依序驗三種狀態：空庫（empty）、已有 public 表（imported）、對 imported 重跑（rerun）。
# 角色連線上限照平台（tenant_owner 10、tenant_app 60）。
# empty 與 rerun 同時啟動 2 個實例，驗啟動鎖：兩個都要起得來。
# 每種狀態檢查：GoTrue 啟動後 /health 回應、auth.schema_migrations 有 75 筆、tenant_app 碰不到 auth。
# 不對 host 開任何 port；容器之間走專用的 docker network。結束時清掉容器、網路與映像。
# 密碼與 JWT secret 每次執行隨機產生，不寫在腳本裡。
set -euo pipefail

HERE="$(cd "$(dirname "$0")" && pwd)"
RUN_ID="aigo-gotrue-verify-$$"
IMAGE="$RUN_ID:local"
NET="$RUN_ID-net"
PG="$RUN_ID-pg"
PG_IMAGE="postgres:17"
EXPECTED_MIGRATIONS=75

rand() { LC_ALL=C tr -dc 'A-Za-z0-9' </dev/urandom | head -c 32 || true; }
ADMIN_PW="$(rand)"
OWNER_PW="$(rand)"
APP_PW="$(rand)"
JWT_SECRET="$(rand)"

GT_CONTAINERS=("$PG")
cleanup() {
  for c in "${GT_CONTAINERS[@]}"; do docker rm -f "$c" >/dev/null 2>&1 || true; done
  docker network rm "$NET" >/dev/null 2>&1 || true
  docker image rm "$IMAGE" >/dev/null 2>&1 || true
}
trap cleanup EXIT

fail() { echo "FAIL: $*"; exit 1; }

# 以 aigo_admin 在 pg 容器內執行 SQL。第 1 個參數是資料庫名。
admin_sql() { local db="$1"; shift; docker exec -i "$PG" psql -X -q -At -v ON_ERROR_STOP=1 -U aigo_admin -d "$db" "$@"; }

docker build -q -t "$IMAGE" "$HERE" >/dev/null || fail "docker build"
docker network create "$NET" >/dev/null
docker run -d --name "$PG" --network "$NET" \
  -e POSTGRES_USER=aigo_admin -e POSTGRES_PASSWORD="$ADMIN_PW" -e POSTGRES_DB=aigo_admin \
  "$PG_IMAGE" >/dev/null

for _ in $(seq 1 60); do
  if docker exec "$PG" pg_isready -U aigo_admin -d aigo_admin >/dev/null 2>&1 \
    && admin_sql aigo_admin -c "SELECT 1" >/dev/null 2>&1; then
    break
  fi
  sleep 1
done
admin_sql aigo_admin -c "SELECT 1" >/dev/null || fail "postgres did not become ready"

[ "$(admin_sql aigo_admin -c "SELECT count(*) FROM pg_roles WHERE rolname = 'postgres'")" = "0" ] \
  || fail "simulation must not have a postgres role"

admin_sql aigo_admin <<SQL
CREATE ROLE tenant_owner LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS PASSWORD '$OWNER_PW';
CREATE ROLE tenant_app LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS PASSWORD '$APP_PW';
CREATE ROLE anon NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS;
CREATE ROLE authenticated NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS;
CREATE ROLE service_role NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS;
ALTER ROLE tenant_owner CONNECTION LIMIT 10;
ALTER ROLE tenant_app CONNECTION LIMIT 60;
GRANT tenant_owner TO aigo_admin;
SQL

# 建一顆模擬的專屬資料庫（bootstrap_database 的資料庫層設定）。
create_tenant_db() {
  local db="$1"
  admin_sql aigo_admin -c "CREATE DATABASE $db WITH TEMPLATE template0 ENCODING 'UTF8'"
  admin_sql aigo_admin <<SQL
REVOKE ALL ON DATABASE $db FROM PUBLIC;
GRANT CONNECT, TEMPORARY ON DATABASE $db TO tenant_owner, tenant_app;
GRANT CREATE ON DATABASE $db TO tenant_owner;
SQL
  admin_sql "$db" <<SQL
CREATE SCHEMA IF NOT EXISTS extensions;
GRANT USAGE ON SCHEMA extensions TO tenant_owner, tenant_app, anon, authenticated;
ALTER SCHEMA public OWNER TO tenant_owner;
GRANT USAGE ON SCHEMA public TO tenant_app, anon, authenticated;
ALTER DEFAULT PRIVILEGES FOR ROLE tenant_owner GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO tenant_app;
ALTER DEFAULT PRIVILEGES FOR ROLE tenant_owner GRANT USAGE, SELECT ON SEQUENCES TO tenant_app;
ALTER DEFAULT PRIVILEGES FOR ROLE tenant_owner GRANT EXECUTE ON FUNCTIONS TO tenant_app;
ALTER DEFAULT PRIVILEGES FOR ROLE tenant_owner GRANT USAGE ON SCHEMAS TO tenant_app;
ALTER ROLE tenant_owner IN DATABASE $db SET search_path = public, extensions;
ALTER ROLE tenant_app IN DATABASE $db SET search_path = public, extensions;
SQL
}

# 模擬「已匯入 public」：以 tenant_owner 建表與資料（匯入作業以 tenant_owner 寫入）。
import_public() {
  local db="$1"
  admin_sql "$db" <<'SQL'
SET ROLE tenant_owner;
CREATE TABLE public.notes (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  owner uuid NOT NULL,
  body text NOT NULL
);
INSERT INTO public.notes (owner, body) VALUES
  ('11111111-1111-1111-1111-111111111111', 'A-1'),
  ('22222222-2222-2222-2222-222222222222', 'B-1');
SQL
}

# 以範本映像同時啟動 N 個 GoTrue 實例，等到每個的 /health 都回應。參數：資料庫名、狀態名、實例數。
run_gotrue() {
  local db="$1" label="$2" count="$3" i name
  for i in $(seq 1 "$count"); do
    name="$RUN_ID-gotrue-$label-$i"
    GT_CONTAINERS+=("$name")
    docker run -d --name "$name" --network "$NET" \
      -e DIRECT_URL="postgres://tenant_owner:$OWNER_PW@$PG:5432/$db?sslmode=disable" \
      -e GOTRUE_JWT_SECRET="$JWT_SECRET" \
      -e GOTRUE_JWT_AUD=authenticated \
      -e GOTRUE_SITE_URL=http://localhost:3000 \
      -e API_EXTERNAL_URL=http://localhost:8080 \
      -e GOTRUE_DISABLE_SIGNUP=true \
      "$IMAGE" >/dev/null
  done
  for i in $(seq 1 "$count"); do
    name="$RUN_ID-gotrue-$label-$i"
    wait_health "$name" "$label#$i"
  done
}

wait_health() {
  local name="$1" label="$2"
  for _ in $(seq 1 90); do
    if docker exec "$name" wget -q -O /dev/null http://127.0.0.1:8080/health >/dev/null 2>&1; then
      return 0
    fi
    if [ "$(docker inspect -f '{{.State.Running}}' "$name" 2>/dev/null)" != "true" ]; then
      docker logs "$name" 2>&1 | tail -n 40
      fail "$label: GoTrue container exited"
    fi
    sleep 1
  done
  docker logs "$name" 2>&1 | tail -n 40
  fail "$label: GoTrue /health did not respond"
}

gotrue_logs() {
  local label="$1" c
  for c in "${GT_CONTAINERS[@]}"; do
    case "$c" in "$RUN_ID-gotrue-$label-"*) docker logs "$c" 2>&1 ;; esac
  done
}

stop_gotrue() {
  local label="$1" c
  for c in "${GT_CONTAINERS[@]}"; do
    case "$c" in "$RUN_ID-gotrue-$label-"*) docker rm -f "$c" >/dev/null ;; esac
  done
}

# 檢查一種狀態並印出結果列。第 3 個參數是 step 3 預期的日誌：
# applied（恰好 1 個實例補做，其餘略過）或 skipped（全部略過）。
check_state() {
  local db="$1" label="$2" step3="$3"
  local logs applied migrations denied
  logs="$(gotrue_logs "$label")"
  applied="$(grep -c "step 3: applying 20240612123726" <<<"$logs" || true)"
  case "$step3" in
    applied) [ "$applied" = "1" ] || fail "$label: step 3 applied $applied times, expected 1" ;;
    skipped) [ "$applied" = "0" ] || fail "$label: step 3 applied $applied times, expected 0" ;;
  esac

  migrations="$(admin_sql "$db" -c "SELECT count(*) FROM auth.schema_migrations")"
  [ "$(admin_sql "$db" -c "SELECT count(*) FROM auth.schema_migrations WHERE version = '20240612123726'")" = "1" ] \
    || fail "$label: version 20240612123726 must appear exactly once"

  # tenant_app 實際查 auth.users 要被拒，而且 auth 下沒有任何物件授權給 tenant_app。
  local query_err acl_count
  query_err="$(docker exec "$PG" psql -X -q -At -U tenant_app -d "$db" -c "SELECT count(*) FROM auth.users" 2>&1 || true)"
  acl_count="$(admin_sql "$db" <<'SQL'
SELECT
  (SELECT count(*) FROM pg_namespace n, aclexplode(n.nspacl) a
     WHERE n.nspname = 'auth' AND a.grantee = 'tenant_app'::regrole)
+ (SELECT count(*) FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace, aclexplode(c.relacl) a
     WHERE n.nspname = 'auth' AND a.grantee = 'tenant_app'::regrole)
+ (SELECT count(*) FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace, aclexplode(p.proacl) a
     WHERE n.nspname = 'auth' AND a.grantee = 'tenant_app'::regrole)
SQL
)"
  if grep -q "permission denied for schema auth" <<<"$query_err" && [ "$acl_count" = "0" ]; then
    denied=denied
  else
    denied="allowed(acl=$acl_count)"
  fi
  echo "$label: migrations=$migrations tenant_app_auth=$denied"
  [ "$migrations" = "$EXPECTED_MIGRATIONS" ] && [ "$denied" = "denied" ] || fail "$label"
}

create_tenant_db tenant_db_empty
run_gotrue tenant_db_empty empty 2
check_state tenant_db_empty empty applied
stop_gotrue empty

create_tenant_db tenant_db_imported
import_public tenant_db_imported
run_gotrue tenant_db_imported imported 1
check_state tenant_db_imported imported applied
stop_gotrue imported

run_gotrue tenant_db_imported rerun 2
check_state tenant_db_imported rerun skipped
[ "$(admin_sql tenant_db_imported -c "SELECT count(*) FROM public.notes")" = "2" ] || fail "rerun: public.notes changed"
stop_gotrue rerun

echo "PASS"

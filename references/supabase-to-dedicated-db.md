# Hosted App：資料庫從 Supabase 搬到 AI GO 專屬資料庫

> **適用**：Hosted App 目前用連線字串（環境變數，名稱不限）直連外接的 Supabase PostgreSQL，租戶已經開通
> AI GO 專屬資料庫（一租戶一顆 PostgreSQL 17），要把資料搬進去並讓 App 改連專屬資料庫。
> App 在**後端**用 `supabase-js`／REST（Data API）配 secret（service role）金鑰讀寫 `public` 的表，也適用：
> 先把那些呼叫改寫成直連，切換前部署上線（§2 第 10 項），其餘照本文做。
> **方向**：Supabase 的功能都換成 AI GO 的功能，最後關掉 Supabase 專案。Storage 暫留 Supabase 只是過渡，要寫明什麼時候搬走。
> App 用到 Supabase Auth 的，照 §2 第 12 項；用到 Storage、`pg_cron`、`pg_net`、Realtime 的，照 §2 第 13 項。
> **不適用**：資料要進平台表（Custom App、ERP 或其他平台功能要讀的資料，或租戶沒有專屬資料庫；`dev-rules.md` 規則 32、
> `hosted-apps.md` §7.1）；來源不是 PostgreSQL；App 用到 Supabase 的 Edge Functions，
> 或在**瀏覽器端**用 anon／publishable 金鑰直接讀寫資料（`.from(`、`.rpc(`）。瀏覽器端只用來訂閱 Realtime（`.channel(`）的不算，照 §2 第 13 項。
> 這份只搬 `public` schema 的資料（檢查方式見 §2 第 3、10 項）。用 GoTrue 的（§2 第 12 項第二種情況），`auth.users` 的使用者另照 §5.1 搬。
>
> **來源**：2026-12-03～04 一個正式租戶的實際切換（48 張表、956 萬列、封存檔 2.1 GiB，停機 84 分鐘）
> 與之前的 UAT 演練；2026-12-04 由第二個搬遷案對照後補上缺口，同日重跑一次第二個搬遷案的模擬再補，§3 第 4 項的小表數字另有一次本機測試。
> 2026-12-10 用一個 Supabase 專案在 UAT 完整模擬一次搬遷（20 張表、48 萬列），補上 §2 第 8、9 項、§3 第 1 項的例外與清理、§4 的部署時機、§5 第 6、8 步。
> 同日再用一個在後端以 Data API 讀寫的 App 模擬一次（同樣 20 張表、48 萬列），補上 §2 第 10 項與 §5 第 6 步的 `outcome_unknown`。
> 2026-12-11 用 UAT 與本機測試補上 §2 第 12、13 項：改用 AI GO 登入的 App 在 UAT 實測通過；Auth、Storage 暫留 Supabase 的做法在本機實測。
> 2026-12-14 §2 第 12 項第二種情況改成用 GoTrue 範本（`resources/hosted-gotrue/`），新增 §5.1：範本、`scripts/aigo_gotrue.py`、App 端驗證範例在本機實測，UAT 還沒有照本文跑過。
> 標「實測」的數字出自第一次切換，換一顆庫會不同。

## 目錄

- 0. 先知道的硬限制
- 1. 角色與權限
- 2. 事前盤點（不停機）——2.1 規格夠不夠、2.2 誰決定切換與通知平台
- 3. 試跑（不停機）：試匯出、清理、還原演練、估停機時間
- 4. 切換：停止與確認靜止
- 5. 切換：匯出、匯入、綁定、啟動——5.1 GoTrue：部署範本、搬使用者
- 6. 驗收
- 7. 回退
- 8. 收尾
- 9. 實際踩過的坑

## 0. 先知道的硬限制

| 限制 | 內容 |
|---|---|
| 先確認有專屬資料庫 | 只有專屬節點租戶有專屬資料庫。正式環境由平台自動開通，租戶不能自己開；免費租戶預設沒有。用 `aigo db status` 看：沒有就先問平台，不要往下做。 |
| 目標必須是空的 | `aigo db import` 只接受空的資料庫。平台自己的 `aigo_guard` schema 不算在內，`aigo db query` 看到它是正常的。匯入成功後不能再匯一次；平台沒有清空重來的入口，要重來只能關掉再重開：正式環境關掉後至少 24 小時才真正刪除，刪除後至少再過 1 小時才能重開，重開只有平台能做，30 天內最多開 5 次。 |
| 一個租戶只有一顆 | 租戶的每個 Hosted App 綁定的都是同一顆專屬資料庫，用同樣的 `tenant_app`／`tenant_owner` 身分，App 之間沒有隔離。**要搬兩個以上 App 的資料時，第一次匯入前就要規劃好**：把要搬的資料併成同一份封存檔一次匯入（例如都先還原進本機 PostgreSQL 17 的同一顆庫，再 `pg_dump -Fc` 一次），表名不能重複。第一次匯入後才想搬另一個 App 的資料，`aigo db import` 就不能用了，先問平台。 |
| 封存檔上限 | 5 GiB。用 `pg_dump -Fc`（有壓縮）。平台也收 tar，但 tar 不壓縮，同一顆庫會大好幾倍，容易超過上限。純 SQL 檔不收。 |
| 平台只注入兩個變數 | 綁定後平台注入 `DATABASE_URL` 與 `DIRECT_URL`，沒有別的名字。App 讀的是其他名稱的變數時，**要先改程式並部署**，才能切換（§2 第 5 項）。 |
| Extension 白名單 | 匯入只接受這 12 個：`pgcrypto`、`uuid-ossp`、`citext`、`pg_trgm`、`hstore`、`ltree`、`unaccent`、`btree_gin`、`btree_gist`、`vector`、`pg_bigm`、`pg_stat_statements`。用到其他的要先問平台。 |
| 匯入不給 `tenant_app` 授權、保留 RLS | 匯入後的表**沒有**給 `tenant_app` 的授權（給 Supabase 三個角色與 `PUBLIC` 的授權會帶進來，見 §3 第 1 步；匯出加了 `--no-privileges` 的不會），RLS 開關照原樣保留。不處理的話 App 會讀不到資料（§5 第 8 步）。帶 `FORCE ROW LEVEL SECURITY` 的表匯入得進去，但之後要從專屬資料庫匯出時會被拒，先在來源端取消。 |
| 起始規格固定 | 每個租戶的專屬資料庫開通時都是最小機型、20 GB 空間，連線上限 `tenant_app` 60、`tenant_owner` 10。**正式環境目前租戶不能自己升規格或加大空間**，要調整只能請平台團隊做（§2.1）。 |
| 需要停機 | 匯出前 App 必須完全停止，直到在專屬資料庫上啟動為止。 |
| 匯入不能取消 | 送出後只能等它成功或失敗。失敗會整筆回滾，庫仍是空的，可以重跑。結果是 `outcome_unknown` 時先自己查庫是不是空的（§5 第 6 步）。 |
| 唯讀查詢有時間預算 | `aigo db query` 一次呼叫總共 60 秒。大表 `count(*)` 會逾時，核對列數要用匯入報告（§5 第 7 步）。 |
| 只有平台內連得到 | 專屬資料庫沒有對外位址，平台外的程式不能用 PostgreSQL 連線直連。現在從平台外直連 Supabase 的程式，切換前要改寫（做法見 §2 第 6 項）。 |
| 沒有 Data API 的金鑰 | 專屬資料庫可以開 REST 入口，但沒有 Supabase 那種 secret／service role 或 anon 金鑰：呼叫者一律以 `authenticated` 角色執行、受授權與 RLS 限制。正式環境只開放租戶自備簽章金鑰的模式，App 要自己簽 token，每張表還要補給 `authenticated` 的授權（開著 RLS 的再加 policy）；這條路沒有實測過，本文不採用。App 綁定後拿到的是連線字串（`DATABASE_URL`），所以用 `supabase-js`／REST 讀寫的 App 要先改成直連（§2 第 10 項）。 |
| 連線字串是機密 | Supabase 連線字串只放在本機檔案（權限 600），不貼進對話、票、commit。專屬資料庫的連線字串由平台注入，租戶拿不到也不需要。 |

## 1. 角色與權限

- 停止／啟動 App：App 建立者或有 `system.admin` 的成員，用登入 session（Deploy Token 會被拒）。
- 綁定資料庫：要能管理這個 App（建立者、協作者或有 `system.admin`），另需 `hosted_apps.deploy` 與 `system.tenant_settings`；有 `system.admin` 就等於都有（§5 第 11 步）。
- `aigo db status`（不帶參數）：能用 Builder 的成員都可以看資料庫狀態（只印狀態，不印規格）。它接著查的「最近一次匯入匯出」要
  `system.admin`：沒有這個權限時，會先印出狀態，最後再報權限錯誤。
- `aigo db import`、`aigo db status --operation <id>`、`aigo db query`、`aigo db stats`、Dashboard 資料庫工作台（入口見 §5 第 8 步）：都要 `system.admin`。
  除了 `stats`，其餘也會拒絕服務帳號（service account），要用成員本人的登入 session。
- 所有 `aigo db` 指令都只接受 CLI 登入 session：環境變數 `AIGO_DEPLOY_TOKEN` 有設定（即使是空值），或目前的 Profile 存有 Deploy Token 時，都會拒絕執行。
  Profile 裡的 Deploy Token 還要給部署用時，不要登出那個 Profile，另開一個登入：

  ```bash
  aigo login --profile db --workspace <租戶子網域>
  aigo db status --profile db
  ```

  之後每個 `aigo db` 指令都帶 `--profile db`。`AIGO_DEPLOY_TOKEN` 要先 `unset`。
- CLI 登入 session 只有 60 分鐘。`aigo db` 指令遇到過期會自動續一次；續不了就要重新 `aigo login`。

## 2. 事前盤點（不停機，可提前數天做）

**資訊由 agent 代為取得，使用者只填密碼。** 來搬資料的多半不是工程師，不知道盤點要去哪裡看。
agent 不要列一張「請提供」的清單就停下來等：開始前先跟使用者說一次「我會代為操作 CLI 和你已登入的瀏覽器，
把需要的資訊拿齊；只有密碼請你自己填」，然後能查的自己查，查完說查到什麼。
真的要使用者動手時，講清楚去哪一頁、按哪個鈕、貼到哪裡。
下表的 `--profile db` 是 §1 另開的登入 Profile；沒有另開的，省略這個參數。

| 要什麼 | agent 自己拿 | 使用者要做的 |
|---|---|---|
| 哪個 App 連 Supabase | 用 §1 的登入 Profile 跑 `aigo hosted list --profile db`，再對每個 App 呼叫 `GET /api/v1/hosted-apps/{id}/runtime-settings`，**只取環境變數的名稱**（例如 `jq '.env_vars \| keys'`），不要印整個回應：沒標成機密的變數會回明文。不要呼叫 reveal。用 Deploy Token 列只會看到它綁的那一個 App，會漏。有 `SUPABASE_URL` 加一個金鑰變數（`SUPABASE_SERVICE_ROLE_KEY`、`SUPABASE_SECRET_KEY`、`SUPABASE_KEY` 這類）、沒有連線字串的，是用 Data API（§2 第 10 項） | 無 |
| 專屬資料庫狀態 | `aigo db status --profile db`（§0 第一列） | 第一次要在瀏覽器登入（§1） |
| Supabase 專案狀態、用量 | 用使用者的瀏覽器開 Supabase Dashboard 的專案首頁。只當參考，最後以第 1–3 項的查詢為準 | 在瀏覽器登入 Supabase |
| Supabase 主機、使用者、port | Dashboard 上方的 **Connect** → 選 **Session pooler**（port 5432）。直連位址預設走 IPv6，本機常連不上（2026-12 的介面） | 無 |
| Supabase 資料庫密碼 | 不讀、不印。先建好空的連線資訊檔（§3 第 1 步的 `.supa.env`，權限 600），再給使用者一行指令：從剪貼簿讀連線字串，只把密碼解碼後寫進 `PGPASSWORD`（不加引號，`--env-file` 會把引號當成密碼的一部分），畫面不印密碼。主機與 port 照上一列，不從這串取：App 用的常是 port 6543 | Supabase Dashboard 不顯示密碼。App 原本的連線變數裡通常就有：在 AI GO Dashboard 開這個 App →「環境變數」→ 該變數的眼睛圖示（讀取明文）→ 複製整串，跑 agent 給的指令，不貼進對話。**不要在 Supabase 重設密碼**，正在跑的 App 會斷線。用 Data API 的 App 沒有這個變數：先問建專案的人；真的沒人知道，才在 Supabase 的 Project Settings → Database 重設。重設前確認沒有程式用密碼連這顆庫（§2 第 6 項的排程、工具、本機腳本）。App 只用金鑰時，重設密碼應該不影響它（推論，模擬時沒有實際重設） |
| App 原始碼 | 本機與 repo 找；找不到用 `aigo hosted clone`（第 5 項） | 都找不到時，問最近一次部署這個 App 的人 |

盤點對 Supabase 只執行 SELECT。盤點發現要在來源端改的東西（搬 extension、改 policy 或預設值），是另外的變更：
會寫進正在運作的正式庫，可能弄壞沒寫 schema 的引用，要先取得 App 負責人同意、在試跑前做完。

1. **大小與表數**：`pg_database_size`、`public` 的表數、各表列數估計、**每張表的大小（`pg_total_relation_size`）與索引數**。
   匯入時間主要看大表與大表上的索引數（§3 第 4 項）。
2. **Extension**：`SELECT extname, extnamespace::regnamespace FROM pg_extension`。專屬資料庫的 extension 由平台在開通時裝在
   `extensions` schema，匯入不會替你安裝。來源的 extension 裝在 `public`（`extnamespace` 是 `public`）時，`public` 的表會
   引用 `public.<型別或函式>`，依 PostgreSQL 的規則匯入會失敗（推論，沒有實跑過）：先在來源端搬到 `extensions` schema，或請平台確認做法。
   §0 白名單的 12 個，新開通的庫都會裝好（正式環境與 UAT 相同；較早開通的庫可能少了 `pg_stat_statements`）。
   Supabase 專案預設就裝了好幾個 extension，裝了不代表 `public` 有用到。在 Supabase 上查 `public` 的表、欄位預設值、索引、
   view、trigger、policy、函式與型別實際用到哪些（函式內文裡的呼叫查不到，要另外用 `prosrc LIKE` 找）：

   ```sql
   SELECT DISTINCT e.extname
   FROM pg_depend d
   JOIN pg_depend x ON x.classid = d.refclassid AND x.objid = d.refobjid AND x.deptype = 'e'
   JOIN pg_extension e ON e.oid = x.refobjid
   LEFT JOIN pg_attrdef ad ON d.classid = 'pg_attrdef'::regclass AND ad.oid = d.objid
   LEFT JOIN pg_rewrite rw ON d.classid = 'pg_rewrite'::regclass AND rw.oid = d.objid
   LEFT JOIN pg_trigger tg ON d.classid = 'pg_trigger'::regclass AND tg.oid = d.objid
   LEFT JOIN pg_policy po ON d.classid = 'pg_policy'::regclass AND po.oid = d.objid
   LEFT JOIN pg_constraint co ON d.classid = 'pg_constraint'::regclass AND co.oid = d.objid
   LEFT JOIN pg_class r ON r.oid = coalesce(ad.adrelid, rw.ev_class, tg.tgrelid, po.polrelid, co.conrelid,
                                            CASE WHEN d.classid = 'pg_class'::regclass THEN d.objid END)
   LEFT JOIN pg_proc p ON d.classid = 'pg_proc'::regclass AND p.oid = d.objid
   LEFT JOIN pg_type ty ON d.classid = 'pg_type'::regclass AND ty.oid = d.objid
   WHERE coalesce(r.relnamespace, p.pronamespace, ty.typnamespace) = 'public'::regnamespace
   ORDER BY 1;
   ```

   再在專屬資料庫上用 `aigo db query` 查這些有沒有裝：
   `SELECT name, installed_version FROM pg_available_extensions WHERE name IN ('<名稱>', ...)`。
   沒有出現在結果裡，或 `installed_version` 是空的，都是沒裝。
   - 用到、但專屬資料庫沒裝的白名單 extension，寫進 §2.2 清單第 4 項與第 6 項，請平台在切換日之前補裝。
     平台補裝只會裝進 `extensions`，不會讓庫變成「不是空的」：判斷是否為空時，extension 本身的物件不算。
   - 沒補就匯入會失敗。用本文 `-n public` 匯出的封存檔不含 `CREATE EXTENSION`，所以會在還原時失敗：錯誤碼 `restore_failed`，
     `pg_sqlstate` 是 42704（`type "extensions.<名稱>" does not exist`）或 42883（找不到函式）。封存檔含 `CREATE EXTENSION` 時
     （例如 §0 多個 App 合併後不加 `-n` 重新匯出的），寫入前就會以 `extension_unavailable` 拒絕；extension 裝在 `public` 的是
     `extension_schema_mismatch`。都會整筆回滾、庫仍是空的，但 App 已經停了，停機會拉長。
   - 用 `SHOW` 或 `current_setting()` 查 `shared_preload_libraries` 會回 `query_sql_failed`、SQLSTATE 42501，查 `pg_settings` 會是 0 列，
     都是權限造成的，正常。有沒有裝看上面的 `installed_version` 即可。

   用到白名單以外的，寫進 §2.2 清單第 4 項問平台；
   `pg_cron` 這類 Supabase 內的排程不會跟著搬（第 13 項）。
3. **`public` 以外的東西**：匯出只帶 `public`。`auth`、`storage`、`vault` 這些 schema 每個 Supabase 專案都有，
   存在不代表有在用，要看裡面有沒有資料：`auth.users` 與 `storage.objects` 的列數、`pg_publication_tables`
   （Realtime）、有沒有外鍵從 `public` 指到其他 schema。
   - `auth.users` 不是 0，或外鍵指到 `auth.users`：照第 12 項。
   - `storage.objects` 不是 0：照第 13 項。
   - Realtime 的 publication 不是 0：照第 13 項。
   - 外鍵指到 `auth`、`storage` 以外的 schema：不適用，先停下來。
4. **RLS 與角色**。專屬資料庫也有 `anon`、`authenticated`、`service_role` 三個角色，但都不能登入，
   主要是讓匯入時給它們的授權與 policy 有對象可掛（§5 第 8 步）。例外是 `authenticated`：
   專屬資料庫的 REST 入口開啟後，用這個角色讀寫資料。App 改以 `tenant_app` 連線，它不是表的擁有者，
   所以 **RLS 開著的表會對它生效**。先查現況：

   ```sql
   SELECT c.relname, c.relrowsecurity AS rls, c.relforcerowsecurity AS force,
          (SELECT count(*) FROM pg_policy p WHERE p.polrelid = c.oid) AS policies
   FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
   WHERE n.nspname = 'public' AND c.relkind IN ('r', 'p') ORDER BY 1;
   ```

   - **RLS 開著但 0 條 policy**（Supabase 上很常見：App 用擁有者身分連線，RLS 只是擋 Data API）：
     搬過去後 `tenant_app` 每張這種表都讀到 0 列，而且不會報錯。要在啟動前處理（§5 第 8 步）。
     專屬資料庫支援 RLS：`tenant_app` 不能略過 RLS，policy 對它照常生效。
     `tenant_owner` 是表的擁有者，不受 RLS 限制，所以走 `DIRECT_URL` 的連線不會被 policy 擋。
     這裡是要做選擇，不是平台不讓租戶用 RLS。跟使用者說明時兩個選項都要講（§5 第 8 步），不要只問「要不要關掉」。
   - **RLS 開著且有 policy**：policy 會照原樣搬過去，但多半寫給 `authenticated` 等角色，對 `tenant_app` 不成立。
     要先改 App 或改 policy。
   - **引用專屬資料庫沒有的東西**：專屬資料庫沒有 Supabase 的 `auth`、`storage` 等 schema，也只有
     `anon`、`authenticated`、`service_role` 三個 Supabase 角色。`public` 裡的物件只要引用到這些以外的東西，
     依 PostgreSQL 的規則就建不起來，整筆匯入跟著失敗（2026-12-11 UAT 實測：`restore_failed`，`pg_sqlstate` 3F000，整筆回滾）。常見的是欄位預設值
     `DEFAULT auth.uid()`、policy 條件用 `auth.uid()`、指到 `auth.users` 的外鍵、查 `auth` 表的 view。兩個查詢都要是 0 列，
     不是就先在來源端改掉（引用 `auth` 的照第 12 項改）：

     ```sql
     -- policy 的對象角色不在專屬資料庫上
     SELECT tablename, policyname, roles FROM pg_policies
     WHERE schemaname = 'public'
       AND NOT roles <@ ARRAY['anon', 'authenticated', 'service_role', 'public']::name[];
     ```

     ```sql
     -- public 的表與 view 引用其他 schema 的函式、表或型別（extensions 除外）
     SELECT DISTINCT r.relname AS table_or_view,
            pg_describe_object(d.classid, d.objid, d.objsubid) AS object,
            pg_describe_object(d.refclassid, d.refobjid, 0) AS uses
     FROM pg_depend d
     LEFT JOIN pg_proc p ON d.refclassid = 'pg_proc'::regclass AND p.oid = d.refobjid
     LEFT JOIN pg_class rc ON d.refclassid = 'pg_class'::regclass AND rc.oid = d.refobjid
     LEFT JOIN pg_type rt ON d.refclassid = 'pg_type'::regclass AND rt.oid = d.refobjid
     LEFT JOIN pg_attrdef ad ON d.classid = 'pg_attrdef'::regclass AND ad.oid = d.objid
     LEFT JOIN pg_rewrite rw ON d.classid = 'pg_rewrite'::regclass AND rw.oid = d.objid
     LEFT JOIN pg_trigger tg ON d.classid = 'pg_trigger'::regclass AND tg.oid = d.objid
     LEFT JOIN pg_policy po ON d.classid = 'pg_policy'::regclass AND po.oid = d.objid
     LEFT JOIN pg_constraint co ON d.classid = 'pg_constraint'::regclass AND co.oid = d.objid
     JOIN pg_class r ON r.oid = coalesce(ad.adrelid, rw.ev_class, tg.tgrelid, po.polrelid, co.conrelid,
                                         CASE WHEN d.classid = 'pg_class'::regclass THEN d.objid END)
     WHERE r.relnamespace = 'public'::regnamespace
       AND coalesce(p.pronamespace, rc.relnamespace, rt.typnamespace)::regnamespace::text
           NOT IN ('public', 'pg_catalog', 'extensions', 'information_schema')
     ORDER BY 1, 2;
     ```

     第二個查詢不看 `extensions` schema，不在 §0 白名單內的 extension 靠第 2 項檢查。
     函式內文裡寫的 `auth.*` 查不到，匯入也不會擋，要到執行時才報錯：用
     `SELECT proname FROM pg_proc WHERE pronamespace = 'public'::regnamespace AND prosrc LIKE '%auth.%'` 找出來一起改。
   - **`force` 為 true**：匯入照樣成功，但之後要從專屬資料庫匯出時會被拒。先在來源端取消。
5. **App 怎麼用連線**：
   - 列出所有帶資料庫連線的環境變數。不只 `DATABASE_URL`，也找 `*_DATABASE_URL`、`SUPABASE_DB_URL`、
     `DIRECT_URL` 這類名字。平台只接管 `DATABASE_URL` 與 `DIRECT_URL`，**其他名字平台不會擋也不會改**，
     留著就會繼續連 Supabase。
   - **App 讀的不是 `DATABASE_URL`**（例如只讀 `MYAPP_DATABASE_URL`）：綁定不會被拒，但 App 也拿不到新連線。
     切換前要先改程式、部署一版。建議寫成「先讀原本的名字，沒有才讀 `DATABASE_URL`」：這一版在切換前照舊連
     Supabase，切換時只要刪掉原本的變數；回退時把變數寫回去就好，不必重新部署。以原本叫 `MYAPP_DATABASE_URL` 為例：

     ```js
     // Node.js
     const databaseUrl = process.env.MYAPP_DATABASE_URL || process.env.DATABASE_URL;
     if (!databaseUrl) throw new Error("no database url");
     ```

     ```python
     # Python
     database_url = os.environ.get("MYAPP_DATABASE_URL") or os.environ.get("DATABASE_URL")
     if not database_url:
         raise RuntimeError("no database url")
     ```

     兩個都沒有時要讓 App 啟動失敗，不要退回寫死的預設值。原本的變數名稱只出現在讀連線的地方，
     程式其他地方（ORM 設定檔、排程腳本）都改用讀出來的值。

     **建表、改結構的 migration 不能用這個值**，要另寫一行，備援改讀 `DIRECT_URL`：

     ```js
     // Node.js：只給 migration 用
     const migrationUrl = process.env.MYAPP_DATABASE_URL || process.env.DIRECT_URL;
     if (!migrationUrl) throw new Error("no migration database url");
     ```

     ```python
     # Python：只給 migration 用
     migration_url = os.environ.get("MYAPP_DATABASE_URL") or os.environ.get("DIRECT_URL")
     if not migration_url:
         raise RuntimeError("no migration database url")
     ```

     Prisma 的 `schema.prisma` 寫不出備援：在啟動腳本裡照同樣順序把值設進 Prisma 讀的變數，再跑 `prisma migrate deploy`。

     綁定後 `DATABASE_URL` 是 `tenant_app`，它不是表的擁有者，也不屬於 `tenant_owner`，
     用它跑 `ALTER TABLE` 會被拒。只用一個備援的話，切換前看不出問題，切換後第一次開機跑 migration 才失敗。
   - **改程式要有原始碼，而且要是線上那一版**：本機或 repo 找不到時，可以用 `aigo hosted clone <空目錄> --app <App UUID> --profile db` 從平台下載（要帶 `--app`，不帶的話是用分享連結建副本；要用登入 session，Deploy Token 不行）。
     平台給的是目前上線部署的原始碼；上線那版沒留原始碼時，給的是最新一份已驗證的，不一定是線上那版。
     回 404 `source_revision_unavailable` 表示平台上沒有這個 App 可下載的原始碼版本，只能問最近一次部署這個 App 的人。
     原因是部署時平台沒存原始碼：正式環境 2026-12-03（含）以前的部署都沒有；之後的部署，目錄裡沒有
     `.aigo/hosted.json` 時也只上傳打包檔。
     補救：請部署的人在線上那一版的原始碼目錄，用 aigo CLI 0.13.0 以上跑一次
     `aigo hosted deploy --app <App UUID>`（原本部署用的登入或這個 App 的 Deploy Token 都可以）。
     這次部署會把原始碼存上平台，之後就 clone 得到。注意三件事：
     - 這是一次正式部署，會讓那個目錄的內容上線：目錄必須就是線上那一版，部署前先取得 App 負責人同意。
     - 目錄已經綁了別的 App（有 `.aigo/hosted.json`）會被拒，換一個乾淨的目錄。
     - 之後的部署都要在這個目錄做（或照樣帶 `--app`）。換回沒有 `.aigo/hosted.json` 的目錄或 CI 部署，
       線上那版又沒有原始碼，clone 拿到的會是比線上舊的版本。

     拿到的程式要和線上部署的是同一版，太舊的話改完一部署，會蓋掉線上的新功能。**拿不到原始碼就不能切換**。
   - 綁定時要選連線字串格式：`libpq`（標準 PostgreSQL，node-postgres、psycopg 等）、`prisma`、`prisma-engine`。
     依 App 用的 driver 選。
   - 綁定後 App 以 `tenant_app` 連線（`DATABASE_URL`），建表或改結構用 `tenant_owner`（`DIRECT_URL`）。
     App 開機會跑 DDL 的，照上面 migration 那一行處理。
   - 連線數：預設上限 `tenant_app` 60、`tenant_owner` 10。App 份數 × 每份連線池大小不能超過。
6. **誰在寫這顆 Supabase**：App 本身、排程、外部 webhook、直接連 Supabase 的工具或本機腳本。
   停 App 只擋得住經過 App 的寫入，其餘要各自停。
   **專屬資料庫不能從平台外用 PostgreSQL 連線直連**：它沒有對外位址，也沒有外部帳號或 IP 白名單可以申請。
   所以在平台外直連 Supabase 的程式（公司機器上的服務、排程、本機腳本），切換後就連不到。
   這些要在切換前改成呼叫 App 的 API，或改寫成 Hosted App 跑在平台上：新的 App 也要各自綁定（§5 第 11 步），
   綁到的是同一顆。不要改用專屬資料庫的 REST 入口：它沒有可以發給機器的固定金鑰，租戶自備簽章金鑰的模式本文沒有實測（§0）。
   沒改完不能切換。要一台一台問清楚，漏掉一台還在寫 Supabase 的機器，它寫的資料就不會進專屬資料庫。
7. **部署流程會不會重設環境變數**：`aigo hosted deploy` 不送也不改環境變數，部署用的是後台當下存的設定。
   要查的是 CI 或部署腳本有沒有另外寫環境變數：若每次都寫 `DATABASE_URL`，搬完後會把舊值帶回來。先拿掉。
   也要查部署目錄（含 clone 下來的原始碼）裡的 `.env`、`.env.production` 這類檔案與 Dockerfile 的 `ENV`：
   部署會把它們一起打包。裡面有資料庫連線的先刪掉再部署，否則切換時刪了平台上的變數，App 仍會照檔案連回 Supabase。
8. **欄位上的 `pg_attver`**：至少一個 Supabase 專案（2026-12，PostgreSQL 17）的欄位帶著 `pg_attver` 這個欄位選項，
   `pg_dump` 會把它寫成 `ALTER TABLE ONLY ... ALTER COLUMN ... SET (pg_attver=...)`。標準 PostgreSQL 17 不認得它，
   還原時報 `unrecognized parameter "pg_attver"`，本機還原演練與平台匯入都會失敗。先查：

   ```sql
   SELECT c.relname, a.attname, a.attoptions
   FROM pg_attribute a JOIN pg_class c ON c.oid = a.attrelid
   WHERE c.relnamespace = 'public'::regnamespace AND a.attnum > 0 AND NOT a.attisdropped
     AND a.attoptions IS NOT NULL
   ORDER BY 1, 2;
   ```

   有任何一列的 `attoptions` 含 `pg_attver=`，封存檔就要先清理才能用（§3 第 1 項）。其他欄位選項（例如 `n_distinct`）不用處理。
9. **帶參數名或 `OUT` 參數的函式、程序**：

   ```sql
   SELECT p.oid::regprocedure AS routine, p.prokind,
          p.proacl IS NOT NULL AS has_grants,
          obj_description(p.oid, 'pg_proc') IS NOT NULL AS has_comment
   FROM pg_proc p
   WHERE p.pronamespace = 'public'::regnamespace
     AND (p.prokind = 'p'
          OR EXISTS (SELECT 1 FROM unnest(p.proargmodes) AS m WHERE m IN ('o', 'b', 'v'))
          OR EXISTS (SELECT 1 FROM unnest(p.proargnames) WITH ORDINALITY AS a(n, i)
                     WHERE n <> '' AND coalesce(p.proargmodes[i], 'i') <> 't'))
   ORDER BY 1;
   ```

   - 0 列：不用處理。
   - `prokind` 是 `p`（程序）：平台不接受程序的授權，也不接受有參數的程序的註解，會以 `toc_unparseable` 拒絕整筆匯入。
     `has_grants` 是 true 的，匯出要加 `--no-privileges`；有參數、`has_comment` 又是 true 的，要加 `--no-comments`。
   - 其他（函式）：平台在 2026-12-10 修正了「函式帶參數名或 `OUT` 參數、又有授權或註解，匯入就回 `toc_unparseable`」的問題。
     Supabase 預設會替每個函式授權，所以這類函式幾乎都會中。正式環境還沒確認上線這個修正前，照程序的做法加參數。
     要確認時問平台：「專屬資料庫匯入是否已接受函式授權裡的參數名」。
   - `--no-privileges` 的後果：Supabase 三個角色的授權不會帶進來（§3 第 1 項），`tenant_app` 的授權照樣由 §5 第 8 步補；
     函式回到 PostgreSQL 預設，`PUBLIC` 可以執行，選關掉 RLS 的照 §5 第 8 步撤掉。
     `--no-comments` 會丟掉所有註解，包括表與欄位的註解；App 讀註解的話要另外處理。
10. **App 用 Data API（`supabase-js`／REST）讀寫**：專屬資料庫沒有 Data API 的金鑰（§0），這類 App 要先改成直連 PostgreSQL，
    在 Supabase 上跑穩了才能切換。
    - **怎麼認**：`package.json` 有 `@supabase/supabase-js`（Python 是 `supabase`），程式呼叫 `createClient(...)`、`.from('<表>')`、`.rpc(...)`；
      環境變數是 `SUPABASE_URL` 加一個金鑰，沒有連線字串。
    - **金鑰在哪裡用**：只在伺服器端程式、用 secret（service role）金鑰的，照本項改寫。前端打包進瀏覽器的程式碼
      用 anon／publishable 金鑰直接讀寫的（`.from(`、`.rpc(`），靠的是 Supabase Auth 與 RLS，**不適用**，先停下來問平台。
      瀏覽器端只用 `.channel(` 訂閱 Realtime 的不在此限，照第 13 項改成連 App 的 SSE 端點。
      程式另外用到 `.auth` 的照第 12 項，用到 `.storage` 的照第 13 項。
      伺服器端用到 `.channel(`（Realtime）的也照第 13 項。用到 `.functions.invoke` 的不適用，先停下來問平台。
    - **改寫的形狀**：連線變數照第 5 項，讀 `SUPABASE_DB_URL`（新加的，連 Supabase）沒有才讀 `DATABASE_URL`；
      每個 Data API 呼叫改成一句帶參數（`$1`）的 SQL，不要把輸入接進 SQL 字串。改完可以拿掉 `@supabase/supabase-js`。

      | Data API 的寫法 | 直連的寫法 |
      |---|---|
      | `.from('t').select('a, b').eq('s', x).gte('d', y).order('id', { ascending: false }).limit(20)` | `SELECT a, b FROM t WHERE s = $1 AND d >= $2 ORDER BY id DESC LIMIT 20` |
      | 嵌入多對一的關聯：`select('id, c:customers(name, city)')` | `LEFT JOIN customers c` 再用 `json_build_object(...)` 組成物件；外鍵是空的時回 `null`（`CASE WHEN c.id IS NULL THEN NULL ELSE ... END`）。寫成 `customers!inner(...)` 的是 `INNER JOIN` |
      | 嵌入一對多的關聯：`select('id, items(sku, qty)')` | 回的是陣列：`COALESCE((SELECT json_agg(json_build_object('sku', i.sku, 'qty', i.qty)) FROM items i WHERE i.order_id = t.id), '[]')` |
      | 計算欄位：`select('days:stay_days')` | `stay_days(t) AS days`（`t` 是表的別名） |
      | `select('*', { count: 'exact', head: true })` | `SELECT count(*) FROM t` |
      | `.rpc('fn', { q }).select('id, name')` | `SELECT id, name FROM fn(q => $1)` |
      | `.upsert(row, { onConflict: 'email' }).select('id').single()` | `INSERT ... ON CONFLICT (email) DO UPDATE SET <每個送出的欄位> = EXCLUDED.<欄位> RETURNING id` |
      | `.single()`：不是剛好 1 列就是錯誤；`.maybeSingle()`：0 列回 `null`，超過 1 列是錯誤 | 看 `rows.length`，照原本程式對錯誤或 `null` 的處理回應（例如 404） |
      | 好幾個 `.insert()` 依序呼叫，各自一個請求 | 可以包在同一個交易（`BEGIN`／`COMMIT`），失敗時整筆回復 |

    - **回應格式要和原本一模一樣**：App 的前端或其他呼叫端依賴回傳的 JSON。2026-12-10 的模擬改寫後，用 node-postgres 有三處和 Data API 不同：
      - `bigint`、`numeric` 變成字串：設 `pg.types.setTypeParser(20, Number)` 與 `pg.types.setTypeParser(1700, parseFloat)`。
      - `timestamptz` 格式不同（Data API 回 `2026-01-02T03:04:05+00:00`）：在 SQL 裡寫
        `(to_json(<欄位> AT TIME ZONE 'UTC') #>> '{}') || '+00:00'`。
      - 嵌入物件的鍵順序和 `select` 裡寫的順序不同：照改寫前存下的回應，在 `json_build_object` 裡排。

      模擬的 App 沒有 `date` 與不帶時區的 `timestamp` 欄位：node-postgres 也會把它們轉成 JS 的 `Date`，輸出會依主機時區偏移，
      有的話一樣要處理。其他 driver 會有各自的差異，所以一律用下面的快照比對，不要只看程式。
    - **App 連 Supabase 用哪一串**：Supabase Dashboard 的 Connect → **Transaction pooler**（port 6543）。
      Session pooler（port 5432）連線數很少，App 長時間連著、部署時兩個實例並存會整站出錯（`hosted-apps.md` §7.3）；
      5432 只給 `pg_dump` 與本機檢查用。Transaction pooler 上帶參數的查詢可以用，具名的 prepared statement（node-postgres 的 `name:`）不行。
    - **SSL**：用 node-postgres 連 Supabase 時，在連線字串後面加 `?sslmode=require&uselibpqcompat=true`（模擬在 5432 實測連得上；6543 未實測）。
      平台綁定後注入的 `DATABASE_URL` 已經帶好 SSL 設定，不用改。
    - **RLS**：secret 金鑰不受 RLS 限制，所以這類 App 現在等於沒有 RLS。§5 第 8 步建議選「關掉 RLS」，行為和現在一樣。
    - **驗證與上線**（都在停機前，網站不停）：
      1. 改寫前，對每個只讀的網址存一份線上回應（含帶參數的查詢，例如篩選、搜尋）。回應是真實資料，
         存在 `$HOME/db-cutover/`（權限 700），§8 一起刪。
      2. 本機用改寫後的程式連 Supabase（用 5432），比對每個只讀網址的回應，要逐字相同。本機這一份只能讀：
         在程式的連線池加 `pool.on("connect", (c) => c.query("SET default_transaction_read_only = on"))`，跑一次
         `SHOW default_transaction_read_only` 確認是 `on`，並關掉開機建表、排程這類會自己寫入的程式。
         程式另外用 `new Client` 或第二個連線池的，也要加。5432 的連線很少，本機的連線池 `max` 設 2 就好。
         連線字串裡的 `options=-c default_transaction_read_only=on` 沒有用：2026-12-10 實測 Supabase 的兩個 pooler 都會忽略它。
         新增、修改這類會寫入的網址，只在 §3 的本機演練庫測，不要對正式的 Supabase 寫測試資料。
         線上資料一直在變的話，比對前重存一次第 1 點的回應。
      3. 在 App 的環境變數新增 `SUPABASE_DB_URL`（勾機密），值是上面的 Supabase 連線字串；部署改寫後的程式。
         密碼照本節開頭的表取得，只寫進檔案或剪貼簿，不貼進對話。
      4. 上線前後各存一次回應並比對（部署前用舊版重存，避免資料剛好變了），全部相同才排停機。

      切換時，§5 第 10 步把 `SUPABASE_DB_URL`、`SUPABASE_URL` 和金鑰變數一起刪掉。

11. **名稱帶空白、標點或以數字開頭的物件，以及 policy 這類物件的註解**：平台匯入前會先讀封存檔的目錄，目錄裡的名稱不加引號。
    有下面任一種，整筆匯入就回 `toc_unparseable`：
    - 空白或標點，`_` 除外；`$` 只能不在開頭。全形標點和符號（例如 `（`、`★`）也算。
    - 以數字開頭。
    - 函式名稱有英文字母、數字、`_`、`$` 以外的字，包括中文和 `é`。
    - policy、trigger、約束、rule 有註解（`COMMENT ON`），不管名稱是什麼。表、欄位、函式的註解沒有問題。

    Supabase Dashboard 的 policy 範本就會產生這種名稱，例如 `Enable read access for all users`。
    英文大小寫混用沒有問題；函式以外的物件用中文名稱也沒有問題。

    平台分兩段修正，2026-12-11 兩段都還沒上線。正式環境上線了沒，問平台這兩句：
    - 第一段：「專屬資料庫匯入是否已接受名稱帶空白或標點的 policy、trigger、約束、rule，以及它們的註解」。
    - 第二段：「專屬資料庫匯入是否已接受名稱帶空白、標點、以數字或 `$` 開頭的表、view、sequence（含 serial 欄位的）、索引、statistics、函式、型別，以及名稱有非英文字的函式」。

    沒上線的那段照下面做。兩段都上線後，種類結尾是 `!` 的列仍要處理；其他列要不要處理，問第二段時一併確認。

    先把下面的查詢存成 `$HOME/db-cutover/odd-names.sql`（§3 第 1 項還要用），對 Supabase 跑一次：

    ```sql
    WITH names(kind, obj, name) AS (
      SELECT CASE c.relkind WHEN 'i' THEN 'index' WHEN 'I' THEN 'index' ELSE 'relation' END, c.oid::regclass::text, c.relname::text
        FROM pg_class c WHERE c.relnamespace = 'public'::regnamespace
          AND NOT EXISTS (SELECT 1 FROM pg_constraint k WHERE k.conindid = c.oid AND k.contype IN ('p', 'u', 'x'))
      UNION ALL SELECT 'policy', polrelid::regclass::text, polname::text FROM pg_policy p JOIN pg_class c ON c.oid = p.polrelid WHERE c.relnamespace = 'public'::regnamespace
      UNION ALL SELECT 'trigger', tgrelid::regclass::text, tgname::text FROM pg_trigger t JOIN pg_class c ON c.oid = t.tgrelid WHERE c.relnamespace = 'public'::regnamespace AND NOT t.tgisinternal
      UNION ALL SELECT 'constraint', CASE WHEN conrelid <> 0 THEN conrelid::regclass::text ELSE contypid::regtype::text END, conname::text FROM pg_constraint
        WHERE connamespace = 'public'::regnamespace AND (conrelid <> 0 OR contypid <> 0)
      UNION ALL SELECT 'rule', ev_class::regclass::text, rulename::text FROM pg_rewrite r JOIN pg_class c ON c.oid = r.ev_class WHERE c.relnamespace = 'public'::regnamespace AND rulename <> '_RETURN'
      UNION ALL SELECT 'statistics', stxname::text, stxname::text FROM pg_statistic_ext WHERE stxnamespace = 'public'::regnamespace
      UNION ALL SELECT 'function', p.oid::regprocedure::text, proname::text FROM pg_proc p WHERE pronamespace = 'public'::regnamespace
      UNION ALL SELECT 'type', t.oid::regtype::text, typname::text FROM pg_type t WHERE typnamespace = 'public'::regnamespace AND typtype IN ('e', 'd', 'r', 'm')
      UNION ALL SELECT 'serial column', a.attrelid::regclass::text, a.attname::text FROM pg_attribute a JOIN pg_class c ON c.oid = a.attrelid
        WHERE c.relnamespace = 'public'::regnamespace AND EXISTS (SELECT 1 FROM pg_depend s
          WHERE s.refobjid = a.attrelid AND s.refobjsubid = a.attnum AND s.classid = 'pg_class'::regclass AND s.deptype = 'a'
            AND EXISTS (SELECT 1 FROM pg_class q WHERE q.oid = s.objid AND q.relkind = 'S'))
    ), flagged AS (
      SELECT kind, obj, name,
             name <> btrim(name, ' ') OR name ~ '[\x01-\x1f\x5c\x7f-\x9f\u00ad\u061c\u180e\u200b-\u200f\u2028-\u202e\u2060-\u206f\ufeff\ufff9-\ufffb\U000e0001-\U000e007f]' AS always,
             name ~ '^[0-9$]' OR name ~ '[\x01-\x23\x25-\x2f\x3a-\x40\x5b-\x5e\x60\x7b-\x9f\u00ad\u061c\u180e\u200b-\u200f\u2028-\u202e\u2060-\u206f\ufeff\ufff9-\ufffb\U000e0001-\U000e007f]' AS bad,
             name ~ '[^\x01-\x7f]' AS non_ascii
      FROM names
    )
    SELECT CASE WHEN always THEN kind || '!' WHEN bad OR kind = 'function' THEN kind ELSE kind || '?' END, obj, name
    FROM flagged WHERE bad OR non_ascii
    UNION ALL
    SELECT 'comment', pg_describe_object(d.classoid, d.objoid, d.objsubid), ''
    FROM pg_description d
    WHERE (d.classoid = 'pg_constraint'::regclass AND EXISTS (SELECT 1 FROM pg_constraint k WHERE k.oid = d.objoid AND k.connamespace = 'public'::regnamespace))
       OR (d.classoid = 'pg_policy'::regclass AND EXISTS (SELECT 1 FROM pg_policy p JOIN pg_class c ON c.oid = p.polrelid WHERE p.oid = d.objoid AND c.relnamespace = 'public'::regnamespace))
       OR (d.classoid = 'pg_trigger'::regclass AND EXISTS (SELECT 1 FROM pg_trigger t JOIN pg_class c ON c.oid = t.tgrelid WHERE t.oid = d.objoid AND c.relnamespace = 'public'::regnamespace))
       OR (d.classoid = 'pg_rewrite'::regclass AND EXISTS (SELECT 1 FROM pg_rewrite r JOIN pg_class c ON c.oid = r.ev_class WHERE r.oid = d.objoid AND c.relnamespace = 'public'::regnamespace))
    ORDER BY 1, 2, 3;
    ```

    - 0 列：不用處理。
    - 種類結尾是 `!` 的（例如 `policy!`）：名稱開頭或結尾是空白，或有 `\`、看不見的控制字元。兩段都上線後仍會被拒，不看上面兩段，照下面依種類處理。
    - 只有第一段上線：種類是 `policy`、`trigger`、`constraint`、`rule`、`comment` 的列不用處理，結尾是 `?` 的也一樣。
      結尾是 `!` 的除外。其他種類照下面做。
    - 種類結尾是 `?` 的（例如 `policy?`）：名稱有中文這類非英文的字，查詢分不出是字還是全形符號，要自己看。
      都是字（例如 `讀取自己的`）就不用處理；有全形標點或符號的，照下面兩點依種類處理，但 §3 的改名 SQL 不會改它，要自己改名。
    - 種類是 `policy`、`trigger`、`constraint`、`index`、`statistics`、`rule`：§3 第 1 項清理時在本機副本改名，不動 Supabase。
      新名稱是把半形空白、標點和 `!` 那幾種字換成 `_`，開頭是數字或 `$` 的前面加 `x_`。先在 App 程式裡搜尋每個舊名稱（例如用約束名稱判斷是哪種錯誤），
      有用到的，程式要同時認得新舊名稱，在切換前部署。
      寫在 `CREATE TABLE` 裡的 CHECK 約束也會列出來，它其實不影響匯入，跟著改名也沒關係。
    - 種類是 `comment`：§3 第 1 項清理時在本機副本刪掉這幾條註解，改名的 SQL 會一起做，不動 Supabase。
      App 讀這些註解的話要另外處理（少見）。
    - 種類是 `relation`（表、view、sequence）、`function`、`type` 或 `serial column`（結尾是 `?` 且有符號的、結尾是 `!` 的也算）：
      App 用名稱找這些物件，改名就要連程式一起改，本文沒有實測這條路。停下來問平台第二段那句話，第二段上線前不要切換。
      結尾是 `!` 的，第二段上線後也會被拒，不要切換，問平台怎麼處理。

12. **Supabase Auth**（`auth.users` 有資料、程式用 `.auth`、SQL 用 `auth.uid()`）：先分清楚使用者是誰。
    - **使用者都能成為租戶成員**（員工、經銷商、合作夥伴；`member-admin.md` §7）：改用 AI GO 登入，App 設成 internal。切換後不再用 Supabase Auth。
      要讓使用者進得了 App，切換前他們都要是租戶成員，並有能進這個 App 的角色（`member-admin.md` §7、§7.1）。
    - **有不能成為租戶成員的使用者**（例如自行註冊的學員、客戶）：改用 GoTrue 登入。GoTrue 是 Supabase Auth 的開源伺服器。
      用 `resources/hosted-gotrue/` 範本把它部署成另一個 public Hosted App，綁同一顆專屬資料庫，名單存在那顆庫的 `auth` schema。
      平台不保存、不管理這些使用者（AI-GO spec `docs/specs/2026-12-11-hosted-app-external-users-design.md`）。
      使用者用 GoTrue 的 admin API 搬過去，沿用原本的 id（uuid）與密碼雜湊：原密碼照樣能登入，App 資料裡存的使用者 id 不用換。
      App 維持 public：設成 internal 的話，這些使用者進不來。切換後不再用 Supabase Auth。
      同一個 App 裡兩種使用者都有的，本文沒有做法，先停下來問平台。
      事前要準備的見本項最後的「用 GoTrue 的事前準備」；部署範本與搬使用者在切換時做（§5.1）。

    兩種情況在資料庫裡要改的一樣：不再用 `auth.uid()`，改用下面的 `public.app_uid()`。
    它和 `auth.uid()` 一樣讀 `request.jwt.claims`，所以可以先在 Supabase 上改。照下面改，Supabase 端讀到的資料不變
    （2026-12-11 本機實測 SELECT：條件有 `OR` 的、沒有用 `auth.uid()` 的、對象是 `anon` 的 policy）。
    新增、修改、刪除沒有實測，要自己在 Supabase 上比一次：改之前，用 App 以登入與沒登入兩種身分，各新增、修改、刪除一筆測試資料，記下哪些成功、哪些被擋。
    改完再做同樣的操作，結果一樣才往下。這是正式的 Supabase 資料，只動自己建的測試資料，做完刪掉。
    在 Supabase 上改完、部署好 App 的補建程式（見下），才做 §3 的試匯出：

    ```sql
    CREATE FUNCTION public.app_uid() RETURNS uuid LANGUAGE sql STABLE AS $$
      SELECT nullif(coalesce(
        nullif(current_setting('request.jwt.claim.sub', true), ''),
        nullif(current_setting('request.jwt.claims', true), '')::jsonb ->> 'sub'), '')::uuid $$;
    ```

    - 改之前先查 `AS RESTRICTIVE` 的 policy（`pg_policies` 的 `permissive` 是 `RESTRICTIVE`）：有的話，下面的改法對它不成立，本文沒有測過，先停下來問平台。
    - 對象是 `authenticated` 的 policy（不管條件有沒有用 `auth.uid()`）：對象改成 `public`，條件前面加登入判斷 `public.app_uid() IS NOT NULL AND`，
      原條件裡的 `auth.uid()` 換成 `public.app_uid()`。有 `WITH CHECK` 的，`WITH CHECK` 也照樣改。例如
      `ALTER POLICY own_notes ON public.notes TO public USING (public.app_uid() IS NOT NULL AND (owner = public.app_uid()));`
    - 對象是 `anon` 的 policy：對象改成 `public`，條件前面加登入判斷 `public.app_uid() IS NULL AND`。
    - 對象同時有 `anon` 與 `authenticated`、或已經是 `public` 的：對象改成或維持 `public`，不加登入判斷，只把 `auth.uid()` 換掉。
    - 登入判斷一定要加。只改對象、不加的話，原本只給登入者的列在 Supabase 上會變成沒登入也讀得到。
      例如 `auth.uid() = owner OR visibility = 'members'` 的後半，沒登入的人用 anon 金鑰就讀得到（2026-12-11 本機實測）。
    - 對象留著 `authenticated` 或 `anon` 的，App 在專屬資料庫上讀到 0 列，而且不會報錯：App 用的 `tenant_app` 不是這兩個角色的成員。
    - 預設值 `DEFAULT auth.uid()` 換成 `DEFAULT public.app_uid()`。
    - 指到 `auth.users` 的外鍵：拿掉。
    - `auth.users` 上建 profile 的 trigger：App 改成在使用者第一次請求時補建（`INSERT ... ON CONFLICT DO NOTHING`）。
      補建用不受 RLS 限制的連線執行：切換前是 App 現在連 Supabase、以表的擁有者或 secret 金鑰存取的那條，切換後是 `DIRECT_URL`（`tenant_owner`）。
      App 沒有這種連線的，本文沒有給做法，先停下來問平台。
      補建只寫入下面帶入交易的那個使用者 id，不帶請求裡的其他值。補建用的連線算進 §2.1 `tenant_owner` 的連線總數。
      不要為補建新增讓使用者寫自己 profile 的 INSERT policy：加在 Supabase 上，新註冊的人就能經 Data API 自己寫入 profile，例如自己填角色。
      補建程式上線後，才拆 trigger 與它的函式。
    - 查 `auth` 表的 view、函式內文用 `auth.*` 的（第 4 項的查詢）：一起改掉。
    - policy 用 `auth.jwt()`、`auth.role()` 或 security definer 函式的：本文沒有測過，先停下來問平台。

    App 要改的：
    - 使用者請求的查詢走 `DATABASE_URL`（`tenant_app`）。不要走 `DIRECT_URL`：它是 `tenant_owner`，RLS 對它不生效。上面的 profile 補建除外。
    - 每個交易開頭帶入使用者：`SELECT set_config('request.jwt.claims', json_build_object('sub', $1)::text, true)`，`$1` 是使用者 id。
      第三個參數一定要是 `true`，只在這個交易有效。寫 `false` 時設定會留在連線上，同一條連線的下一個請求會看到上一個使用者的資料（本機實測）。
    - 用 `supabase-js` 帶使用者 session 呼叫 Data API 的（例如 `createServerClient`）：照第 10 項改寫成直連，每個查詢包在上面那種交易裡。
    - 改用 AI GO 登入的：使用者 id 讀 `X-Aigo-User-Id` 標頭（`member-admin.md` §6），App 不用自己驗 token。只認從 `$PORT` 進來的請求，同租戶互連的 18080 上不認（`hosted-apps.md` §6.1）。
      不要把這個標頭當成同一租戶各 App 之間的信任邊界。
    - 改用 GoTrue 的：App 在伺服器端用 GoTrue 的 JWKS（`https://<GoTrue 網址>/.well-known/jwks.json`）驗 `Authorization: Bearer` 的 token，
      檢查演算法（ES256）、`aud` 是 `authenticated`、沒有過期，驗過才把 `sub` 帶入交易。不要直接相信瀏覽器傳來的使用者 id。
      範本沒設 `GOTRUE_JWT_ISSUER`，GoTrue v2.197.0 簽的 token 沒有 `iss`，不要檢查 `iss`。Node.js 用 `jose` 的寫法（2026-12-14 本機實測：兩位使用者各自讀到自己的列，
      改過 `sub` 的 token 與不帶 token 都讀到 0 列，交易結束後同一條連線上的 `request.jwt.claims` 是空的）：

      ```js
      import { createRemoteJWKSet, jwtVerify } from "jose";

      // AUTH_JWKS_URL：切換前指 Supabase 專案的 JWKS，切換時改成 GoTrue 的（見下面「用 GoTrue 的事前準備」）
      const JWKS = createRemoteJWKSet(new URL(process.env.AUTH_JWKS_URL));

      async function userIdFrom(authorization) {
        if (!authorization?.startsWith("Bearer ")) return null;
        try {
          const { payload } = await jwtVerify(authorization.slice(7), JWKS, {
            algorithms: ["ES256"],
            audience: "authenticated",
          });
          return payload.sub ?? null;
        } catch {
          return null; // 驗不過就當沒登入
        }
      }

      // pool 是用 DATABASE_URL（tenant_app）建的 pg.Pool。每個請求的查詢都包在這裡面
      async function withUser(pool, userId, fn) {
        const client = await pool.connect();
        try {
          await client.query("BEGIN");
          if (userId) {
            await client.query(
              "SELECT set_config('request.jwt.claims', json_build_object('sub', $1::text)::text, true)",
              [userId],
            );
          }
          const result = await fn(client);
          await client.query("COMMIT");
          return result;
        } catch (e) {
          await client.query("ROLLBACK");
          throw e;
        } finally {
          client.release();
        }
      }
      ```

      Supabase 專案的 JWKS 裡沒有 `alg` 是 `ES256` 的金鑰（例如專案還用舊版 JWT secret 簽 HS256），切換前這段驗不過。本文沒有測過，先停下來問平台。

    改用 AI GO 登入時，使用者 id 要換成 AI GO 的。**改用 GoTrue 的不做這一段**：搬過去的使用者沿用原 id，
    App 資料裡的使用者 id 照原樣，不需要 `uid-map.csv` 與 `uid-map.sql`，§3 第 1 項也不必為了換 id 清理。
    兩種情況的差別：AI GO 登入的使用者 id 是平台發的，和 Supabase 的不同，所以要換；GoTrue 的使用者 id 就是 Supabase 原本的。
    - 用信箱對照，做一個 CSV：每列「Supabase 使用者 id,AI GO 使用者 id」，存成 `$HOME/db-cutover/uid-map.csv`（含真實資料，權限 600）。
      AI GO 的 id 用 `GET /api/v1/members` 回的 `user_id`，不是 `id`（要 `hr.member_manage`，一次最多 500 筆，用 `skip` 分頁；`member-admin.md` §2）。
    - 對不到的使用者（不是成員、信箱不同）要先決定：邀請成為成員，或刪掉他的資料。不能留著舊 id。
    - 試跑之後還有人在 Supabase 註冊的，正式匯出（§5 第 5 步）前要重做一次 CSV，把他們也加進去。
    - 只在 §3 第 1 項的本機副本換，不動 Supabase：切換前 App 仍用 Supabase Auth。把下面的 SQL 存成 `$HOME/db-cutover/uid-map.sql`，
      每個存使用者 id 的欄位寫一行 `UPDATE`。要找的欄位：第 4 項查到指到 `auth.users` 的外鍵、用 `auth.uid()` 當預設值或 policy 條件的欄位、
      App 程式寫入使用者 id 的欄位，以及用外鍵指到上面這些欄位的欄位（例如 `comments.author_id` 指到 `profiles.id`）。

      ```sql
      CREATE TEMP TABLE uid_map (old_id uuid PRIMARY KEY, new_id uuid NOT NULL UNIQUE);
      \copy uid_map FROM '/work/uid-map.csv' WITH (FORMAT csv)
      SET session_replication_role = replica;  -- 欄位之間有外鍵時，改 id 的過程不被擋
      UPDATE public.profiles t SET id = m.new_id FROM uid_map m WHERE t.id = m.old_id;
      UPDATE public.notes t SET owner = m.new_id FROM uid_map m WHERE t.owner = m.old_id;
      SET session_replication_role = origin;
      -- 每個欄位都要是 0
      SELECT 'profiles.id' AS col, count(*) AS unmapped FROM public.profiles t WHERE t.id NOT IN (SELECT new_id FROM uid_map)
      UNION ALL SELECT 'notes.owner', count(*) FROM public.notes t WHERE t.owner NOT IN (SELECT new_id FROM uid_map);
      -- 外鍵都還對得上：每個外鍵印一個結果，broken 都要是 0
      SELECT format('SELECT %L AS fk, count(*) AS broken FROM %s c WHERE %s AND NOT EXISTS (SELECT 1 FROM %s p WHERE %s)',
               k.conname, k.conrelid::regclass,
               (SELECT string_agg(format('c.%I IS NOT NULL', a.attname), ' AND ')
                  FROM unnest(k.conkey) u(n) JOIN pg_attribute a ON a.attrelid = k.conrelid AND a.attnum = u.n),
               k.confrelid::regclass,
               (SELECT string_agg(format('p.%I = c.%I', pa.attname, ca.attname), ' AND ')
                  FROM unnest(k.conkey, k.confkey) u(cn, pn)
                  JOIN pg_attribute ca ON ca.attrelid = k.conrelid AND ca.attnum = u.cn
                  JOIN pg_attribute pa ON pa.attrelid = k.confrelid AND pa.attnum = u.pn))
      FROM pg_constraint k WHERE k.contype = 'f' AND k.connamespace = 'public'::regnamespace
      \gexec
      ```

      `unmapped` 不是 0：CSV 少了人。`broken` 不是 0：漏了一個存使用者 id 的欄位。
      兩種都表示這次的副本不能用：`docker rm -f dump-clean`，補好 CSV 或 SQL 後從清理指令的第 1 行（`docker run`）重跑。

    **用 GoTrue 的事前準備**（不停機，§4 停止 App 之前做完）：
    - **為什麼要在切換時才部署**：GoTrue 啟動時會在專屬資料庫建 `auth` schema，之後那顆庫就不是空的，`aigo db import` 不能再用（§0）。
      所以順序固定：先匯入 `public`、補 GRANT（§5 第 6–8 步），再綁定、部署範本、搬使用者（§5.1）。
    - **盤點 `auth.users`**（在 Supabase 上，只讀）：

      ```sql
      SELECT count(*) AS total,
             count(*) FILTER (WHERE email IS NULL OR email = '') AS no_email,
             count(*) FILTER (WHERE encrypted_password IS NULL OR encrypted_password = '') AS no_password,
             count(*) FILTER (WHERE deleted_at IS NOT NULL OR banned_until > now()) AS deleted_or_banned,
             count(*) FILTER (WHERE raw_app_meta_data - 'provider' - 'providers' <> '{}'::jsonb) AS custom_app_meta,
             count(*) FILTER (WHERE phone IS NOT NULL AND phone <> '') AS has_phone
      FROM auth.users;
      SELECT provider, count(*) FROM auth.identities GROUP BY provider;
      SELECT count(*) AS mfa_factors FROM auth.mfa_factors;
      ```

      - `no_email` 不是 0：沒有 email 的使用者（例如只用手機）搬不了，搬遷腳本會把他們算成失敗。先停下來問平台。
      - `no_password` 不是 0：這些人會被建成沒有密碼的使用者，只能用 email 驗證碼或 magic link 登入，要有 SMTP（下面的環境變數）。
        `auth.identities` 有 `email` 以外的 provider（例如 `google`）的，用 OAuth 登入與搬 `auth.identities` 本文沒有測過，先停下來問平台。
      - `deleted_or_banned`：§5.1 第 1 步的匯出會排除這些人。搬遷腳本不帶停權狀態，不排除的話，被停權的人搬過去就能登入。
      - `custom_app_meta`、`has_phone`、`mfa_factors` 任一個不是 0：搬遷腳本只帶 id、email、密碼雜湊、email 是否驗證、`raw_user_meta_data`，
        不帶 `raw_app_meta_data`（例如存在裡面的角色）、手機號碼與 MFA。搬過去後依賴這些的權限或登入保護會不見，先停下來問平台。
    - **綁定只能選 `libpq`**：範本的啟動腳本用 `psql` 讀 `DIRECT_URL`。`prisma` 形狀的連線字串帶 `sslaccept` 參數，`psql` 不認得，啟動腳本在第 1 步之前就失敗（日誌 `FAIL: cannot take startup lock`）。
      這只限 GoTrue 那個 App 的綁定；你的 App 照第 5 項選自己的形狀。
    - **App 改成能切換驗證來源的版本，切換前部署**：App 停止後不能部署（§4 開頭），所以 App 不能在切換時才改程式。
      把驗 token 的 JWKS 網址與前端呼叫的登入服務網址做成環境變數，切換前指 Supabase，切換時（§5.1 第 6 步）改指 GoTrue，App 仍停止，不用重新部署。
      切換後 Supabase 發的 token 與 refresh token 都不能用，**所有使用者都要重新登入一次**（密碼不變）。§4 第 1 步通知使用者時一併說；
      前端拿到 401 或 refresh 失敗時要導回登入頁，不要卡在錯誤畫面。
      - 驗 token：照上面的 `jose` 寫法，`AUTH_JWKS_URL` 先設成 `https://<Supabase 專案 ref>.supabase.co/auth/v1/.well-known/jwks.json`。
        部署後在 Supabase 上用 App 登入一次，確認驗得過。
      - 前端：登入服務的網址不能在 build 時寫死（例如 `NEXT_PUBLIC_*` 會在 build 時內嵌，改環境變數要重新 build），改成執行期由 App 後端提供。
        GoTrue 的 API 直接掛在 GoTrue App 的網址下（例如密碼登入是 `POST https://<GoTrue 網址>/token?grant_type=password`，body `{"email","password"}`，回應的 `access_token` 就是上面驗的 token），
        Supabase 的 Auth 在 `https://<Supabase 專案 ref>.supabase.co/auth/v1` 下。前端用 `supabase-js` 直接連 GoTrue 範本，本文沒有測過（spec §9），要用的話在 §3 試跑時先測。
      - 前端從瀏覽器跨網域呼叫 GoTrue：v2.197.0 預設允許任何來源，也允許 `authorization`、`content-type`；
        帶 `apikey`、`x-client-info` 標頭（`supabase-js` 這類套件會帶）的預檢會被拒，要設 `GOTRUE_CORS_ALLOWED_HEADERS=apikey,x-client-info`（2026-12-14 本機以 curl 實測，沒有用瀏覽器測）。
    - **建立 GoTrue App，用另一個 Profile**：`aigo hosted create` 會把這個 App 的 Deploy Token 寫進它用的 Profile，
      那個 Profile 之後不能再跑 `aigo db` 指令（§1），停機中的 `aigo db import` 會被拒。所以另開一個只給 GoTrue 用的 Profile。UAT 只在 `aigo login` 加 `--uat`，`gotrue` Profile 就連 UAT；`create`、`deploy` 沒有 `--uat` 選項，不加：

      ```bash
      aigo login --profile gotrue --workspace <租戶子網域>
      aigo hosted create --profile gotrue --slug <slug> --name <顯示名稱> --visibility public
      ```

      之後對 GoTrue App 的 `aigo hosted` 指令都帶 `--profile gotrue`；`aigo db` 指令照 §1 用原本的 Profile，不要用 `gotrue`。
      記下 App id 與網址（`https://<slug>.deploy.ai-go.app`，以詳情頁或 `aigo hosted list --profile gotrue` 顯示的為準）。
      **還不要部署**：沒有綁定時啟動腳本第一行就因為沒有 `DIRECT_URL` 結束，部署失敗；失敗的部署可能卡住這個 App 之後的部署（spec §8，原因沒查）。
    - **產生簽章金鑰**（在 skill 目錄跑）：

      ```bash
      uv run --project scripts python scripts/aigo_gotrue.py keygen --out "$HOME/db-cutover/gotrue-jwt-keys.json"
      ```

      檔案權限 600，已存在就拒絕、不覆寫。畫面只印路徑與 kid。檔案內容是 ES256 私鑰，不貼進對話、票、commit；
      搬使用者（§5.1）與日後備份名單都要用它，切換後保留在只有自己讀得到的地方。
    - **設 GoTrue App 的環境變數**（`hosted-apps.md` §4：六欄一起送；機密的 `env_sensitive` 不給 `false`）。
      切換前就設好，可以省停機時間：還沒部署過的 App 也能存設定，`PUT` 回 `pending_first_deploy`，等第一次部署時生效（`hosted-apps.md` §4）：

      | 變數 | 值 | 機密 |
      |---|---|---|
      | `GOTRUE_JWT_KEYS` | keygen 產生的檔案的完整內容 | 是 |
      | `GOTRUE_JWT_SECRET` | 隨機 32 字元以上（例如 `openssl rand -hex 32`）。token 用 `GOTRUE_JWT_KEYS` 簽，但 v2.197.0 沒有這個變數就不啟動（2026-12-14 本機實測） | 是 |
      | `API_EXTERNAL_URL` | GoTrue App 自己的網址。沒有這個變數也不啟動（同上） | 否 |
      | `GOTRUE_JWT_AUD` | `authenticated` | 否 |
      | `GOTRUE_SITE_URL` | 你的 App 的網址。驗證信、magic link 導回這裡 | 否 |
      | `GOTRUE_URI_ALLOW_LIST` | 允許導回的網址，逗號分隔，例如 `https://<App 網址>/**` | 否 |
      | `GOTRUE_DISABLE_SIGNUP` | `true`：只收搬過去或用 admin API 建的使用者。要開放自行註冊的，先問平台 | 否 |
      | `GOTRUE_SMTP_HOST`、`GOTRUE_SMTP_PORT`、`GOTRUE_SMTP_USER`、`GOTRUE_SMTP_PASS`、`GOTRUE_SMTP_ADMIN_EMAIL`、`GOTRUE_SMTP_SENDER_NAME` | 租戶自己的寄信服務。沒有 SMTP 時不能用 email 驗證碼、magic link，也寄不了重設密碼信 | `GOTRUE_SMTP_PASS` 是 |
      | `GOTRUE_CORS_ALLOWED_HEADERS` | 只有前端會帶 `apikey`、`x-client-info` 時才設：`apikey,x-client-info` | 否 |

      不要設 `DATABASE_URL`、`DIRECT_URL`：由綁定注入（§0）。啟動腳本自己設資料庫相關的 `GOTRUE_DB_*` 與 `PORT`（預設 8080），
      不必設。`GOTRUE_DB_MAX_POOL_SIZE` 預設 3：GoTrue 最多 2 個實例，共用掉 `tenant_owner` 10 條裡的 6 條，§2.1 的連線數要算進去。
    - **要讓租戶知道的兩件事**（spec D3、D4）：
      - 關閉註冊時，用名單外的 email 申請驗證碼回 422（`otp_disabled`），名單內的回 200：別人可以用這個差別試出某個 email 是不是 App 的使用者。
        第一版接受這個風險；App 的名單本身不能外流的，先問平台。
      - 平台的匯出（`aigo db export`）只含 `public`，不含 `auth`：使用者名單不在平台的備份裡，租戶要自己用 GoTrue 的 admin API 備份（§8）。
    - **密碼登入沒有擋連續嘗試**：範本沒設 `GOTRUE_RATE_LIMIT_HEADER`，GoTrue 不知道請求來自哪個用戶端，本機對同一個帳號連錯 60 次密碼都回 400，
      沒有一次 429（2026-12-14 本機實測）。加上前一點可以先試出名單上的 email，登入的安全就只剩密碼強度。
      平台入口有沒有自己的限流、有沒有一個用戶端偽造不了的來源 IP 標頭可以設給 `GOTRUE_RATE_LIMIT_HEADER`，都沒有查證。
      UAT 演練可以先做；**正式環境切換前要先問平台**：「GoTrue 範本的密碼登入要怎麼限流（有沒有可信的來源 IP 標頭）」，依答覆設定後再切。
    - **本機演練範本**（選做，要 docker）：`bash resources/hosted-gotrue/verify-local.sh` 會用 PostgreSQL 17 模擬專屬資料庫，
      驗空庫、已匯入 `public`、重跑三種情況，結尾印 `PASS`。

13. **Storage、排程與對外呼叫**：
    - **Storage**（`storage.objects` 有資料、程式用 `.storage`）：目標是改用平台 App 檔案（`/open/storage/*`，`hosted-apps.md` §5.2）。
      把檔案搬過去、資料庫裡存的路徑換成平台回的 `file_id`，這段流程本文還沒有實測（2026-12-11），要做時先問平台。
      在那之前 Storage 暫留 Supabase，當過渡。App 在伺服器端用 secret 金鑰存取 Storage 的，資料庫搬走後照常運作
      （2026-12-11 本機對 Storage 的 REST 端點實測：上傳、下載、簽名網址、列出、公開網址、刪除的回應都相同；`supabase-js` 的 `.storage` 用的是同一組端點，沒有另外跑）。暫留時注意：
      - storage 的 policy 讀 `public` 表的（例如依 `public` 的資料決定誰能上傳）：資料庫搬走後，它讀到的是 Supabase 上停在切換當下的舊資料。
        Supabase 端收回授權或刪表後，上傳全部被拒。這種要先改成由 App 判斷、用 secret 金鑰上傳，部署好才切換。
      - §8 收尾時，Storage 還在用的金鑰不能撤銷，專案不能關。
    - **`pg_cron`**：不會跟著搬，專屬資料庫也不能裝（§0 白名單）。改成由 Custom App 的排程呼叫 Hosted App 的端點；
      這條路平台還在驗證（2026-12-11），先問平台。
    - **`pg_net`**：專屬資料庫不能裝。改成 App 自己發 HTTP 請求；Hosted App 可以連外部的公網 IPv4 位址（IPv6 不通）。
    - **Realtime**：publication 不會跟著搬，專屬資料庫上也沒有 Realtime。改成 App 自己用 SSE 加 `LISTEN/NOTIFY`，
      照 `hosted-apps.md` §7.4（2026-12-11 UAT 實測）。前端直接訂閱 Supabase 的（瀏覽器裡的 `.channel(`），改成連 App 的 SSE 端點。
      Presence 沒有做法，先問平台。
    - **Edge Functions**：本文沒有做法，不適用，先停下來問平台。

盤點結果有任何一項不確定，先停下來問，不要帶著進切換。

### 2.1 規格夠不夠：算好再請平台調整

起始規格是固定的（§0），資料量或連線數超過就要在切換**之前**請平台團隊調整。agent 不要自己找入口，
也不要叫使用者去 Dashboard 找：正式環境那裡沒有。把下面三個數字量好，連同預計切換日一起交給平台：

1. **資料量**：Supabase 上的 `SELECT pg_size_pretty(pg_database_size(current_database()))`，以及最近的成長速度。
   超過 20 GB 一定放不下；接近時也要先加大，因為匯入建索引需要額外空間。
2. **連線數**：App 份數 × 每份連線池大小，分 `tenant_app` 與 `tenant_owner` 兩條算。用 GoTrue 的（§2 第 12 項），`tenant_owner` 再加 6 條。超過 60／10 就要升機型，
   升完平台還要同步一次連線上限。
3. **負載**：有大表全表掃描、向量搜尋或長時間批次的，直接說明，讓平台判斷機型。

平台調整空間後要等一段時間才能再調，所以**至少提前一天**提出，不要排在切換當天。
平台回覆調整完成後，用 `aigo db stats` 確認空間與連線上限（它不顯示機型，機型以平台回覆為準），再進 §3。

### 2.2 誰決定切換、怎麼通知平台

- **要不要切、哪天切，由租戶決定**：負責這個 App 的成員（通常是租戶系統管理員）拍板。agent 不自己決定，
  也不因為平台回覆「規格好了」就開始。
- **平台只確認兩件事**：規格夠用（§2.1）、專屬資料庫已開通且是空的；需要補裝 extension 的也一併處理（§2 第 2 項）。平台不替租戶判斷 App 是否準備好。
- agent 在 §3 試跑完成後，填好下面的清單交給使用者，由使用者轉給平台團隊。清單不放連線字串、密碼或任何機密。

```text
【Hosted App 資料庫搬遷：切換前通知】
租戶：
App 名稱：
預計切換：YYYY-MM-DD HH:MM（台灣時間），預估停機 __ 分鐘
拍板的人：

1. 來源大小：pg_database_size = ____；public 表數 = __；最大的表 = ____（__ 個索引）
2. 連線數：tenant_app 預計 __ 條（App 份數 __ × 連線池 __）；tenant_owner 預計 __ 條
3. 負載特徵：（大表全表掃描／向量搜尋／長批次；沒有就寫「無」）
4. 用到的 extension：____（都在白名單內：是／否）
5. 試跑：-Fc 封存檔 ____ GiB，匯出 __ 分鐘；還原演練在（UAT／本機 PostgreSQL 17），還原 __ 分鐘
6. 需要平台做的事：（調整規格／加大空間／補裝 extension：____／無）
7. 回退方式：（§7 哪一列；回退值已存在本機檔案：是／否）
```

平台回覆前不要排定停機公告。

## 3. 試跑（不停機）

目的是量時間與確認做法，不是搬資料。

1. **試匯出**。用 PostgreSQL 17 的 client，走 Supabase 的 session 模式（port 5432），不要走 6543。
   連線資訊放在只有自己讀得到的檔案，用 `--env-file` 傳進容器：

   ```bash
   docker run --rm --env-file "$HOME/db-cutover/.supa.env" -v "$HOME/db-cutover:/work" postgres:17 pg_dump -Fc -n public -f /work/trial.dump
   ```

   `.supa.env` 放 libpq 認得的連線環境變數（`PGHOST`、`PGPORT`、`PGUSER`、`PGPASSWORD`、`PGDATABASE` 等），
   `chmod 600`。不要把連線字串寫在指令列上，它會留在 shell 歷史。記下耗時與檔案大小。
   不必加 `--no-owner`／`--no-privileges`，平台匯入時會這樣處理：
   - 表的擁有者一律換成 `tenant_owner`。
   - 表（含欄位層級）、sequence、function、型別、schema 上給 `anon`、`authenticated`、`service_role`、`PUBLIC` 的授權**會帶進來**（Supabase 上通常每張表都有）。
     預設權限（`ALTER DEFAULT PRIVILEGES`）不會帶；`public` schema 本身的授權由平台重設。
   - 給其他角色（例如 `postgres`、`supabase_admin`）的授權直接丟掉。
   - 給 `tenant_app` 的授權不會有，要自己補（§5 第 8 步）。

   **例外**：§2 第 9 項要求加 `--no-privileges` 或 `--no-comments` 的，試跑與正式匯出都加在 `pg_dump` 後面（例如 `pg_dump -Fc -n public --no-privileges ...`）。

   **§2 第 8 項查到 `pg_attver`、第 11 項要改名或刪註解、第 12 項要換使用者 id 的，要先清理**：在本機 PostgreSQL 17 還原一次、拿掉 `pg_attver`、改名、刪註解、換使用者 id，再重新匯出。不碰 Supabase。
   要改名或刪註解的（§2 第 11 項第一段沒上線時，只查到 `comment` 也算），先把下面的查詢存成 `$HOME/db-cutover/rename-gen.sql`，它會產生刪註解與改名的 SQL：

   ```sql
   WITH n AS (
     SELECT format('ALTER POLICY %I ON %s RENAME TO ', polname, polrelid::regclass) AS stmt, polname::text AS name
       FROM pg_policy p JOIN pg_class c ON c.oid = p.polrelid WHERE c.relnamespace = 'public'::regnamespace
     UNION ALL SELECT format('ALTER TRIGGER %I ON %s RENAME TO ', tgname, tgrelid::regclass), tgname::text
       FROM pg_trigger t JOIN pg_class c ON c.oid = t.tgrelid
       WHERE c.relnamespace = 'public'::regnamespace AND NOT t.tgisinternal AND t.tgparentid = 0
     UNION ALL SELECT format('ALTER TABLE %s RENAME CONSTRAINT %I TO ', conrelid::regclass, conname), conname::text
       FROM pg_constraint WHERE connamespace = 'public'::regnamespace AND conrelid <> 0
     UNION ALL SELECT format('ALTER DOMAIN %s RENAME CONSTRAINT %I TO ', contypid::regtype, conname), conname::text
       FROM pg_constraint WHERE connamespace = 'public'::regnamespace AND contypid <> 0
     UNION ALL SELECT format('ALTER INDEX %s RENAME TO ', c.oid::regclass), c.relname::text
       FROM pg_class c WHERE c.relnamespace = 'public'::regnamespace AND c.relkind IN ('i', 'I')
         AND NOT EXISTS (SELECT 1 FROM pg_constraint k WHERE k.conindid = c.oid AND k.contype IN ('p', 'u', 'x'))
     UNION ALL SELECT format('ALTER STATISTICS public.%I RENAME TO ', stxname), stxname::text
       FROM pg_statistic_ext WHERE stxnamespace = 'public'::regnamespace
     UNION ALL SELECT format('ALTER RULE %I ON %s RENAME TO ', rulename, ev_class::regclass), rulename::text
       FROM pg_rewrite r JOIN pg_class c ON c.oid = r.ev_class WHERE c.relnamespace = 'public'::regnamespace AND rulename <> '_RETURN'
   ), comments AS (
     SELECT CASE d.classoid
              WHEN 'pg_constraint'::regclass THEN (SELECT CASE WHEN k.conrelid <> 0
                    THEN format('COMMENT ON CONSTRAINT %I ON %s IS NULL;', k.conname, k.conrelid::regclass)
                    ELSE format('COMMENT ON CONSTRAINT %I ON DOMAIN %s IS NULL;', k.conname, k.contypid::regtype) END
                  FROM pg_constraint k WHERE k.oid = d.objoid AND k.connamespace = 'public'::regnamespace)
              WHEN 'pg_policy'::regclass THEN (SELECT format('COMMENT ON POLICY %I ON %s IS NULL;', p.polname, p.polrelid::regclass)
                  FROM pg_policy p JOIN pg_class c ON c.oid = p.polrelid WHERE p.oid = d.objoid AND c.relnamespace = 'public'::regnamespace)
              WHEN 'pg_trigger'::regclass THEN (SELECT format('COMMENT ON TRIGGER %I ON %s IS NULL;', t.tgname, t.tgrelid::regclass)
                  FROM pg_trigger t JOIN pg_class c ON c.oid = t.tgrelid WHERE t.oid = d.objoid AND c.relnamespace = 'public'::regnamespace)
              WHEN 'pg_rewrite'::regclass THEN (SELECT format('COMMENT ON RULE %I ON %s IS NULL;', r.rulename, r.ev_class::regclass)
                  FROM pg_rewrite r JOIN pg_class c ON c.oid = r.ev_class WHERE r.oid = d.objoid AND c.relnamespace = 'public'::regnamespace)
            END AS stmt
     FROM pg_description d
     WHERE d.classoid IN ('pg_constraint'::regclass, 'pg_policy'::regclass, 'pg_trigger'::regclass, 'pg_rewrite'::regclass)
   )
   SELECT stmt FROM (
     SELECT 1 AS step, stmt FROM comments WHERE stmt IS NOT NULL
     UNION ALL
     SELECT 2, stmt || quote_ident(regexp_replace(CASE WHEN name ~ '^[0-9$]' THEN 'x_' || name ELSE name END,
                                                  '[\x01-\x23\x25-\x2f\x3a-\x40\x5b-\x5e\x60\x7b-\x9f\u00ad\u061c\u180e\u200b-\u200f\u2028-\u202e\u2060-\u206f\ufeff\ufff9-\ufffb\U000e0001-\U000e007f]', '_', 'g')) || ';'
     FROM n
     WHERE name ~ '^[0-9$]' OR name ~ '[\x01-\x23\x25-\x2f\x3a-\x40\x5b-\x5e\x60\x7b-\x9f\u00ad\u061c\u180e\u200b-\u200f\u2028-\u202e\u2060-\u206f\ufeff\ufff9-\ufffb\U000e0001-\U000e007f]'
   ) s
   ORDER BY step, stmt;
   ```

   `CREATE EXTENSION` 那行換成 §2 第 2 項查到 `public` 用到的 extension（名稱有 `-` 的加雙引號，寫在 `-c "..."` 裡是 `\"uuid-ossp\"`）：

   ```bash
   docker run -d --name dump-clean --cpus=2 --memory=2g -e POSTGRES_HOST_AUTH_METHOD=trust -v "$HOME/db-cutover:/work" postgres:17
   docker exec dump-clean psql -U postgres -v ON_ERROR_STOP=1 -c "CREATE ROLE anon NOLOGIN; CREATE ROLE authenticated NOLOGIN; CREATE ROLE service_role NOLOGIN; CREATE ROLE supabase_admin NOLOGIN;" -c "CREATE DATABASE clean;"
   docker exec dump-clean psql -U postgres -d clean -v ON_ERROR_STOP=1 -c "DROP SCHEMA public;" -c "CREATE SCHEMA extensions; CREATE EXTENSION citext SCHEMA extensions;"
   docker exec dump-clean bash -o pipefail -c "pg_restore -f - /work/trial.dump | sed -E '/^ALTER TABLE ONLY .* ALTER COLUMN .* SET \(/{ /SET \(pg_attver=[0-9]+\);\$/d; s/, pg_attver=[0-9]+//g; s/pg_attver=[0-9]+, //g; }' > /tmp/clean.sql && { grep -c -E '^ALTER TABLE ONLY .* ALTER COLUMN .*pg_attver' /tmp/clean.sql || true; }"
   docker exec dump-clean psql -U postgres -d clean -v ON_ERROR_STOP=1 -1 -q -f /tmp/clean.sql
   docker exec dump-clean psql -U postgres -d clean -v ON_ERROR_STOP=1 -c "GRANT USAGE ON SCHEMA public TO PUBLIC;"
   docker exec dump-clean bash -o pipefail -c "psql -U postgres -d clean -X -At -v ON_ERROR_STOP=1 -f /work/rename-gen.sql > /tmp/rename.sql && psql -U postgres -d clean -X -q -v ON_ERROR_STOP=1 -1 -f /tmp/rename.sql && cat /tmp/rename.sql"
   docker exec dump-clean psql -U postgres -d clean -X -At -f /work/odd-names.sql
   docker exec dump-clean pg_dump -U postgres -Fc -n public -d clean -f /work/trial-clean.dump
   docker rm -f dump-clean
   ```

   - 容器剛啟動的幾秒內 `psql` 可能連不上，等一下再跑。
   - 第 4 行必須印出 0。報錯、沒印數字或不是 0，都不要往下做：不是 0 表示還有沒拿掉的 `pg_attver` 寫法。
     它只改 `ALTER TABLE ... ALTER COLUMN ... SET (...)` 這種行，表資料不會動；同一個欄位的其他選項（例如 `n_distinct`）會保留。
   - 第 6 行讓重新匯出的檔案不帶「撤掉所有角色對 `public` 的使用權」這一筆；少了它，平台匯入後 `public` 只剩明確授權的角色能用。
   - 第 7、8 行只在 §2 第 11 項要改名或刪註解時跑。第 7 行印出每一筆刪註解與改名，`RENAME TO` 後面是新名稱。
   - §2 第 12 項要換使用者 id 的，在第 6 行之後、第 7 行之前跑，最後的查詢每一列都要是 0：
     `docker exec dump-clean psql -U postgres -d clean -X -v ON_ERROR_STOP=1 -1 -f /work/uid-map.sql`
   - 有全形符號、要自己改名的（§2 第 11 項種類結尾是 `?` 的），在第 7 行之後、第 8 行之前跑，例如：
     `docker exec dump-clean psql -U postgres -d clean -v ON_ERROR_STOP=1 -c 'ALTER POLICY "全形（讀）" ON public.notes RENAME TO 全形_讀;'`
   - 第 8 行只能剩種類結尾是 `?`、而且名稱都是字的列。有其他列表示還有名稱沒改到，不要往下做。
     §2 第 11 項兩段都上線後，平台確認不用處理的列也可以留著。
     §2 第 11 項第一段已上線的，`policy?`、`trigger?`、`constraint?`、`rule?` 的列有全形符號也可以留著。
   - 第 7 行報 `already exists`：兩個舊名稱改完撞名（例如 `own notes` 和 `own-notes`）。刪掉容器從頭再跑，
     跑第 7 行之前先自己把其中一個改成別的名稱（例如 `ALTER POLICY "own-notes" ON public.notes RENAME TO own_notes_2;`）。
   - 第 5 行報 `role "<名稱>" does not exist`：封存檔裡的授權用到其他 Supabase 角色。在第 2 行補一個 `CREATE ROLE <名稱> NOLOGIN;`，刪掉容器從頭再跑。
   - 之後的檢查、還原演練與匯入都用清理後的檔案。正式匯出時同樣要做一次（§5 第 5 步），所以清理的時間要算進停機時間（第 4 項）。
   - 容器裡是真實資料，做完一定要 `docker rm -f`。
2. **檢查封存檔**：`pg_restore -l trial.dump` 的 `TABLE` 數要等於盤點的表數；有分割表時 `TABLE DATA`
   會比 `TABLE` 少（分割母表沒有資料列），這是正常的。
3. **還原演練：至少要有一種，兩種都沒做就不切換。**
   - **有 UAT**：在 UAT 完整演練一次 §4 到 §6，包含「停止 → 拿掉變數 → 綁定 → 啟動」。
     UAT 也要先有專屬資料庫，開通要請平台做。
   - **沒有 UAT（一般租戶都沒有）**：在本機 PostgreSQL 17 還原試跑的封存檔。目的有四：確認封存檔還原得起來、
     量還原時間、親眼看到「RLS 開著但 0 條 policy」的表讓非擁有者讀到 0 列，並試跑 §5 第 8 步的 SQL。容器不對外開 port：

     ```bash
     docker run -d --name cutover-rehearsal --cpus=2 --memory=1g -e POSTGRES_HOST_AUTH_METHOD=trust -v "$HOME/db-cutover:/work" postgres:17
     docker exec cutover-rehearsal psql -U postgres -c "CREATE ROLE tenant_owner NOLOGIN; CREATE ROLE tenant_app NOLOGIN; CREATE ROLE anon NOLOGIN; CREATE ROLE authenticated NOLOGIN; CREATE ROLE service_role NOLOGIN;" -c "CREATE DATABASE rehearsal;" -c "GRANT CREATE ON DATABASE rehearsal TO tenant_owner;"
     docker exec cutover-rehearsal psql -U postgres -d rehearsal -c "DROP SCHEMA public;"
     time docker exec cutover-rehearsal pg_restore -U postgres -d rehearsal --role=tenant_owner --no-owner --no-privileges --exit-on-error /work/trial.dump
     docker exec cutover-rehearsal psql -U postgres -d rehearsal -c "SET ROLE tenant_owner" -c "GRANT USAGE ON SCHEMA public TO PUBLIC; GRANT ALL ON ALL TABLES IN SCHEMA public TO anon, authenticated, service_role; GRANT ALL ON ALL SEQUENCES IN SCHEMA public TO anon, authenticated, service_role;"
     ```

     容器剛啟動的幾秒內 `psql` 可能連不上，等一下再跑。先刪掉空的 `public` 是因為封存檔裡自帶 `CREATE SCHEMA public`。
     - `--role=tenant_owner` 讓還原出來的東西都屬於 `tenant_owner`，跟平台匯入的結果一樣，第 8 步的 SQL 才能用同一個身分試跑。
     - `--cpus=2 --memory=1g` 是照專屬資料庫的起始規格（db.t4g.micro，2 vCPU、1 GiB 記憶體）限制容器，量到的還原時間給第 4 項用。
     - 最後一行補回平台匯入後大致會有的授權：所有角色都能用 `public` schema，Supabase 三個角色對每張表與 sequence 都有授權。
       本機用 `--no-privileges` 還原，這些授權要自己補；實際帶進來的授權以 Supabase 上的為準。

     - 還原報 `schema "extensions" does not exist` 或找不到函式：Supabase 把 extension 放在 `extensions` schema，
       `-n public` 的封存檔不含它們。把 `rehearsal` 資料庫刪掉重建（`DROP DATABASE`、`CREATE DATABASE`、
       `GRANT CREATE ON DATABASE rehearsal TO tenant_owner` 各用一個 `-c`），
       `DROP SCHEMA public` 時一起跑 `CREATE SCHEMA extensions AUTHORIZATION tenant_owner; CREATE EXTENSION <名稱> SCHEMA extensions;`，
       再還原一次。名稱有 `-` 的要加雙引號，寫在 `-c "..."` 裡是 `\"uuid-ossp\"`。
       用到的 extension 要確認在 §0 白名單內，並寫進 §2.2 清單第 4 項；照 §2 第 2 項查專屬資料庫有沒有裝，沒裝的寫進第 6 項。`postgres:17` 映像檔沒有 `vector` 與 `pg_bigm`：
       用到 `vector` 改用 `pgvector/pgvector:pg17` 映像檔；用到 `pg_bigm` 的，本機演練做不了，要走 UAT。
     - 本機有 `postgres` 角色，裝得到的 extension 也可能跟專屬資料庫不同，所以 §2 第 4 項「引用專屬資料庫沒有的東西」在本機**不一定會失敗**。
       那一項以該處的查詢為準。
     - 表數：`SELECT count(*) FROM pg_tables WHERE schemaname = 'public'` 要等於盤點的表數。
     - RLS：挑一張盤點時「RLS 開著、0 條 policy」的表，先 `GRANT SELECT ON public.<表> TO tenant_app;`，再
       `SET ROLE tenant_app; SELECT count(*) FROM public.<表>;`，應該是 0。照 §5 第 8 步的決定處理後再查一次，要等於原本列數。
     - 試跑第 8 步：把要用的 SQL 存成 `$HOME/db-cutover/step8.sql`，用 `tenant_owner` 身分在一個交易裡跑：

       ```bash
       docker exec cutover-rehearsal psql -U postgres -d rehearsal -v ON_ERROR_STOP=1 -1 -c "SET ROLE tenant_owner" -f /work/step8.sql
       ```

       跑完用 §6 的檢查核對：`tenant_app` 權限的查詢直接跑；`information_schema` 那兩項要先 `SET ROLE tenant_owner`（原因見 §6）。不要用 `ALTER ... OWNER` 自己改擁有者來模擬：
       跟表綁在一起的 sequence 不能單獨改擁有者，會報 `cannot change owner of sequence`。
     - 本機的還原時間只能當**下限**：就算限制了 CPU 與記憶體，本機的磁碟與單核速度通常仍比起始機型快。估停機時間時要再加寬（第 4 項）。
     - 做完 `docker rm -f cutover-rehearsal`，裡面是真實資料。
   - 手上沒有資料庫密碼時，`supabase db dump` 可以先拿到純 SQL 檔來看結構與估大小；純 SQL 檔不能拿來匯入，
     也不能拿來做上面的還原演練。
4. **估停機時間**＝停止等待（最多 15 分鐘）＋匯出＋清理（第 1 項，要清理的才有）＋上傳與匯入＋啟動與驗收。
   匯入時間主要花在建索引。建一個索引要掃過整張表再排序，所以花多久看**那張表多大**，不是看索引有幾個：
   - 實測（第一次切換）：一張 62 個索引的大表，每個索引 42–80 秒，光這張就 40 多分鐘；整體 2.1 GiB 匯入 54 分鐘，匯出只要 6 分鐘。
     那張表的大小沒有記錄。
   - 小表：本文件作者在本機照第 3 項的起始規格限制測過 1 張 100 萬列、1 個索引的表，加上 60 張各 1 萬列、共 268 個索引的表，
     整段還原約 1.5 秒。這個數字不能直接拿來估，但可以看出小表的索引不能套用每個 42–80 秒。
     把 42–80 秒乘上全部的索引數，會把小表也當成大表，估出好幾個小時。

   估法：
   - 有 UAT 演練就以 UAT 量到的為準。
   - 只有本機還原時，本機量到的還原時間是**下限**，不能直接當停機時間。專屬資料庫還會慢在這些地方：起始機型是可累積
     CPU 點數的機型，2 vCPU 不保證一直跑滿；平台的匯入在一個交易裡跑，最後還會逐表數列數核對。
   - 照 §2 第 1 項的大小排序，最大的幾張表跟其他表差好幾倍、而且索引很多的，另外用「這幾張表的索引數 × 42–80 秒」核對，
     取兩者較大的。
   - 沒有足夠的案例算出固定倍數。跟使用者說時講清楚是估計，預留的停機時段要比估計寬，並事先約好：
     超過預留時段還沒匯入完，就照 §7 回退。
   - 不要用檔案大小估。

試跑的封存檔含真實資料，用完就刪。

## 4. 切換：停止與確認靜止

每一步做完、驗過，才做下一步。

**App 停止後不能部署**：部署、重新部署、重啟都會回 409 `hosted_app_stopped`，要先啟動。
所以切換需要的程式改動（§2 第 5 項的變數備援、§2 第 10 項的 Data API 改寫、§5 第 8 步選在 App 開機時授權的程式）都要在第 3 步**之前**部署上線，
並確認它在 Supabase 上照常運作。停止後才發現要改程式，只能先啟動舊版再部署，中間網站會開得起來但讀不到資料。

1. **通知使用者，停掉 App 以外的寫入來源**（§2 第 6 項）。暫停自動部署。改用 GoTrue 的（§2 第 12 項），通知裡說明切換後要重新登入一次、密碼不變。
2. **記下回退用的值**：把現在的資料庫連線變數的值存到本機檔案（權限 600），另存一份環境變數的名稱清單。
   機密變數在 Dashboard 是遮罩的，要用環境變數頁的顯示功能或 `POST /api/v1/hosted-apps/{id}/runtime-settings/reveal`
   取值；值只寫進檔案，不要印在對話或終端機輸出裡。
3. **停止 App**（Dashboard 的 App 詳情頁，或 `POST /api/v1/hosted-apps/{id}/stop`）。
   - 網址會立刻回 403。
   - **但舊的執行個體可能還活著**，最多約 15 分鐘（實測 13 分鐘），這段時間它的排程還在寫 Supabase。
4. **確認真的靜止**。在 Supabase 上執行（只讀），相隔至少 1 分鐘跑兩次：

   ```sql
   SELECT sum(n_tup_ins + n_tup_upd + n_tup_del) FROM pg_stat_user_tables WHERE schemaname = 'public';
   ```

   兩次數字必須相同。數字還在變就繼續等，或回頭找還有誰在寫。
   `pg_stat_activity` 只能當輔助：App 走 Supabase 連線池時，所有連線都顯示成連線池自己，分不出是誰。
   等多久不一定：實測有 1 分鐘內就停的，也有 13 分鐘的。以數字為準，不要以時間為準。
   **數字沒停就不要匯出**：匯出之後才寫進 Supabase 的資料不會出現在新庫。把這個數字記下來，§6 還要用。

## 5. 切換：匯出、匯入、綁定、啟動

5. **正式匯出**：同 §3 的指令（含第 1 項的例外與清理；§2 第 12 項換使用者 id 的，CSV 先照該項更新），換檔名：匯出成 `final.dump`，要清理的把清理指令裡的 `trial` 換成 `final`，產出 `final-clean.dump`。完成後對要匯入的那個檔案（清理過的是 `final-clean.dump`）`pg_restore -l` 再核一次表數，確認檔案 ≤ 5 GiB。
6. **匯入**：

   ```bash
   aigo db import --yes "$HOME/db-cutover/final.dump"
   ```

   有清理過的改用這一行：

   ```bash
   aigo db import --yes "$HOME/db-cutover/final-clean.dump"
   ```

   - 不加 `--yes` 時 CLI 會問「確定匯入？[y/N]」。在 Claude Code 對話框用 `!` 執行的指令答不了這個問題，CLI 會當成取消，什麼都沒匯入。
     agent 請使用者執行時，給加了 `--yes` 的那一行。
   - 回 `toc_unparseable`：多半是 §2 第 9 項的函式或程序，或第 11 項名稱帶空白、標點的物件與 policy 這類物件的註解。整筆回滾、庫仍是空的；照該項處理後重新匯出再匯入，App 繼續維持停止。
   - 記下 operation id。用 `aigo db status --operation <id>` 看進度，等到 `succeeded`。
   - 失敗：整筆回滾，庫仍是空的。讀失敗原因，修正後可重跑；決定不做就直接跳到「回退」。
   - 回 `outcome_unknown`：平台不知道匯入有沒有寫進去（例如平台元件剛好在更新，建立匯入工作時連線中斷）。
     匯入在單一交易裡還原，庫只會是空的或資料完整，不會只有一半。**App 維持停止，不要先回退**，自己查：
     1. `aigo db status --operation <id>` 不再顯示「執行環境清理中」。
     2. 查 `public` 有幾張表：

        ```bash
        aigo db query "SELECT count(*) FROM pg_tables WHERE schemaname = 'public'"
        ```

     3. 是 0：直接用同一行指令再匯入一次。平台寫入前會再確認庫是空的，不是空的就以 `target_not_empty` 拒絕，不會寫兩次。
        CLI 印的「不要重新執行同一作業」不影響這個做法。再匯入一次仍不是 `succeeded`，就停下來找平台，不要反覆重跑。
     4. 和封存檔的表數相同：匯入其實成功了，照第 7 步核對列數；匯入報告是空的，就對每張表 `count(*)`，大表逾時的請平台提供列數。
     5. 介於兩者之間：不應該發生，停下來找平台。
7. **核對列數**：平台的匯入報告有逐表列數，但 `aigo db status --operation <id>` 目前只印表名、不印列數，也沒有 `--json`。
   逐表列數有兩種拿法：用 `system.admin` 成員的登入 session 呼叫
   `GET /api/v1/tenant/compute/database/transfers/{operation_id}`，回應的 `report.tables[].rows` 就是逐表列數；`report` 是空的就請平台提供。先確認表名清單與盤點一致。
   和 Supabase 上的逐表 `count(*)` 比對，必須完全相同（分割母表在 Supabase 會多算一行，等於各分割的總和）。
   不同就停下來，不要往下。
8. **授權與 RLS**（App 啟動前一定要做完）。匯入後的表屬於 `tenant_owner`，`tenant_app` 自己沒有任何授權（只有所有角色共有的 `PUBLIC` 授權）。兩種做法擇一：
   - App 自己在開機時用 `DIRECT_URL`（`tenant_owner`）授權。來源那次切換是這樣做的。
     這段程式要在 §4 第 3 步停止 App **之前**部署（停止後不能部署），所以它會先在 Supabase 上跑：
     用下面的寫法包起來，只有以 `tenant_owner` 連線時才執行，在 Supabase 上直接跳過。每次開機都會跑，內容要能重複執行（下面的 SQL 可以）：

     ```sql
     DO $$
     BEGIN
       IF current_user <> 'tenant_owner' THEN
         RETURN;
       END IF;
       -- 這裡放下面的 GRANT，以及選關掉 RLS 時的 ALTER TABLE 與 REVOKE
     END
     $$;
     ```

   - 在 Dashboard 的資料庫工作台用 SQL Migration 執行。左側選單沒有「資料庫工作台」：從「系統與維運管理 → 資源用量分析」的
     「運算資源」分頁，在專屬資料庫卡片按「開啟資料庫工作台」，再切到「SQL Migration」分頁；或直接開
     `https://<租戶子網域>.ai-go.app/dashboard/ai-apps/database`。按鈕只有 `system.admin` 看得到，資料庫不能用工作台時也不會出現。
     它以 `tenant_owner` 身分、在一個交易裡執行整段 SQL，不過濾指令，所以 GRANT 與關閉 RLS 都能跑；
     整段最多 256 KiB、時限約 30 分鐘，不能寫 `BEGIN`／`COMMIT`。
     同一個版本號送不同內容會被拒。CLI 的 `aigo db query` 只能唯讀查詢，不能跑這段。
     這條路在來源的切換中沒有實際用過。

   ```sql
   GRANT USAGE ON SCHEMA public TO tenant_app;
   GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO tenant_app;
   GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO tenant_app;
   GRANT EXECUTE ON ALL FUNCTIONS IN SCHEMA public TO tenant_app;
   ```

   §2 第 4 項查到「RLS 開著但 0 條 policy」的表，在這一步決定怎麼處理。專屬資料庫支援 RLS（對 `tenant_app` 生效），
   兩個做法都可以，由使用者選。跟不是工程師的使用者說明時，兩個都講，各自講清楚後果：

   | 做法 | 結果 | 適合 |
   |---|---|---|
   | **關掉 RLS** | 行為和現在一樣：App 現在用擁有者身分連線，這些表的 RLS 本來就沒有作用。之後誰能看哪些資料完全由 App 決定 | App 現在用擁有者身分連線、也沒打算讓資料庫替它擋資料。這種情況建議選這個 |
   | **保留 RLS，補 policy** | 資料庫按 policy 替 App 擋資料。要寫給 `tenant_app` 的 policy，App 每個請求都要告訴資料庫目前是哪個使用者：在交易裡執行 `set_config('request.jwt.claims', ..., true)`（`true` 表示只在這個交易有效；用 `false` 會留在連線池的連線上，下一個請求會變成上一個使用者），policy 用 `public.app_uid()` 比對（寫法見 §2 第 12 項）。`tenant_owner` 不受 policy 限制 | 本來就需要資料庫層的資料列權限。工作量大，要改 App |

   選關掉的話，同一段 SQL 也要撤掉匯入帶進來給 Supabase 三個角色的授權。
   App 不用這三個角色，但專屬資料庫的 REST 入口用 `authenticated`：RLS 關掉後還留著這些授權，
   日後把 `public` 開放給 REST 入口時，這些表的每一列都讀得到。撤掉後 REST 入口直接讀不到這些表，日後要用時再針對它設計授權。
   function 的 `EXECUTE` 預設授給 `PUBLIC`，所以要連 `PUBLIC` 一起撤；`tenant_app` 在上面已經另外授權，不受影響：

   ```sql
   ALTER TABLE public.<表> DISABLE ROW LEVEL SECURITY;   -- 每張「RLS 開著但 0 條 policy」的表各一行
   REVOKE ALL ON ALL TABLES IN SCHEMA public FROM anon, authenticated, service_role;
   REVOKE ALL ON ALL SEQUENCES IN SCHEMA public FROM anon, authenticated, service_role;
   REVOKE EXECUTE ON ALL FUNCTIONS IN SCHEMA public FROM PUBLIC, anon, authenticated, service_role;
   ```

   這段只撤現有的 function。之後新建的 function 照 PostgreSQL 預設又會授 `EXECUTE` 給 `PUBLIC`，
   要開放 REST 入口前再檢查一次。

   選哪一個都要使用者明確同意。關掉 RLS 等於存取控制全交給 App。
   之後新建的表不用再授權：`tenant_owner` 建的物件預設就會給 `tenant_app`。
9. **再確認一次靜止**：§4 第 4 步的數字必須和匯出前相同。
10. **拿掉環境變數**：從 App 的環境變數刪除 §2 第 5 項找到的所有資料庫連線變數。用 Data API 的 App，`SUPABASE_URL` 與金鑰變數一起刪（§2 第 10 項）。
   - 平台在 App 還有 `DATABASE_URL` 或 `DIRECT_URL` 時會拒絕綁定。其他名字平台不檢查，漏刪不會有任何提示。
   - 用 API 改時注意 `PUT runtime-settings` 是整份取代：先 `GET` 整份，只刪這幾個名字，其餘原樣送回；
     機密值送回遮罩代表保留。送出後再 `GET` 比對。用 Dashboard 的環境變數頁改則沒有這個問題。
11. **綁定專屬資料庫**：Dashboard 選連線格式（§2 第 5 項），或
    `PUT /api/v1/hosted-apps/{id}/database-binding`，body `{"url_shape":"libpq"}`。
    回 `tenant_database_not_ready` 表示匯入作業還在收尾，等一下再試。
    綁定的帳號要同時符合兩件事，否則會被拒：
    - 權限：`hosted_apps.deploy` 與 `system.tenant_settings`。有 `system.admin` 就等於兩個都有（擁有者角色只列這一個）。
    - 能管理這個 App：App 的建立者、協作者，或有 `system.admin`。不符合時回 404「Hosted App 不存在」，不是權限錯誤。

    切換前先查：用同一個登入身分呼叫 `GET /api/v1/auth/me`，回應的 `permissions` 有 `system.admin`，或兩個權限都有，權限就夠了。
    權限不夠，或不是這個 App 的建立者、協作者，請租戶的管理員處理，或改由符合的人綁定。
    第 10、11 步要連著做，中間 App 必須維持停止。
12. **啟動 App**。用 GoTrue 的（§2 第 12 項第二種情況），先做完 §5.1 才啟動。等新版本就緒。此時外部呼叫端還沒恢復。

### 5.1 GoTrue：部署範本、搬使用者（§2 第 12 項第二種情況）

在 §5 第 11 步之後、第 12 步之前做，App 維持停止。§2 第 12 項「用 GoTrue 的事前準備」要先做完。
順序不能換：`auth` schema 建了之後專屬資料庫就不能再匯入，所以要在第 6–8 步（匯入 `public`、補 GRANT）之後。

1. **匯出 Supabase 的使用者**（App 已停止，名單不會再變）。照 §3 第 1 項的連線方式，排除已刪除與停權中的使用者：

   ```bash
   docker run --rm --user "$(id -u):$(id -g)" --env-file "$HOME/db-cutover/.supa.env" -v "$HOME/db-cutover:/work" postgres:17 psql -X -v ON_ERROR_STOP=1 -c "\copy (SELECT id, email, encrypted_password, email_confirmed_at, raw_user_meta_data FROM auth.users WHERE deleted_at IS NULL AND (banned_until IS NULL OR banned_until <= now())) TO '/work/users.csv' WITH (FORMAT csv, HEADER)"
   chmod 600 "$HOME/db-cutover/users.csv"
   ```

   `--user` 讓檔案屬於你自己，不然在 Linux 上會屬於 root，`chmod` 改不了。檔案裡有 email 與密碼雜湊，不貼進對話，不 commit。
   記下列數（`wc -l` 減 1 行標題）。
2. **綁定 GoTrue App 到專屬資料庫**：同 §5 第 11 步，`url_shape` 一定是 `libpq`（Dashboard 也選 libpq）。
   環境變數還沒設的，現在設（§2 第 12 項的表）。
   GoTrue App 還沒部署過時能不能綁定，沒有實測。被拒時不要先部署（沒有 `DIRECT_URL` 一定失敗），也不要讓停機一直延長：
   照 §7「第 10–11 步」那一列（解除你的 App 的綁定、寫回記下的連線變數、啟動 App），再加「用 GoTrue 的」那一列回退，把錯誤訊息交給平台，等答覆再排下一次切換。
   `public` 已經匯入，下次切換前要先請平台重開專屬資料庫（§0：至少 24 小時加 1 小時）。這個未知最好在 UAT 演練時先確認。
3. **部署範本**：把範本的兩個檔案複製到一個新目錄，在那個目錄部署（`hosted-apps.md` §3.3）：

   ```bash
   mkdir -p "$HOME/db-cutover/gotrue-app"
   cp resources/hosted-gotrue/Dockerfile resources/hosted-gotrue/start.sh "$HOME/db-cutover/gotrue-app/"
   cd "$HOME/db-cutover/gotrue-app" && aigo hosted deploy --profile gotrue --app <GoTrue App 的 id> --yes
   ```

   `cp` 那一行在 skill 目錄跑。`--yes` 跳過部署前的確認問題（在 Claude Code 對話框用 `!` 執行時答不了）。等部署狀態 `active`。啟動腳本每一步都寫一行 `[aigo-gotrue]` 開頭的日誌（`hosted-apps.md` §8），
   最後一行是 `step 5: start GoTrue on port 8080`。失敗時有一行 `[aigo-gotrue] FAIL:`，GoTrue 不會啟動，部署也不會 `active`。
   缺了必要的環境變數時，GoTrue 的 migration 失敗，FAIL 寫的卻是 `step 3: cannot read auth.schema_migrations`（第一次部署）或
   `step 2: migrate failed for a reason other than 20240612123726`（之後），真正的原因（例如 `required key API_EXTERNAL_URL missing value`）在它前面幾行。
   - 失敗時：照原因改好環境變數，在同一個目錄再跑一次 `aigo hosted deploy --profile gotrue --app <GoTrue App 的 id> --yes`。
   - 第二次還失敗，或部署一直排隊不開始（spec §8：失敗的部署可能卡住這個 App 之後的部署）：不要反覆重試，照 §7「第 10–11 步」那一列（解除你的 App 的綁定、寫回記下的連線變數、啟動 App），再加「用 GoTrue 的」那一列回退，把日誌交給平台。下次切換前同樣要請平台重開專屬資料庫（§0）。
4. **確認範本啟動完成**：
   - `curl -fsS https://<GoTrue 網址>/health` 回 200。
   - `aigo db query "SELECT count(*) FROM auth.schema_migrations"` 是 75（範本固定的 GoTrue v2.197.0）。
   - `aigo db query "SELECT has_schema_privilege('tenant_app', 'auth', 'USAGE')"` 回 false：你的 App 用的 `tenant_app` 讀不到名單與密碼雜湊。
5. **搬使用者**（在 skill 目錄跑）：

   ```bash
   uv run --project scripts python scripts/aigo_gotrue.py import --gotrue-url https://<GoTrue 網址> \
     --keys "$HOME/db-cutover/gotrue-jwt-keys.json" --users "$HOME/db-cutover/users.csv"
   ```

   - 腳本用金鑰自簽 5 分鐘的 `service_role` token，對每個使用者呼叫 GoTrue 的 `POST /admin/users`，帶原 `id`、`email`、密碼雜湊；
     有 `raw_user_meta_data` 的帶成 `user_metadata`；`email_confirmed_at` 是空的建成未驗證 email。不直接寫 `auth.users`。
   - 最後一行是「建立 N、跳過 N、失敗 N」。GoTrue 上已經有同一個 email 的算跳過，所以中斷後可以直接重跑。
     不印 email、雜湊與 token；失敗的另印第幾筆、HTTP 狀態與 GoTrue 的錯誤代碼。
   - 結束碼 0：全部成功。1：有失敗或連不上 GoTrue。2：參數或檔案錯誤（例如金鑰檔權限不是 600、網址不是 https），
     或列出 GoTrue 既有使用者時被拒（例如金鑰和 GoTrue 的 `GOTRUE_JWT_KEYS` 不是同一把，回 401／403）。
   - 建立加跳過要等於第 1 步的列數。有失敗的，照錯誤代碼處理後重跑；處理不了的停下來，照 §7 決定要不要回退。
6. **改 App 的驗證來源**（App 仍停止）：在 App 的環境變數把 `AUTH_JWKS_URL` 改成 `https://<GoTrue 網址>/.well-known/jwks.json`，
   前端用的登入服務網址改成 GoTrue App 的網址（§2 第 12 項「用 GoTrue 的事前準備」）。然後回到 §5 第 12 步啟動 App。

## 6. 驗收

- [ ] App 首頁與登入頁正常；啟動 log 沒有資料庫錯誤。
- [ ] 表數與權限（`aigo db query`）：`public` 的表數正確；`tenant_app` 對每張表都有讀寫權、對每個 sequence 都能用、對 view 與 materialized view 都能讀。
      下面的查詢要回 0 列：

      ```sql
      SELECT c.relkind, c.relname
      FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
      WHERE n.nspname = 'public' AND c.relkind IN ('r', 'p', 'S', 'v', 'm')
        AND NOT CASE WHEN c.relkind = 'S' THEN has_sequence_privilege('tenant_app', c.oid, 'USAGE')
                     WHEN c.relkind IN ('v', 'm') THEN has_table_privilege('tenant_app', c.oid, 'SELECT')
                     ELSE has_table_privilege('tenant_app', c.oid, 'SELECT')
                      AND has_table_privilege('tenant_app', c.oid, 'INSERT')
                      AND has_table_privilege('tenant_app', c.oid, 'UPDATE')
                      AND has_table_privilege('tenant_app', c.oid, 'DELETE') END;
      ```

      不要寫成 `has_table_privilege('tenant_app', <表>, 'SELECT,INSERT,UPDATE,DELETE')`：一次列多個權限時，只要有其中一個就回 true，
      只有 SELECT 的表也會過。
      保留 RLS 的，`anon`、`authenticated`、`service_role` 會留著從 Supabase 帶過來的授權（匯出加了 `--no-privileges` 的沒有），不影響 App。
- [ ] RLS 狀態符合第 8 步的決定；挑一張原本「RLS 開著、0 條 policy」的表，確認 App 真的讀得到資料
      （讀到 0 列不會報錯，只看 log 看不出來）。
- [ ] 選了關掉 RLS 的：`information_schema.role_table_grants` 裡 `anon`、`authenticated`、`service_role` 對 `public` 的表授權是 0 筆；
      `information_schema.role_routine_grants` 裡這三個角色與 `PUBLIC` 對 `public` 的 function 授權也是 0 筆。
      App 啟動時的 migration 如果新建了 function，PostgreSQL 預設會把 `EXECUTE` 授給 `PUBLIC`，這一項就不是 0。
      這時再跑一次那行 `REVOKE EXECUTE ON ALL FUNCTIONS ...`，再查一次：
      - 用 Dashboard 的 SQL Migration：換一個新的版本號，內容只放這一行。同一個版本號、同樣內容再送，平台不會再執行。
      - 由 App 開機時授權：確認授權的程式碼在 migration **之後**執行，再重啟 App。
      這兩個查詢要用 `aigo db query` 跑，它以 `tenant_owner` 身分執行。用 `tenant_app` 查這兩張表，
      看不到 `tenant_owner` 授給別人的授權，會誤以為是 0 筆。
- [ ] 連線數：`pg_stat_activity` 依角色計數，沒有超過上限。
- [ ] 排程：等一輪排程跑完並成功。實測啟動當下有一筆排程失敗、下一輪成功（原因沒查），所以要看到第二輪。
- [ ] Supabase 那邊：§4 的靜止數字仍然沒變，而且沒有來自 App 的連線。**數字有變表示還有東西在寫舊庫**，
      通常是漏掉的環境變數或漏停的工具。
- [ ] 改用 AI GO 登入的（§2 第 12 項）：沒登入時開 App 被擋；登入後只看到自己的資料；新增的資料，擁有者欄位是自己。
- [ ] 用 GoTrue 的（§2 第 12 項第二種情況，§5.1）：
  - [ ] GoTrue App 部署狀態 `active`；`/health` 回 200；`auth.schema_migrations` 是 75 筆（§5.1 第 4 步）。
  - [ ] `tenant_app` 碰不到 `auth`：`aigo db query` 查 `has_schema_privilege('tenant_app', 'auth', 'USAGE')` 回 false，
        `SELECT count(*) FROM information_schema.role_table_grants WHERE grantee = 'tenant_app' AND table_schema = 'auth'` 是 0。
  - [ ] `aigo db query "SELECT count(*) FROM auth.users"` 等於 §5.1 第 1 步匯出的列數減掉失敗的筆數。
  - [ ] 請一位搬過去的使用者用原本的 email 與密碼登入：成功；登入後只看到自己的資料；新增的資料，擁有者欄位是他在 Supabase 的原 id。
        錯的密碼被拒；沒登入時讀不到要登入才能看的資料。
  - [ ] 正式環境：密碼登入的限流照平台答覆設好（§2 第 12 項「密碼登入沒有擋連續嘗試」）；同一個帳號連錯多次密碼後會被擋。
  - [ ] 關閉註冊的（`GOTRUE_DISABLE_SIGNUP=true`）：用新的 email 註冊（`POST https://<GoTrue 網址>/signup`，body `{"email","password"}`）回 422 `signup_disabled`。
  - [ ] 有設 SMTP 的：用一位使用者的 email 申請驗證碼或 magic link，收得到信、登得進去（UAT 沒有 SMTP，沒有在 UAT 測過）。
  - [ ] 連線數：`pg_stat_activity` 裡 `tenant_owner` 的連線數，加上 GoTrue 可能再開的（最多 6 條），沒有超過 10。
- [ ] 請實際使用者登入走一遍主要功能，確認後才恢復外部呼叫端與自動部署。

日常監看：`aigo db stats --range 24h` 看剩餘空間、連線數、CPU、記憶體。快取命中率平台不提供，
可在 App 內查 `pg_stat_database` 自己算。

## 7. 回退

| 卡在哪一步 | 做法 | 代價 |
|---|---|---|
| 第 3–9 步（還沒改 App 設定） | 啟動 App，恢復寫入來源。 | Supabase 沒被動過。匯入若已成功，專屬資料庫不能再匯入，重來要請平台重開。 |
| 第 10–11 步 | 解除綁定（若已綁），把記下的連線變數寫回，啟動 App。 | 同上。 |
| 第 12 步之後 | 先停止 App，再照上一列做。 | App 啟動後寫進專屬資料庫的資料不會回到 Supabase。恢復外部呼叫端之後才回退，會遺失那段期間的新資料。 |
| 用 GoTrue 的（§5.1） | 照上面卡住的那一步對應的列做，另外把 App 的 `AUTH_JWKS_URL` 與登入服務網址改回 Supabase 的，停止 GoTrue App。 | Supabase Auth 沒被動過，使用者照舊登入。切換後在 GoTrue 改的密碼不會回到 Supabase。`auth` schema 留在專屬資料庫，同第一列，不能再匯入。 |

## 8. 收尾

- 部署設定裡永久拿掉 `DATABASE_URL` 與其他資料庫連線變數；之後不要再設。
  綁定期間自己設 `DATABASE_URL` 或 `DIRECT_URL` 會被平台拒絕（`reserved_by_database_binding`），但**其他名字的連線變數平台不會擋**。
- 用 Data API 的 App（§2 第 10 項）：觀察期結束、確定不回退後，到 Supabase 的 Project Settings → API Keys
  撤銷 App 用過的 secret 金鑰。舊版的 `service_role` 金鑰要輪替 JWT secret 才會失效，這會讓同專案的 anon 金鑰也一起失效：
  先確認沒有其他 App 或工具在用這個專案的金鑰。專案要關掉的，關掉就一起失效。
- 刪除本機的封存檔、連線資訊檔、回退值檔，以及 §2 第 10 項存下的回應。這些都含機密或真實資料。
  用 GoTrue 的，`users.csv`（§5.1 第 1 步）也刪掉；`gotrue-jwt-keys.json` 不刪，備份名單要用。
- 用 GoTrue 的，名單不在平台的備份裡（§2 第 12 項）。租戶定期用 admin API 備份（在 skill 目錄跑；檔案權限 600，已存在就拒絕）：

  ```bash
  uv run --project scripts python - https://<GoTrue 網址> "$HOME/db-cutover/gotrue-jwt-keys.json" "$HOME/gotrue-users-$(date +%Y%m%d).json" <<'PY'
  import json, os, sys
  sys.path.insert(0, "scripts")
  import httpx
  import aigo_gotrue as g

  url, keys, out = sys.argv[1:]
  base = g._check_base_url(url)
  token = g.service_role_token(g.load_signing_jwk(keys))
  users, page = [], 1
  with httpx.Client(headers={"Authorization": f"Bearer {token}"}, timeout=30) as client:
      while True:
          resp = client.get(f"{base}/admin/users", params={"page": page, "per_page": 1000})
          resp.raise_for_status()
          batch = resp.json().get("users") or []
          users += batch
          if len(batch) < 1000:
              break
          page += 1
  fd = os.open(out, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
  with os.fdopen(fd, "w") as f:
      json.dump(users, f)
  print(f"{len(users)} 位使用者寫入 {out}")
  PY
  ```

  印出的人數要等於 `aigo db query "SELECT count(*) FROM auth.users"`；不同就是有人沒備份到，停下來問平台。
  admin API 回的使用者資料沒有密碼雜湊（2026-12-14 本機實測）：用這份備份重建的使用者要重設密碼。
  要連雜湊一起備份的，本文沒有做法，先問平台。
- Supabase 專案保留一段觀察期（建議至少一週）再關。關之前把還在讀它的監看工具切走。
  Storage 暫留 Supabase 的（§2 第 13 項），專案要留到它搬走，它用的金鑰也不能撤銷。
- 專案因 Storage 暫留而還開著的：Supabase 上的舊 `public` 表仍然可以用 anon 金鑰加 Supabase 的登入，經 Data API 讀寫。
  改用 AI GO 登入或 GoTrue 後，使用者仍然能用舊密碼登入 Supabase，包括已經離開租戶、或在 GoTrue 停用的人。
  觀察期結束、確定不回退後，在 Supabase 上收回 `anon`、`authenticated` 對 `public` 的表與函式的授權。
  Storage 的 policy 還讀 `public` 表的，要先照 §2 第 13 項改掉，再收回。
- 觀察期內不要對 Supabase 的 `public` 表寫入任何東西，否則兩邊資料分岔後無法回退。暫留的 Storage 自己的寫入是預期的。

## 9. 實際踩過的坑

- **停止後舊的執行個體還在寫**：網址已經回 403，但靜止數字 23 秒內又增加了一萬多。等到數字穩定才匯出。
- **只估了匯出時間**：匯出 6 分鐘，匯入 54 分鐘。停機公告要用匯入時間估。
- **漏掉第二個連線變數**：App 另有一個長工作專用的連線變數指向 Supabase。平台不認得它，
  若沒有一併刪除，App 會一半連新庫、一半連舊庫。
- **用 `aigo db query` 數大表**：超過 60 秒預算逾時。改用匯入報告的逐表列數（見 §5 第 7 步）。
- **指令裡的 `!`**：zsh 會把 `!~` 這類字元當成歷史展開，SQL 被改掉。寫成不含 `!` 的形式（例如 `NOT LIKE`），
  或把 SQL 放進檔案用 `--file`。
- **App 讀的變數名稱不同、原始碼又找不到**：盤點與試跑都做完了，切換卡在改不了程式（§2 第 5 項）。盤點時先確認拿得到原始碼。
- **平台外的機器直連 Supabase**：公司機器上的服務和本機腳本直接連資料庫，盤點時才發現。專屬資料庫不能從平台外連，這些程式要先改寫，改完才能切換（做法見 §2 第 6 項）。
- **Profile 存著 Deploy Token**：`aigo db status` 直接被拒。另開一個 Profile 登入（§1），不要登出原本那個，否則部署要重新設 token。
- **CLI session 過期**：匯入跑到一半 session 過期不影響匯入本身；之後的指令自動續期失敗時要重新登入。
- **欄位帶 `pg_attver`**：Supabase 匯出的檔案在標準 PostgreSQL 17 還原失敗，要先清理（§2 第 8 項、§3 第 1 項）。
- **匯入回 `toc_unparseable`**：Supabase 的 RPC 函式帶參數名，又有 Supabase 預設的授權。修正上線前要加 `--no-privileges`（§2 第 9 項）。
- **policy 名稱帶空白、policy 有註解也會 `toc_unparseable`**：Supabase Dashboard 的 policy 範本名稱帶空白，整筆匯入被拒。在本機副本改名、刪註解再匯出（§2 第 11 項、§3 第 1 項）。
- **匯入時答不了 y/N**：在對話框用 `!` 跑 `aigo db import`，確認問題被當成取消。加 `--yes`（§5 第 6 步）。
- **停止後才要部署**：開機授權的程式在停機後才寫，部署被拒（`hosted_app_stopped`），只好先啟動舊版，網站顯示錯誤約 1–2 分鐘（§4 開頭）。
- **找不到 SQL Migration**：左側選單沒有資料庫工作台的入口（§5 第 8 步）。
- **匯入回 `outcome_unknown` 就回退**：平台剛好在更新，匯入沒有執行，庫是空的。照舊文件「不要重跑、找平台」先把網站切回 Supabase，
  等平台回覆後再停機一次，多了約 7 分鐘停機。照 §5 第 6 步自己查，空的就直接再匯入。
- **Data API 改成直連後回應不一樣**：數字變字串、時間格式不同、嵌入物件的鍵順序不同，只看程式看不出來，比對改寫前存下的回應才找到（§2 第 10 項）。
- **SSL 設定停機前才補**：node-postgres 8.x 把 `sslmode=require` 當成要驗憑證。改寫時沒處理，停機前才想到，多部署一次（§2 第 10 項）。

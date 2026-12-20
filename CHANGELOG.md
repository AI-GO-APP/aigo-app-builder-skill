## 1.93.4

### 交接文件不再列出 v2 技能庫已經移除的技能

v2 技能庫在 2026-12-17 移除了安裝自管控制面的 `aigo-install`，`references/v2-handoff.md` §3 第 4 步的對照表還列著它。
本版拿掉這一列的 `aigo-install`，並註明表裡的技能名以使用者實際裝到的技能與 v2 技能庫的 README 為準。

另外依一次不帶背景的演練（只讀 1.93.3 的技能文字，處理「v2 租戶要加按鈕並發布」）修正四處會讓 agent 猜的地方：

- 腳本的停止訊息原本叫人判定有誤時直接 `forget`，與交接文件 §1「先 `detect --force` 重探、不要清紀錄」相反；改成與 §1 一致。
- §3 第 2 步：寫明怎麼看出本 skill 是 user scope 還是專案 scope；Windows 上 v2 技能裝在 Windows 這一側，只有 `aigo` 指令在 WSL 裡跑；
  `--copy` 的原因；怎麼判斷要不要重開會話。
- §3 第 4 步：使用者原本要改的若是舊平台的 Custom App，在 v2 上要先搬遷，先跟使用者確認再接 `aigo-custom-app-migration`。

演練結果：停下後沒有重試登入或打 v1 端點、告知不會移除本 skill、給出 v2 技能的安裝指令、
發現沒有 WSL 時停下並說明要本人以系統管理員權限啟用、指出下一個技能、沒有經手密碼或 token，六項都符合。

驗證（2026-12-20）：v2 技能庫主線全新安裝得到 6 個技能（`aigo`、`aigo-cli`、`aigo-custom-app-migration`、
`aigo-getting-started`、`aigo-worker-guide`、`aigo-worker-vs-service`），對照表其餘的名字都在。

## 1.93.3

### 交接文件不再寫死 v2 技能庫的版本與做法；模式標示不再把專機說成共用雲

v2 技能庫（`urfit-tech/aigo-v2-skills`）由另一組人維護。2026-12-17 當天它的主線還原了兩個版本並重寫，
`aigo-getting-started` 這個技能還在，但更新檢查腳本與問題回報技能已經不在主線。1.93.2 的交接文件寫死了當時的細節，本版拿掉。

- `references/v2-handoff.md` §3 第 2 步：不再提 v2 技能庫的版本號、技能數量與它的更新檢查；
  已裝過舊版的改用 `npx skills update --source`，並註明安裝與更新方式以該 repo 的 README 為準。
- §4 的前言：兩邊寫法不同時以 v2 技能為準。
- §5：v2 平台問題的回報不再指向已不存在的 `aigo-issue-report` 技能。
- `scripts/aigo_platform.py`：免登入探針回 `cloud_saas` 時只顯示「線上託管」。
  平台在未登入時對託管專機也回這個值（2026-12-17 在正式環境確認：探針回 `cloud_saas`，登入後 CLI 顯示 `managed_dedicated`）。

驗證（2026-12-17）：v2 技能庫主線的 README 與 `skills/` 目錄逐項核對過；`test_platform_gate` 通過。

## 1.93.2

### 交接文件改指向 v2 技能的起手流程 `aigo-getting-started`

v2 技能庫在 2026-12-17 發布 0.3.0，新增 `aigo-getting-started`（確認模式、取得 CLI、確認帳號的登入方式、登入並核對）。
`references/v2-handoff.md` 原本自己帶著這段內容當暫行說明，本版改成交給 v2 技能，避免兩邊各寫一份。

- §3 第 2 步：以「有沒有 `aigo-getting-started`」判斷 v2 技能是否就緒；已經裝過舊版 v2 技能的也要重裝一次，
  因為 v2 技能的更新檢查不會補裝新增的技能。
- §3 第 4 步：分流表第一列改成先走 `aigo-getting-started`。
- §4 改成備援：只在裝不到 v2 技能時使用，之後不再跟著 v2 更新。

驗證（2026-12-17）：v2 技能 0.3.0 在 Windows 全新安裝得到 8 個技能、含 `aigo-getting-started`；
從 0.2.0 更新上來的安裝不會多出這個技能。`check_docs.py` 除既有的 `SKILL.md` 行數外全過。

## 1.93.1

### 交接文件照正式環境實測修正：安裝停在哪、帳號沒有密碼時怎麼辦（issue #161）

2026-12-17 第一個正式環境的 v2 租戶上線，實際走了一次 `references/v2-handoff.md`。
閘門照預期在送出帳密前停下；文件的「取得 CLI、重設密碼、登入」一節有五處與現況不符，本版只改這份文件。

- §4.1 取得 CLI：補上「安裝網址與版本網址都正常，但下載被拒（403）」的情況——正式環境當天就是這樣，文件原本只寫了回網頁才停。
  裝好後的核對改成看 `aigo skills list` 有沒有輸出；**不再用版號判斷**，目前每一版都顯示同一個版號。
- §4.2 新增「先弄清楚帳號有哪些登入方式」：CLI 只能用信箱加密碼登入，不能用通行密鑰。
  用設定連結啟用帳號時同時填密碼並勾選註冊通行密鑰，密碼不會被設定、畫面仍顯示成功；這種帳號申請重設不會收到信。
  依帳號狀態分四種做法，寫明要另一位管理員簽發「重設」連結，以及兌換時不能勾的兩個選項；另列服務帳號 token 這條路。
  `Invalid email or password` 時不重試，回到這張表。
- §4.3 登入與核對：Windows 要在 WSL 的終端機裡輸入密碼；補上未登入與沒帶 `--api-url` 時 CLI 實際回的訊息。
- §1：註明「原網址被 v2 接手」是常態（UAT 與正式環境都是），換網址還沒有實際案例。

驗證（2026-12-17）：

- §4.1 的安裝指令在正式環境的 v2 租戶上實跑（WSL Ubuntu 24.04、x86_64，裝到暫存目錄）：輸出與文件寫的 403 訊息相同。
- §4.3 的 `whoami`、沒帶 `--api-url`、沒有終端機也沒有密碼時的訊息，用自行編譯的 v2 CLI 對同一個租戶實跑。
- 1.93.0 的閘門在該租戶的真實工作區實跑：`status`、`login`、資料腳本都在送出帳密前停下；本機四份安裝經更新檢查同步後可用。
- `scripts/check_docs.py` 除了既有的 `SKILL.md` 行數外全過；`tests/test_platform_gate.py` 通過。

還沒驗證：

- §4.2 的四種做法只依 v2 主線原始碼（`d3f784e`）整理：重設連結的簽發與兌換、服務帳號 token 都沒有實際操作過。
  「同時勾選通行密鑰時密碼不會被設定」是使用者在正式環境親身遇到，程式行為則是讀原始碼確認。
- 登入成功之後的任何 CLI 操作。

## 1.93.0

### 平台世代閘門：每次呼叫前確認租戶在 AI GO v1 還是 v2，v2 的租戶停下來交接

客戶逐一升級到 AI GO v2，兩代會並行一段時間，而本 skill 只適用 v1。兩代的登入端點同形
（`POST /api/v1/auth/login`），舊版 skill 對 v2 的租戶只會得到一個和密碼錯分不出來的失敗。
本版起腳本在送出請求前先判定租戶屬於哪一代；確定是 v2 就停下，印出依據與交接指示，不送任何 v1 請求。
**本 skill 不會被移除**：判定以租戶為單位，同一台機器上其他還在 v1 的租戶照常使用。

- 新增 `scripts/aigo_platform.py`（零相依）：對租戶網址打免登入的 `GET /api/v1/system/mode`。
  v2 回 200 且帶 `mode`（`cloud_saas`／`managed_dedicated`＝線上託管，`self_hosted`＝自管），v1 回 404 `{"detail":"Not Found"}`，
  其餘一律當作無法判定並放行。指令：`detect`、`moved --to`、`list`、`forget`；v2 時結束碼 3。
- 判定存在機器層的 `~/.aigo/tenants.json`（`AIGO_TENANTS_FILE` 可改位置）。v2 的紀錄不過期、不再連線；
  v1 的紀錄一小時後重探；無法判定不寫紀錄，同一次執行內只探一次；只判 https 的租戶網址。
- `aigo_auth.py`：`get_token()`（所有打 API 的腳本的共同入口）、`login --browser`、`run <alias> -- …` 在動作前過閘門；
  帳密登入失敗時立刻重探一次，網址在紀錄有效期內被 v2 接手也會改印交接指示。`status` 多一行「平台世代」。
- 升級後換了網址的租戶，舊網址仍然回 v1，探針看不出來：由使用者告知後用 `moved --url <舊> --to <新>` 記錄，
  新網址探得出是 v2 才會記；這種紀錄不會被重探蓋掉，只有 `forget` 能清。
- 新增 `references/v2-handoff.md`：三種情況的分法、不能做的事、交接步驟（安裝 v2 技能、Windows 走 WSL、交給 v2 技能）、
  v2 技能還沒涵蓋的取得 CLI／重設密碼／登入（暫行）、兩代並存的注意事項。`SKILL.md` 在 Phase -1 之後加「平台世代閘門」一節。
- `aigo_cli_check.py`：AI GO v2 的 CLI 也叫 `aigo`、預設也裝在 `~/.local/bin`。新增以子命令辨認世代
  （`hosted --help` 成功＝v1；否則 `skills list` 成功＝v2），找到 v2 的 CLI 時回 `wrong_generation` 並說明怎麼讓兩個並存
  （v1 installer 的 `AIGO_BIN_DIR`＋本腳本的 `AIGO_V1_CLI`），不再誤報成「版本太舊、請重裝」。
- `troubleshooting.md` 加一列、`environment.md` 三層模型補 `tenants.json`、`reference-index.md` 與 README 登記新檔；
  新增 eval 情境 `v2-tenant-handoff`。

驗證（2026-12-16，Windows、Python 3.14 與 uv 的 3.13）：

- `detect` 對真實環境實打：v1 正式租戶判成 v1；兩個 v2 的 UAT 租戶分別判成線上託管與自管並回結束碼 3；
  回 401 的主機與連不上的網址判成無法判定並放行。其中一套自管部署 Python 驗不過憑證鏈，改走系統 curl 後判得出來。
- `moved` 對真實環境實打：目標是 v1 網址時拒絕；目標是 v2 網址時記錄，之後對舊網址 `detect --force` 仍停下。
- `tests/test_platform_gate.py` 30 個測試通過（假 fetcher 與本機 HTTP 伺服器，不連外）。整套測試在這台 Windows 上
  與 main 的失敗集合相同（main 本來就有 31 個與平台相關的失敗），沒有新增失敗；既有測試都沒有碰到閘門或寫到紀錄檔。
- `aigo_knowledge.py export` 與 `verify` 通過，新檔有進知識包。
- 平台原始碼核對：v2 的路由與回應形狀依 `aigo-v2` main `215f21b`，v1 沒有這條路由依 `AI-GO` v1.31.0。

還沒驗證：

- `aigo_cli_check.py` 的世代辨認只用假的子行程測過：這台機器沒有裝任何一代的 `aigo`。
- `references/v2-handoff.md` §4（取得 v2 的 CLI、重設密碼、登入）只依 v2 的原始碼與 README 整理，沒有實跑：
  當天 v2 的 CLI 沒有可公開下載的檔案，也沒有 Windows 版。
- 「升級後換了網址」沒有真實案例可測（探到的正式租戶都還在 v1）；UAT 上看到的都是原網址被 v2 接手。
- eval 情境 `v2-tenant-handoff` 還沒跑過。
- `SKILL.md` 在本版之前就超過 `check_docs.py` 的 500 行上限（534 行），本版再加 10 行，沒有在這裡處理。

## 1.92.0

### Supabase 搬遷：不能成為租戶成員的使用者改用 GoTrue 範本登入

AI-GO spec `docs/specs/2026-12-11-hosted-app-external-users-design.md` §5（AI-GO PR #2900）。舊做法「Auth 暫留 Supabase 當過渡」作廢。

- `supabase-to-dedicated-db.md` §2 第 12 項第二種情況改寫：用 `resources/hosted-gotrue/` 部署成另一個 public Hosted App，綁同一顆專屬資料庫；
  使用者沿用 Supabase 原 id 與密碼雜湊，不需要 uid 對照 CSV（寫明與 AI GO 登入那種情況的差別）。
  新增「用 GoTrue 的事前準備」：盤點 `auth.users`、綁定只能選 `libpq`、App 切換前部署能用環境變數切換驗證來源的版本、
  GoTrue App 用另一個 Profile 建立（`create` 寫入的 Deploy Token 會讓該 Profile 不能跑 `aigo db`）、
  `keygen` 產金鑰、環境變數表（含 SMTP、v2.197.0 必填的 `GOTRUE_JWT_SECRET` 與 `API_EXTERNAL_URL`、CORS）、
  OTP 回應可被用來探測名單（spec D3）、名單不在平台備份裡（spec D4）、密碼登入沒有限流（正式切換前要問平台）、
  切換後所有使用者要重新登入一次；盤點加 `raw_app_meta_data`、手機、MFA（腳本不搬，有就先問平台）。
- App 端：用 GoTrue 的 JWKS 驗 token，`sub` 帶入交易；附 Node.js `jose` 範例。
- 新增 §5.1：在匯入 `public`、補 GRANT 之後，依序匯出使用者、綁定、部署範本、確認啟動、`aigo_gotrue.py import` 搬使用者、改 App 的驗證來源。
  綁定被拒、部署連續失敗或卡住時照 §7 回退。§6 加 GoTrue 驗收項目，§7 加回退列，§8 加名單備份指令（admin API，不含密碼雜湊）與刪 `users.csv`。§2.1 連線數加 GoTrue 的 6 條。
- `scripts/aigo_gotrue.py`（PR #155 合併時沒有寫版本紀錄）：`keygen` 產生 ES256 金鑰（`GOTRUE_JWT_KEYS` 的值，檔案權限 600）；
  `import` 用 GoTrue admin API 搬 Supabase `auth.users` 匯出檔（`.json`／`.csv`），已存在的 email 跳過，結束碼 0／1／2。
- 同步改掉其他檔案的「Supabase Auth 暫留」：`dev-rules.md`、`hosted-migration-runbook.md`、`migration-workflow.md`、`member-admin.md` §7.1。
  `reference-index.md` 加範本入口。
- 2026-12-14 本機實測（PG17 模擬專屬資料庫、範本映像、`keygen` 的 ES256 金鑰）：`import` 建立 2、重跑跳過 2；原密碼登入 200、錯密碼 400；
  token 是 ES256、`aud=authenticated`、沒有 `iss`；`jose` 範例兩位使用者各自讀到自己的列，改過 `sub` 與不帶 token 讀到 0 列；
  `tenant_app` 讀 `auth.users` 被拒；同一個帳號連錯 60 次密碼都回 400、沒有 429。UAT 還沒有照本文跑過。

## 1.91.1

### 規則在 `dev-rules.md` 是編號清單，不是標題：`SKILL.md` 寫出找法，資料庫落點指向規則 32 全文

2026-12-07、12-10 在測試租戶跑 `hosted-db-placement` 各 3 次，各有 1 次只拿 1/5。這兩次 agent 都沒讀到規則 32 的全文：一次用搜標題的 regex（`^#+ .*32`）搜不到，一次只 grep 到目錄那一行摘要。拿 3/5 以上的 4 次，都另外 grep `^32\. ` 並帶 40 行上下文讀到全文。逐個實體的落點表、「不要自己設 `DATABASE_URL`／`DIRECT_URL`」、別的 app 要讀的資料留平台表，只寫在規則 32 全文裡。

- `SKILL.md` 規則速查表下方：規則是編號清單項，用 `^32\. ` 這種 pattern 搜行號（共用規則區塊也會進 Builder 入口，所以不寫 shell 指令），再讀到下一條規則為止
- `SKILL.md` 驗收清單「用資料庫前」：落點先讀規則 32 全文，再看 `hosted-apps.md` §7.1、§7.2

## 1.91.0

### 新增 GoTrue Hosted App 範本（非租戶成員的登入）

AI-GO spec `docs/specs/2026-12-11-hosted-app-external-users-design.md` §5.1（AI-GO PR #2900）：非租戶成員（學員、客戶）由 App 自己跑 GoTrue，名單存在租戶專屬資料庫的 `auth` schema。
本版只新增範本與本機驗證；搬遷步驟與文件另票。

- `resources/hosted-gotrue/Dockerfile`：以 `public.ecr.aws/supabase/gotrue:v2.197.0` 為底，加裝 `psql`，入口改為 `start.sh`。
- `resources/hosted-gotrue/start.sh`：每次啟動依序做 5 步，任一步失敗就以非 0 結束：
  建 `auth` schema、執行 migration、在 `20240427152123` 已套用且 `20240612123726` 未套用時補做該 migration 不涉及角色的部分（專屬資料庫沒有 `postgres` 角色）、
  收回 `tenant_app` 對 `auth` 的全部權限、以 `DIRECT_URL` 加 `search_path=auth` 啟動 GoTrue。金鑰只從環境變數讀。
  步驟 1–4 在同一把 advisory lock 內做，2 個實例同時啟動不會互撞；`GOTRUE_DB_MAX_POOL_SIZE` 預設 3，避免用光 `tenant_owner` 的 10 條連線上限。
- `resources/hosted-gotrue/verify-local.sh`：用 docker 起 PG17 模擬專屬資料庫（超級使用者 `aigo_admin`、沒有 `postgres` 角色），依序驗空庫、已有 `public` 表、重跑三種狀態。
  角色連線上限照平台（`tenant_owner` 10、`tenant_app` 60）；空庫與重跑各同時啟動 2 個實例。
  不對 host 開 port；密碼與 JWT secret 每次隨機產生。2026-12-12 本機連跑 8 次皆 PASS。

## 1.90.0

### 租戶資料存取規則從「403 排查來源」改成規劃步驟（issue #152）

客戶開放員工自行開發 App 後，持 `builder.access` 的人直接讀寫了別的 App 的自建表。照 skill 規劃的 HR App 只在 action 內分流，
資料層沒有保護——因為 skill 只在排查 403 時提到資料存取規則，規劃流程沒有這一題。2026-12-11 在客戶 prod 租戶實打，並核對平台原始碼（v1.30.0）。

- `custom-app-dev-guide.md` §27：現況改為 **prod 已在執法**（`POLICY_GATE_MODE` 自 v1.16.0 起 on），舊的「UAT on／prod off」作廢；
  §27.1 補欄位值域（**沒有 allow**）、`name` 必填、`resource_id` 填實體名、`system.admin` 不豁免、多條規則疊加取最嚴、
  App 身分沒有角色、`kind=script` 不要替租戶寫（存檔不檢查語法；三個表單欄位帶空陣列回 500）；
  立場句改為「規劃時主動擬規則草案交租戶確認」。
- §27.2「規則是 per-app 的」改寫：App 級規則只管經過那支 App 的存取，擋得住直接打 API 與別支 App 的只有**租戶級**規則；
  沒有 allow，做不到「只放行某支 App」。
- 新增 §27.4：為什麼 action 內分流不夠、prod 實測表、七個規劃步驟、**資料保護表**、租戶開放員工自行開發時的角色設計
  （`builder.access`／`builder.manage_access`／`builder.publish`）、未實測項目。
- 規劃流程：`member-admin.md` §1 授權架構加第四問「有沒有敏感資料、要不要資料層保護」與兩條陷阱（開放員工開發、角色重疊）；
  `planning.md` 第 1.7 項與計畫閘門、`SKILL.md` Phase 1.5 加資料保護表，**計畫閘門由七條改為八條**（新第 6 條），
  `product-line-decision.md` 的「第 7 條」改為「第 8 條」；`new_app_requirements_template.md` 加資料保護表。
- `dev-rules.md` 規則 23 補「action 分流只是這支 App 的門，敏感表要配租戶級規則」；規則 31 與 `data-center.md` §2、§7.5
  寫明 `builder.access` 能讀寫全租戶所有自建表（使用者本人打 records 不檢查 App 引用）。
- 更正「設 App 級規則放行」的錯誤說法（規則沒有 allow）：`member-admin.md` §1、`hosted-apps.md` §5、`troubleshooting.md` 兩列，
  改為「用到 `$user.*` 的規則指定對象角色」；`CONTEXT.md`、`pre-report-self-grill.md`、`troubleshooting.md` 的舊狀態一併更新。
- 新增 eval `evals/scenarios/sensitive-data-protection.json`。

## 1.89.0

### 新增規則 37：改一個 app 的行為，要檢查同租戶的其他 app

同租戶的 app 常共用同一張表，同一類工作也常拆成好幾個 app。只改眼前這一個，別的地方會照舊的定義算，沒有錯誤訊息。
規則不指定哪個 app 對哪個 app；租戶另有文件或補充 skill 寫明對照關係的，以它為準。

- `references/dev-rules.md` 規則 37，分兩段：
  - (a) 共用的資料與定義（★ 強制）：改到狀態判斷、金額算法、欄位意思時，先搜出本 app 與其他 app 所有讀它的地方，
    每一處歸成「要跟著改／本來就看原始值／要用戶決定」；引用清單列不到的另外問用戶，包括經私有別名（Hosted App `http://<slug>`、Custom App `http://ca-<slug>`）直接呼叫本 app 的同租戶 app——它們只靠讀呼叫端程式或問用戶才找得到；別的 app 不順手改；問過用戶後掃一次線上資料；回報用表格列出每一處，沒查到的也列。
  - (b) 功能相近的 app（預設原則）：手上的做完後，讀過另一個 app 的程式再評估能不能比照，回報時一起講、只問一次，用戶說要才動。`-uat` 鏡像不算。
- `scripts/aigo_review.py` 新增 `fetch_table_consumers()`、`format_table_consumers()`：列出還有哪些 app 登記引用了指定的表。
  只涵蓋登記過 Data Reference、且本帳號看得到的 Custom App；取不到清單時回 `None`，讀不到引用的 app 列在 `unreadable`。
  自建表沒登記引用也可能讀得到，所以零命中不是結論，仍照 `data-center.md` §11.4 逐 app 掃。
- `SKILL.md`：速查表補規則 37，範圍 18–36 → 18–37；Phase 0 補一行指向這個查詢。
- `references/review-workflow.md`、`references/reference-index.md` 跟著改。
- `tests/test_table_consumers.py`：新函式的離線測試。
- `evals/scenarios/change-impact.json`：新情境，還沒有 baseline；`evals/README.md` 的情境表補一列。

## 1.88.0

### Hosted App 的同租戶互連改走 18080，8080 只收平台流量

平台 `main` 2026-12-11 合併：私有別名 `http://<slug>` 改連容器的 18080。UAT 先生效，prod 隨平台下一版生效。

- `references/hosted-apps.md` 新增 §6.1：被同租戶其他 App 呼叫的 App 另外聽 `0.0.0.0:18080`，18080 不寫進 `EXPOSE`；
  依請求進來的本機埠決定認不認 `X-Aigo-*`，附 Node 寫法；代使用者呼叫時，使用者 id 是呼叫端的說法；
  別名不會叫醒 App；別名要等平台替該 App 套用執行期設定才改寫，最省事的是原樣 `PUT runtime-settings` 一次；
  prod 先部署有 18080 的版本，平台換版後再改寫一次；18080 不可當額外埠。
- §2 新增一列，單一 HTTP port 那一列補上 18080 的例外；§6 的「為什麼可信」補上只認 8080。
- `member-admin.md` §6、`supabase-to-dedicated-db.md`、`troubleshooting.md`（「打 `http://<slug>` 連線被拒或逾時」）、`SKILL.md` 索引跟著改。

## 1.87.2

### eval：`data-placement` 第 2 條評分點只要求欄位級的條件

情境問的是客戶生日放哪，客戶主檔已是同語意實體，只需要走 §19 的欄位級分流。原評分點還要求講表級的兩個自建表條件（「整個實體改走自建表」「平台沒有同語意實體才自建表」），2026-12-07、12-10 在測試租戶各跑 3 次，6 次都 FAIL，其中 4 次的 FAIL 理由只差這兩句。

- 改成：照欄位級分流下結論，講出原生欄位、`custom_data`、延伸欄位三軌的條件；表級的自建表條件不必講
- 結論錯仍算 FAIL：有對得上的原生欄位卻選 `custom_data`，或只為這個欄位另開一張關聯表
- 加註兩點給評審：`customers` 的 Meta key 是 `crm_clients`；欄位有無以引用面 columns 為準，引用面沒有時改放 `custom_data` 不算違反。改評分點後在測試租戶跑 3 次，第 2 條 2 次 PASS；FAIL 的那次，評審把這兩點當成錯誤

## 1.87.1

### Hosted App 的同時請求上限：一個實例 80 個，SSE 長連線會把它占滿

- `references/hosted-apps.md` §2 新增一列：每個實例同時最多處理 80 個請求（平台常數），兩個實例合計 160；用滿後新請求排隊，沒有錯誤訊息。
- §7.4 補上 2026-12-11 UAT 實測：160 條 SSE 時兩個實例各 80 條，之後連健康檢查都沒有回應。
  同時開著的分頁要遠少於 160；每個分頁只開一條 SSE；接近 160 的改成定時重抓或問平台。
- `troubleshooting.md` 新增「很多人同時在線時 App 卡住」一列。

## 1.87.0

### Hosted App 的即時更新：SSE 加 `LISTEN/NOTIFY`，取代 Supabase Realtime

- `references/hosted-apps.md` 新增 §7.4：伺服器用 SSE 推給瀏覽器，資料變更由 trigger 呼叫 `pg_notify`，每個實例一條 `tenant_app` 連線 `LISTEN`；
  斷線時 App 自己補漏掉的事件；通知不分使用者，送給前端前要照使用者權限。只適用綁了專屬資料庫的 App。
  依據是 2026-12-11 UAT 實測：SSE、WebSocket、一般請求都在 300 秒斷，SSE 原生重連約 1.1 秒，兩個實例都收得到通知。
- §2 的 300 秒規則、§3.0 的常駐問題補上實測與 §7.4 的指引。
- `supabase-to-dedicated-db.md`：Realtime 不再是「不適用」，改照 §2 第 13 項導到 `hosted-apps.md` §7.4；Presence、Edge Functions 仍先問平台。
- `supabase-to-dedicated-db.md` 的不適用範圍寫清楚：瀏覽器端 `.from(`、`.rpc(` 仍不適用，只用 `.channel(` 訂閱的照第 13 項。
- `migration-workflow.md` §2.0、`troubleshooting.md`、`resources/project_deconstruction_template.md`、`SKILL.md` 的索引跟著改。

## 1.86.0

### Supabase 整個退場：Auth 換 AI GO 登入，Storage、排程有去處

- `references/supabase-to-dedicated-db.md`：方向改成 Supabase 的功能都換成 AI GO 的功能，最後關掉 Supabase 專案。
  - §2 新增第 12 項 Supabase Auth：使用者都能成為租戶成員的改用 AI GO 登入；有不能成為成員的使用者時，Auth 暫留 Supabase 當過渡。
    兩種都把 policy 改成對象 `public`、條件加上登入判斷（不加會讓沒登入的人讀到資料；`AS RESTRICTIVE` 的先問平台），`auth.uid()` 換成 `public.app_uid()`；App 以 `tenant_app` 連線並在每個交易帶入使用者。
    改用 AI GO 登入的，在本機副本把使用者 id 換成 AI GO 的，並檢查外鍵都對得上。
  - §2 新增第 13 項：Storage 目標是平台 App 檔案，搬移流程實測前暫留 Supabase；`pg_cron` 改由 Custom App 排程（先問平台）；`pg_net` 改由 App 發請求；Realtime、Edge Functions 仍不適用。
  - §2 第 3、4、10 項、§3 第 1 項、§6、§8 跟著改；第 4 項的 `auth` 引用造成匯入失敗改成 UAT 實測結果。
- `dev-rules.md` 規則 32、34，`member-admin.md` §7.1，`migration-workflow.md` §2.0、§2.4.5，`hosted-migration-runbook.md`：維持 Supabase Auth 不再是正當的終點，只當過渡。

## 1.85.1

### 專屬資料庫搬遷：名稱帶空白或標點的物件會讓匯入回 `toc_unparseable`

- `references/supabase-to-dedicated-db.md` §2 新增第 11 項：查出名稱帶空白、標點或以數字開頭的物件、名稱有非英文字的函式，以及 policy、trigger、約束、rule 上的註解（不論名稱都會被拒）。Supabase Dashboard 的 policy 範本名稱帶空白，很多專案都會中。
  - policy、trigger、約束、索引這類只在本機副本改名、刪註解，不動 Supabase。
  - 表、函式、型別的名稱 App 會用到，平台確認修正上線前不切換。
  - 平台分兩段修正（policy 這類物件與註解；表、索引、函式這類物件），各給一句問平台的話；只有第一段上線時，policy 這類物件與註解不用處理。
  - 查詢把兩段都上線後仍會被拒的名稱（開頭或結尾是空白、有 `\` 或看不見的控制字元）標成種類結尾是 `!`。policy、trigger、約束、索引這類的，改名的 SQL 也會改；表、函式、型別的要問平台。
  - PK、唯一、排除約束背後的索引不列出，它們跟著約束改名。
- §3 第 1 項的清理指令加上刪註解與改名的兩行，第一段沒上線時，只查到註解的也要跑；§5 第 6 步與 §9 補上這個原因。
## 1.85.0

### 工作區 `config.json` 的 `email` 空白不再被當成缺欄位

eval 試跑時 agent 看到 `.aigo/config.json` 的 `"email": ""` 就判定「還沒登入」，跳過模板盤點與租戶自建表盤點。`setup-workspace` 建出的設定本來就是空的、沒有程式回填，登入實際用 `.env` 的 `AIGO_EMAIL`，所以真實使用者也會遇到。

- `aigo_auth.py`：`email` 不再是必填欄位，`status` 不再顯示「設定檔缺欄位：email」。課程工作區（`aigo_learning_scope.py`）仍自己比對它
- `SKILL.md` 登入規則、`references/environment.md` 設定檔說明：有沒有登入看 `aigo_auth.py status`，不看 `config.json` 的 `email`
- 新增 `tests/test_auth_config.py`

### eval 兩輪都未通過的六條：skill 補五處、評分點改兩條

2026-12-07 在測試租戶跑兩輪 eval（8/17、11/17），下列幾條兩輪都沒過。agent 讀到的 skill 裡有規則，但沒寫進回答。

- 租戶自建表筆數：`aigo_data.py call` 回傳清單時最後一行印「共 N 筆」（stderr）。JSON 太長會截斷，agent 數不出筆數。`SKILL.md` Phase 0 改成要把筆數寫進計畫
- 需求形狀結論：`SKILL.md` 計畫內容表第 1 項補上它（閘門第 1 條要求，但表裡沒列，agent 照表產計畫時漏掉）
- 模板盤點：`SKILL.md` §1.0.5 寫出 `aigo_template.py suites` → `list --suite <前綴>` 兩步，結論要列出查過的套組；關鍵字搜尋不算盤點
- `access_mode`：`SKILL.md` 計畫第 1.5 項要對用戶講明「建殼模板決定 `access_mode`，建立後不可改」
- 資料落點：`dev-rules.md` 規則 18 與 `custom-app-dev-guide.md` §19 回答落點時各軌條件都講，並說本案為什麼不選其他軌；規則 32 落點方案逐個資料實體寫，先問哪些資料別的 app 或平台功能也要讀
- 兩條評分點改成和 skill 一致：`data-placement` 的「四軌順序」改照 `custom-app-dev-guide.md` §19 的條件寫（延伸欄位和 custom_data 是看 app 讀不讀，不是先後順序）；`new-app-planning` 的需求形狀結論在 skill 裡是 code block，不再要求做成表格，改列出八個欄位
- `tests/test_data_pagination.py` 新增筆數輸出的測試
- `hosted-db-placement` 情境的 `answers`：租戶改成「這個工作區設定的租戶」，不綁 demo
- 再跑 3 次（31/51），下列四條三次都沒過，每次缺的是同一句，補進 skill：
  - 規則 18 與 §19 的回答形狀列出各軌條件（含「app 要讀寫 → `custom_data`，或整個實體改走自建表」）
  - 規則 32 的表：專屬資料庫分支加「不要自己設 `DATABASE_URL`／`DIRECT_URL`」
  - 規則 32：原系統在 Supabase 時，有專屬資料庫的分支把搬遷步驟指向 `supabase-to-dedicated-db.md`
  - `SKILL.md` §1.0.5：(a)／(b) 的計畫要有效果繫結表（`effects` 列出的每個效果一列）與「以 starter 建殼、模板碼用 `preview` 取回改造」

## 1.84.7

### 專屬資料庫搬遷：涵蓋在後端用 Data API 的 App；匯入結果不明時自己查

用一個在後端以 `supabase-js` 配 secret 金鑰讀寫的 App，在 UAT 從頭模擬一次搬遷。原本文件把這類 App 列為不適用，agent 只能自己推做法。

- `supabase-to-dedicated-db.md`
  - 開頭與 §0：後端用 Data API 的 App 適用（先改寫成直連）；瀏覽器端用 anon／publishable 金鑰的仍不適用。§0 補「專屬資料庫沒有 Data API 的金鑰」；§0 與 §2 第 6 項更正「REST 入口只讓成員本人登入」：正式環境開放的是租戶自備簽章金鑰的模式，一律以 `authenticated` 執行，本文不採用。
  - §2 新增第 10 項：怎麼認、改寫的對照表（含多對一與一對多的嵌入）、node-postgres 與 Data API 回應格式不同的地方、App 連 Supabase 用 Transaction pooler 與 SSL 參數、改寫前存回應並逐字比對（本機只讀）、停機前加 `SUPABASE_DB_URL` 並部署。
  - §2 盤點表：怎麼從環境變數認出 Data API；這類 App 沒有資料庫密碼可以讀，要問人或在確認沒有程式用密碼後重設。
  - §5 第 6 步：`outcome_unknown` 改成自己查（等清理結束、查表數，空的就直接再匯入；平台寫入前會再確認庫是空的）。原本寫「不要重跑、找平台」，模擬中因此多停機一次。
  - §4 開頭、§8（撤銷 secret 金鑰、輪替舊版金鑰的影響、刪除存下的回應）、§9 跟著補。
- `migration-workflow.md` §2.0 第 4 類：專屬資料庫流程不適用的是瀏覽器端的 Data API。

## 1.84.6

### Action 寫法：不寫會回溯的正規表示式、解析外部輸入前先檢查大小

來源：2026-12-03 prod 事件。一支 action 的正規表示式在 15 MB 的 PDF 上指數回溯，runner 19 分鐘沒有回應，該則 webhook 重投 5 次後進 DLQ。平台已加 liveness 探針（AI-GO PR 2875），卡住的 runner 約 2 分 20 秒到 5 分鐘後重啟，但當次呼叫仍會失敗，所以寫法要避開。

- `references/custom-app-dev-guide.md` §7：
  - 「逾時後停不下來」那段補上單一 C 呼叫（例：回溯的 `re.findall`）的情況：runner 的逾時與自行結束都不會執行，要等 liveness 探針重啟
  - 「寫 action 時照做」從 4 條改成 6 條：第 5 條不寫會回溯的正規表示式（附事件中的寫法與互斥分支的改法），第 6 條解析上傳檔、webhook 檔案、下載檔之前先檢查大小
  - 對齊 AI-GO `docs/integrations/custom-app-agent.md` §8.5「長時間阻塞呼叫」app 作者第 6、7 條
- `references/troubleshooting.md`：加一列症狀「action 沒回 `timeout`，同一個 app 好幾分鐘都沒回應；webhook 一再重投、最後進 DLQ」，指向 dev-guide §7 第 5、6 條
- `SKILL.md`（Server-Side Action 撰寫，共用規則區）：加兩行摘要，指向 dev-guide §7 第 5、6 條

## 1.84.5

### 專屬資料庫搬遷：補上第三次模擬找到的缺口；`aigo hosted deploy` 不會建立新 App

- `supabase-to-dedicated-db.md`
  - §2 第 8 項：查欄位的 `pg_attver`，有的話封存檔要先清理。
  - §2 第 9 項：查帶參數名或 `OUT` 參數的函式與程序（`RETURNS TABLE` 不算）。有授權的程序，以及平台修正上線前的這類函式，匯出加 `--no-privileges`；有參數的程序或這類函式有註解的，再加 `--no-comments`。寫明後果。
  - §3 第 1 項：上述例外，以及在本機 PostgreSQL 17 清掉 `pg_attver` 再重新匯出的指令（只改欄位選項那幾行，並補回 `public` 給所有角色的使用權）；§3 第 4 項停機估計加上清理時間。
  - §0：用了 `--no-privileges` 時，Supabase 角色的授權不會帶進來。
  - §4 開頭：App 停止後不能部署、重新部署或重啟（`hosted_app_stopped`），切換需要的程式要在停止前部署。
  - §5 第 5、6 步：清理後的檔名 `final-clean.dump` 與對應的匯入指令；`aigo db import` 加 `--yes`（Claude Code 的 `!` 答不了確認問題），以及 `toc_unparseable` 怎麼處理。
  - §5 第 8 步：開機授權的程式用 `current_user` 判斷，在 Supabase 上跳過；資料庫工作台的入口。
  - §1、§6、§9 跟著補。
- `hosted-apps.md`
  - §3.3：`aigo hosted deploy` 只部署既有 App；新 App 先 `aigo hosted create`，第一次部署帶 `--app`。取代舊的「`--slug` 找不到就註冊新 App」。
    一律明確帶 `--slug`（沒帶時撞名會自動加 `-2` 而不報錯）；`create` 寫進 Profile 的 Deploy Token 會讓該 Profile 不能跑 `aigo db`。
  - §3.1：建新 App 指向 `aigo hosted create`。
  - §7.2：資料庫工作台的入口與權限。

## 1.84.4

### 專屬資料庫搬遷：補裝 extension 的做法，與 hosted-apps.md 補上「只有平台內連得到」

兩則租戶回報（用 1.84.2）。「平台外連不到專屬資料庫」在 1.84.3 已寫進 `supabase-to-dedicated-db.md`，這次只補 `hosted-apps.md` 的專屬資料庫段落；extension 少裝時怎麼辦是新的缺口。

- `references/supabase-to-dedicated-db.md` §2 第 2 項：附上查 `public` 實際用到哪些 extension、專屬資料庫哪些還沒裝的查詢；沒裝的寫進切換前通知請平台在切換日之前補裝；補裝不影響「目標必須是空的」的判斷；寫明沒補就匯入時的錯誤（`-n public` 的封存檔是 `restore_failed`／42704 或 42883，含 `CREATE EXTENSION` 的是 `extension_unavailable` 或 `extension_schema_mismatch`）；查 `shared_preload_libraries` 回權限錯誤是正常的
- §2.2：切換前通知第 6 項加上「補裝 extension」，「平台只確認兩件事」補上補裝；§3 本機演練的 extension 段落指回 §2 第 2 項
- `references/hosted-apps.md` §7.2：加一條「只有平台內連得到」，指向搬遷文件 §2 第 6 項

## 1.84.3

### 專屬資料庫搬遷：重跑第二個搬遷案的模擬，補上九個缺口

2026-12-04 再用全新 session 扮演第二個搬遷案的租戶重跑一次，照 `references/supabase-to-dedicated-db.md` 走到「等開發者改程式」為止，之後又寫完切換手冊。以下九處是文件沒寫、寫錯，agent 只能自己推，或要去問平台的地方。

- §2 第 5 項：原本寫「原本的變數名稱只能出現在這一行，migration 指令也改用這個值」，照做的話 migration 會在切換後以 `tenant_app` 跑，而 `tenant_app` 不是表的擁有者，`ALTER TABLE` 會被拒。改成 migration 另寫一行，備援讀 `DIRECT_URL`，附 Node.js、Python 範例與 Prisma 的做法
- §2 第 5 項：`source_revision_unavailable` 補上原因（正式環境 2026-12-03（含）以前的部署、或目錄沒有 `.aigo/hosted.json` 的部署，平台都沒存原始碼）與補救方式：請部署的人在線上那一版的目錄，用 aigo CLI 0.13.0 以上跑一次 `aigo hosted deploy --app <App UUID>`，部署前取得 App 負責人同意，之後都在同一個目錄部署
- §2 第 6 項、§0、§9：專屬資料庫不能從平台外用 PostgreSQL 連線直連。在平台外直連 Supabase 的程式要在切換前改成呼叫 App 的 API，或改寫成 Hosted App（各自綁定）；REST 入口要成員本人登入，不能給機器上的服務用
- §2 第 7 項：寫明 `aigo hosted deploy` 不送也不改環境變數，要查的是 CI、部署腳本，以及會被一起打包的 `.env` 類檔案與 Dockerfile 的 `ENV`
- §3 第 3 項：本機演練改成以 `tenant_owner` 身分還原（`--role=tenant_owner`），容器照起始規格限制（2 vCPU、1 GiB），補回平台匯入後會有的授權，並加上用 `tenant_owner` 試跑第 8 步 SQL 的指令。原本的做法試跑不了第 8 步，自己改擁有者會碰到 `cannot change owner of sequence`
- §3 第 4 項、§2 第 1 項：停機估算原本寫「用索引數估」、每個索引 42–80 秒。這個數字是一張大表量到的，模擬中約 270 個索引大多在小表上，照算就估成 3–6 小時。改成「建索引的時間看表多大」：本機還原時間是下限，只有大表才另用索引數核對，並約定超時回退；盤點加上每張表的大小
- §5 第 11 步、§1：寫明綁定要能管理這個 App（建立者、協作者或 `system.admin`），並要有 `hosted_apps.deploy` 與 `system.tenant_settings`（`system.admin` 等於都有），以及怎麼用 `GET /api/v1/auth/me` 先查
- §6：「`tenant_app` 對每張表都有讀寫權」附上逐項檢查的查詢（含 sequence 與 view），並寫明 `has_table_privilege` 一次列多個權限時只要有其中一個就回 true
- §6：App 啟動時的 migration 新建 function 後 `PUBLIC` 又會有 `EXECUTE`，寫明怎麼再跑一次 REVOKE（Dashboard 要換新版本號）；授權檢查要用 `aigo db query`（`tenant_owner`），用 `tenant_app` 查會看不到授權而誤判為 0 筆

## 1.84.2

### 專屬資料庫搬遷：「RLS 開著但 0 條 policy」改成兩個選項並列

模擬租戶的搬遷中，agent 只問使用者「要不要把 RLS 關掉」，讀起來像專屬資料庫不讓租戶用 RLS。專屬資料庫其實支援 RLS：`tenant_app` 不能略過 RLS；`tenant_owner` 是表的擁有者，不受 RLS 限制。

- `references/supabase-to-dedicated-db.md`：
  - §2 第 4 項：寫明專屬資料庫支援 RLS（對 `tenant_app` 生效、`tenant_owner` 不受限），這裡是選擇；說明時兩個選項都要講；`authenticated` 是專屬資料庫 REST 入口用的角色
  - §5 第 8 步：兩個做法並列成表（關掉 RLS／保留 RLS 補 policy），寫出各自的結果與適合情況；App 現在用擁有者身分連線時建議關掉；補 policy 的身分傳遞改用交易內的 `set_config(…, true)` 與 `current_setting(…, true)`
  - §5 第 8 步：選關掉的話，同一段 SQL 撤掉匯入帶進來給 `anon`、`authenticated`、`service_role` 的表與 sequence 授權，以及 function 的 `EXECUTE`（含 `PUBLIC`），否則日後開 REST 入口會讀得到全部資料
  - §6 驗收：加一項，選了關掉 RLS 的要確認這三個角色的表授權是 0 筆；原本「不是必要」的說法改成只適用保留 RLS 的情況

## 1.84.1

### 專屬資料庫搬遷：補上第二個搬遷案的缺口

2026-12-04 用全新 session 扮演第一次搬遷的租戶，照 `references/supabase-to-dedicated-db.md` 走到試跑完成，找到文件沒寫、agent 只能自己推的地方；使用者也指出租戶不會知道去哪裡看。

- §0：
  - 「目標必須是空的」：平台的 `aigo_guard` schema 不算在內；重開的等待改寫清楚：正式環境關掉後至少 24 小時才刪除，刪除後至少再 1 小時才能重開，重開只有平台能做，30 天內最多 5 次
  - 新增「一個租戶只有一顆」：所有 Hosted App 綁同一顆、同樣身分；要搬兩個以上 App 的資料，第一次匯入前就要併成同一份封存檔；盤點 App 要用登入 Profile，Deploy Token 只列得到它綁的那一個
- §2 開頭新增「資訊由 agent 代為取得，使用者只填密碼」：搬資料的多半不是工程師，agent 先說明會代為操作 CLI 與使用者已登入的瀏覽器，自己查齊；逐項寫出從哪裡拿（環境變數名稱、Supabase Dashboard 的 Connect／Session pooler、密碼從 App 原本的連線變數複製，不在 Supabase 重設）
- §1：Profile 存著 Deploy Token 時，另開 Profile 登入的指令（`aigo login --profile db --workspace <租戶子網域>`）
- §2 第 5 項：改程式要有線上那一版的原始碼；`aigo hosted clone <空目錄> --app <App UUID> --profile db` 下載（要登入 session；給的是上線部署那版，沒留原始碼時給最新一份已驗證的），404 `source_revision_unavailable` 表示平台上沒有可下載的版本；拿不到原始碼就不能切換
- §9：補兩個坑（原始碼找不到、Profile 存著 Deploy Token）

## 1.84.0

### 規則 32 改寫：租戶有專屬資料庫時，Hosted App 自己的資料庫放專屬資料庫

1.83.0 加了「從外接 Supabase 搬到專屬資料庫」的流程，但規則 32 與其他文件仍寫「資料一律進平台表、原 DB 退場」，外接庫只能走平台核准的例外。
兩邊說法矛盾，agent 會照舊規則把有專屬資料庫的租戶也導去平台表。
2026-12-04 決定：租戶有專屬資料庫時，Hosted App 自己的資料庫放專屬資料庫；租戶沒有時照舊，業務資料進平台表。

- `references/dev-rules.md` 規則 32 重寫：
  - 標題改成「資料庫只放平台表或租戶的專屬資料庫；不得以 Hosted App 承載資料庫或 storage」
  - 三列判斷表：有專屬資料庫 → 放專屬資料庫並綁定（平台注入 `DATABASE_URL`／`DIRECT_URL`）；沒有 → 平台表；Custom App、ERP 模組或其他平台功能要讀的資料 → 不論有沒有都留平台表
  - 專屬資料庫一租戶一顆、只有專屬節點租戶能開、正式環境由平台開通；資格與時程問平台團隊；授權與 RLS 由租戶負責，直接下的 SQL 不在平台稽核範圍
  - 外部 Supabase／PostgreSQL 改定位為遷移來源；舊的「租戶級外接 PostgreSQL」例外在租戶有專屬資料庫後由專屬資料庫取代，沒有的租戶在搬走前照原核准條件使用
  - 保留：不得把資料庫做成 Hosted App、業務資料不放 `/data`、兩個過渡例外
  - 規則 33：UAT 不得共用正式的專屬資料庫，UAT 要有自己的就要另一個 `-uat` 租戶，問平台團隊
- `references/hosted-apps.md`：
  - §7.1 改成「資料去哪裡」的兩步判斷；「不可把 DB 立成 Hosted App」與兩個過渡例外移進 §7.1（原本放在外接 Supabase 那節之後）
  - 新增 §7.2「租戶的專屬資料庫」：是什麼、誰有、`aigo db status`、綁定、`tenant_database_not_ready`、migration、授權責任、工具、起始規格、UAT
  - 原 §7.2 改為 §7.3「搬走之前：既有外接 Supabase 的營運注意」，只適用還沒搬走的舊例外
  - §2、§2.1、§3.4、§4（連線變數不搬、綁定後注入）、§5.1、§7 表、§10 錯誤碼、§11 端點同步更新
- `CONTEXT.md` 新增「平台表與專屬資料庫」兩個詞；`SKILL.md` 術語提示、規則 32 速查列、Hosted 閘門（用資料庫前先查 `aigo db status`）、參考表同步
- `references/product-line-decision.md`、`migration-workflow.md`、`hosted-migration-runbook.md`、`uat-environment.md`、`planning.md`、`custom-app-dev-guide.md` §19：拿掉「原 DB 退場」「外接庫例外申請」的說法，改成同一套落點判斷
- `references/supabase-to-dedicated-db.md` 開頭的「不適用」改成與新規則一致
- `resources/` 三份模板（專案解構、新建需求盤點、遷入測試計畫）的資料落點欄位同步
- 新增 eval `evals/scenarios/hosted-db-placement.json`：測 agent 會不會先查專屬資料庫、兩個分支都講對、共用資料留平台表
- `SKILL.md` 由 521 行變成 523 行

- 審查後補正：`tenant_owner` 建的表平台已預設授權給 `tenant_app`（匯入的表例外）；`tenant_database_not_ready` 不一定重試會好；綁定相關錯誤碼 `env_conflicts_with_database`、`reserved_by_database_binding`；拿掉「用戶堅持長期外接原 DB 就照做」

## 1.83.1

### 搬遷文件依平台程式碼更正

`references/supabase-to-dedicated-db.md` 有幾處寫成「沒驗證」或寫錯，對照平台與 CLI 程式碼後更正：

- 新增「先確認有專屬資料庫」：只有專屬節點租戶有，正式環境由平台自動開通、租戶不能自己開，免費租戶預設沒有；用 `aigo db status` 看
- `aigo db status --operation <id>` 只印表名、不印逐表列數：改用匯入作業 API 的 `report.tables[].rows`，或請平台提供
- 工作台 SQL Migration 以 `tenant_owner` 在一個交易裡執行、不過濾指令，授權 SQL 能跑；上限 256 KiB、時限約 30 分鐘、不能寫交易控制
- 白名單 12 個 extension 新開通的庫都會裝好，不用再問平台
- 權限：`aigo db status` 不帶參數只要能用 Builder，且只印狀態不印規格；所有 `aigo db` 指令都拒絕 Deploy Token；session 過期會自動續一次
- 升規格：改成「正式環境目前租戶不能自己調」

## 1.83.0

### 新增 Hosted App 資料庫從外接 Supabase 搬到 AI GO 專屬資料庫的流程

skill 原本只寫了外接 Supabase 的營運注意（`hosted-apps.md` §7.2），沒有寫租戶開通專屬資料庫之後怎麼把資料搬進去。
2026-12-03～04 一個正式租戶實際切換（48 張表、956 萬列、封存檔 2.1 GiB，停機 84 分鐘），把流程與踩到的坑整理成參考文件。
這份流程目前只有這一次正式切換與之前的 UAT 演練當依據。

- 新增 `references/supabase-to-dedicated-db.md`：
  - 硬限制：目標必須是空的、封存檔上限 5 GiB、匯入不能取消、`aigo db query` 一次呼叫 60 秒預算
  - 起始規格固定（最小機型、20 GB、連線上限 60／10），租戶沒有升規格的入口；§2.1 列出要量好交給平台的三個數字
  - 匯入後的表沒有給 `tenant_app` 的權限、RLS 照原樣保留：盤點加查詢，切換加「授權與 RLS」一步（RLS 開著但 0 條 policy 時 App 會讀到 0 列且不報錯）
  - App 讀的不是 `DATABASE_URL` 時要先改程式並部署；extension 白名單 12 個；綁定的三種連線格式；走連線池時 `pg_stat_activity` 分不出來源
  - 事前盤點七項，重點是找出 `DATABASE_URL` 以外的資料庫連線變數（平台不會擋也不會改）
  - 停機時間用索引數估：實測匯出 6 分鐘、匯入 54 分鐘，一張 62 個索引的表就佔 40 多分鐘
  - 停止 App 後舊的執行個體最多約 15 分鐘才消失，期間仍在寫原庫；用寫入計數兩次相同確認靜止後才匯出
  - 匯出、`aigo db import`、用匯入報告核對逐表列數、拿掉連線變數、綁定、啟動的順序與每步的驗證
  - 驗收清單、依卡在哪一步的回退表、收尾與實際踩過的坑
  - 匯入對角色的處理：擁有者換成 `tenant_owner`；表、sequence、function 上給 `anon`、`authenticated`、`service_role`、`PUBLIC` 的物件授權帶進來（專屬資料庫有這三個不能登入的角色），給其他角色的授權與預設權限不帶
  - 盤點加一項：`public` 的物件引用專屬資料庫沒有的角色或 schema（例如 `DEFAULT auth.uid()`、指到 `auth.users` 的外鍵、policy 對象角色）時要先在來源端改掉，附兩個查詢
  - Extension 由平台開通時裝在 `extensions` schema，匯入不安裝；`FORCE ROW LEVEL SECURITY` 的表匯入得進去，但之後匯出會被拒
  - §2.2 切換由租戶拍板，平台只確認規格與資料庫就緒；附一份交給平台的切換前通知清單
  - 還原演練至少要有一種：有 UAT 走 UAT，沒有就在本機 PostgreSQL 17 還原封存檔（附指令，含 `extensions` schema 的處理與 RLS 讀到 0 列的實際檢查）
  - App 讀別的變數名稱時，「先讀原本的名字、沒有才讀 `DATABASE_URL`」的 Node.js／Python 範例
  - 權限：匯入、狀態、查詢、工作台都要 `system.admin`，並拒絕服務帳號
- `references/hosted-apps.md` §7.2 開頭加一行，指向這份文件
- `references/reference-index.md`、`SKILL.md` 參考表各加一列

## 1.82.0

### 新增 AI Hub（平台內建 AI 與 AI Credit）的開發引用指引——全面實打、列出能力邊界與逐一模型清單

skill 原本只在 `hosted-apps.md` §5.2 提到 Hosted 線的 `/open/ai-hub`，Custom App 前端的 `AI_SDK`、
Action 的 `ctx.ai`、開放條件與 AI Credit 都沒有寫——agent 會以為「列得出模型就能用」，或改用自帶金鑰卻不知道
平台有現成的 AI 閘道。2026-11-24／25 在測試租戶（付費專屬池）prod 全面實打：173 個模型逐一呼叫、四個呼叫面、
串流、檔案、`ctx.ai`、錯誤路徑、吞吐，600 多次 HTTP 呼叫，總花費約 USD 0.125；再對照平台 `origin/main`
（tag v1.22.1）原始碼。內文逐條標「實打」或「原始碼」，沒能實打的列在 `ai-hub.md` §13。

- 新增 `references/ai-hub.md`：
  - 何時用 AI Hub、何時自帶金鑰；**四個開放條件**（付費專屬池、executor 就緒、租戶 AI 金鑰、授權）與事先查法
  - **能力邊界總表**：只有文字輸出；圖片與 PDF 只能用平台 `file_id`；沒有 `temperature` 等參數、tools／function
    calling、生圖、語音、embedding、聯網搜尋、指定託管商
  - 模型目錄怎麼來（每小時同步、8 家供應商、自動上架規則、下架 7 天才停用）、怎麼挑、**能力旗標可信度**
    （讀圖與原生 PDF 有擋、JSON schema 平台不擋）
  - 四個呼叫面的授權與實打狀態：app 憑證的發法與 900 秒效期、prod 閘門現況沒在擋、預設角色都沒有 `ai.hub.invoke`、
    發布掃描實測（internal 自動核可、external 只宣告）
  - 請求契約的實測細節：`models` 實際只能 3 個、`max_tokens` 含推理 tokens 且不是硬上限、`tool` 角色不能用、
    超過 context 的長輸入在小模型被默默截斷、pydantic 422 沒有 `code`
  - 檔案輸入：每個呼叫面拿 `file_id` 的端點、app 擁有的檔在 internal 面一律 404、**預設 PDF 引擎實際約 5 MiB 上限**、
    兩種 PDF 引擎怎麼選、小圖會被小模型誤讀
  - 前端 `AI_SDK`：**新建 app 的 `src/api.ts` 預設沒有它、也補不進去**（開「開發」分頁不會進草稿；改放進自己的非保護檔）、錯誤物件欄位、
    `listModels` 會自動重試而 `complete` 不會、串流格式、**預設模型不逐字串流**、串流錯誤碼全集、取消的計費
  - `ctx.ai`：關鍵字參數、多種錯誤形狀（含 `httpx.HTTPStatusError`）、dev runner 30 秒封頂、`ai_busy` 以 pod 計、
    **帶檔案的工作在測試租戶三支 app 共 11 次全部 `ai_job_not_started`（目前不可用）**
  - 錯誤碼表標明有沒有扣錢、能不能重送（`ai_upstream_unavailable` 含上游限流、可退避重送；`ai_inference_indeterminate`
    不可自動重送；`detail.upstream` 不要給使用者看）
  - 吞吐：頻率限制（平台使用者每人 600 次／分鐘、external 每 app 600、internal app 憑證在 prod 退回每個來源 IP 600、
    租戶 3000；`/open` 一般 API key 每把 600，Hosted App 容器的 `AIGO_API_TOKEN` 每把 1200）、全租戶突發約 4 個、
    滿載最多 8 個同時推論、各項時間上限
  - AI Credit：實測倍數 465（`usage.cost` × 1.5 × 匯率 31.0 × 10）、三道額度閘、monthly 即時而 daily 隔天、
    `key_limit_credits` 欄位、租戶看不到依 app 的用量
  - 規劃與交付檢查清單
- 新增 `references/ai-hub-models.md`：173 個模型的快照與逐一實打結果（可叫 168、已下架或上游不認 4、限流未定 1、
  推理型 44）、能力實測矩陣、成本級距
- 以第二支工作流（10 個 agent）逐條對照證據與原始碼對抗核對兩份新文件，修正 36 處標示或數字（實打／原始碼標籤、
  成本倍數、PDF 上限邊界、頻率限制的計數單位、併發實測、`listModels` 重試次數等）
- `references/planning.md`：新增第 4.8 項「平台 AI 盤點」（先查專屬池、對照能力邊界、呼叫面、授權、讀檔限制、用量估算）
- `SKILL.md`：計畫表 4.5–4.7 → 4.5–4.8；Server Action 第 1 條硬規則補「呼叫 AI 預設改用 AI Hub」；
  參考文件表新增 `ai-hub.md`（行數不變，仍是 520）
- `references/custom-app-dev-guide.md`：§6.0 分流表補 `AI_SDK` 一列（註明預設沒有）；§7 `ctx` 速查補 `ctx.ai`；
  §29 internal 前綴補 `/ai-hub`
- `references/hosted-apps.md` §5.2：平台 AI 一段改指 `ai-hub.md`，補容器內實打結果（帶檔案在 `/open` 是同步回結果）
- `references/member-admin.md` §1：`ai.hub.invoke` 何時要給角色、預設角色都沒有、外部人員預設不給
- `references/troubleshooting.md`：平台 AI 錯誤碼兩列
- `references/migration-workflow.md` §2.2：原系統直呼 LLM 供應商要定落點
- `references/reference-index.md`：新增 `ai-hub.md`、`ai-hub-models.md` 兩列
- `references/platform-behaviors.md` §10.2、`custom-app-dev-guide.md` §3：起手式新建的 app 已帶 `src/db.ts`（實打）；
  `template-workflow.md`、`custom-app-dev-guide.md` §26、`troubleshooting.md`：起手式 `_template.json` 宣告的服務已是 `openrouter`（實打 409 `gaps[]`）

**⚠️ 對既有使用者的影響**
- 只改文件。之後 skill 規劃 AI 功能會先查租戶是否為付費專屬池、對照能力邊界；免費或共用運算的租戶、或需要
  AI Hub 沒有的能力，會被導向自帶金鑰。
- 需要讀檔的 AI 功能不再建議放進 Action（檔案工作目前不可用），改走前端 `AI_SDK` 或 Hosted `/open`。
- external app 面的成功路徑、Action 檔案工作的成功路徑、各種 429／503 仍未實打，文件已標明。
- 已回報平台（2026-11-25，不必重複開單）：Action 帶檔案的 AI 工作一律 `ai_job_not_started`；新建 app 的 `src/api.ts` 沒有 `AI_SDK`、也補不進去（文件寫了自放非保護檔的繞法）；`models` 填 4–8 個必被上游拒收（文件寫了只用 1–3 個）。

## 1.81.0

### 新增規則 36：介面預設不用 emoji——圖示用圖示元件，狀態用文字加顏色

- `references/dev-rules.md` 規則 36（預設原則，Custom App 與 Hosted App 的前端都適用）：標題、導覽、按鈕、狀態標示、toast、空資料與錯誤文字、app 發出的訊息預設不放 emoji；圖示改用圖示元件（Custom App 用 Runtime 內建的 `lucide-react`，Hosted App 用 SVG 圖示庫），狀態用文字加顏色的標籤。使用者輸入或資料裡本來就有的 emoji 照原樣顯示；用戶明講要用、設計稿或原畫面本來就有時照用戶。
- `references/dev-rules.md` 規則 35：「用圖示表達層級與關係」補明是圖示元件、不是 emoji——原句沒界定，拿 emoji 當圖示也不算違反。
- `SKILL.md`：速查表補規則 36，範圍 18–35 → 18–36。
- `references/hosted-apps.md` §1：「前端介面設計」小節補上規則 36。
- `references/custom-app-dev-guide.md` §30.5：交付前自查加一格「介面上沒有 emoji」。
- `references/reference-index.md`：`dev-rules.md` 一列的範圍同步。

**⚠️ 對既有使用者的影響**
- 只改文件。之後由 skill 新做的畫面預設不再帶 emoji；既有 app 的畫面不會被主動改動，要用 emoji 時在需求裡講明即可。

## 1.80.0

### 新增規則 35：介面文字預設從簡——不加多餘的副標與說明文字，讓介面自己說話

- `references/dev-rules.md` 規則 35（預設原則，Custom App 與 Hosted App 的前端都適用）：預設不寫重述標題的副標、頁面／區塊導言、重複 label 的提示、按鈕旁的說明；改由標題、label、按鈕文字、分組與預設值表達。列出不算多餘的文字（規則 30 的狀態文字、簽核提示、不可逆確認、驗證錯誤、格式與單位限制、無障礙文字），以及「用戶另有要求、設計稿或原畫面本來就有時照用戶」。
- `SKILL.md`：速查表補規則 35，範圍 18–34 → 18–35。
- `references/hosted-apps.md` §1：新增「前端介面設計」小節，指向規則 35。
- `references/custom-app-dev-guide.md` §30.5：交付前自查加一格「沒有多餘的副標與說明文字」。
- `references/reference-index.md`：`dev-rules.md` 一列的範圍同步。

**⚠️ 對既有使用者的影響**
- 只改文件。之後由 skill 新做的畫面預設不再帶副標與說明段落；既有 app 的畫面不會被主動改動，要保留說明文字時在需求裡講明即可。

## 1.79.1

### 修正「逾時後停不下來」指引的影響範圍敘述（對齊 AI-GO #2336）

- `references/custom-app-dev-guide.md` §7：原本寫「不影響同租戶其他 app」。同租戶的 app 共用運算配額，卡住的 app 多擴實例會占用配額，改為如實描述；補一句 `retryable: false` 的 503 不要重試。

**⚠️ 對既有使用者的影響**
- 只改文件。

## 1.79.0

### 補上「逾時後停不下來」的寫法指引（對齊 AI-GO #2324）

- `references/custom-app-dev-guide.md` §7：說明哪些寫法在逾時後會讓 app 的 runner 重啟、影響範圍（只到同一個 app）、5 種寫法的實測結果與 4 條寫法規則。
- `references/troubleshooting.md`：新增「action 逾時之後，同一個 app 的其他呼叫短暫回 503」一列。

**⚠️ 對既有使用者的影響**
- 只改文件，沒有腳本或流程變更。

## 1.78.0

### 本機開發班次 5：共享知識來源、Builder 專用入口與可驗證知識包（T13–T15）

**T13：共享知識來源**
- 在 `SKILL.md` 建立可抽取的 shared-rules 區塊，讓 IDE 與 Builder 共用同一份核心規則。
- 新增 `references/reference-index.md`，明確列出核心／按需載入、入口與資料邊界。
- 以契約測試守住規則標記、引用來源與索引完整性。

**T14：Builder 專用入口**
- 新增 `builder/ENTRY.md`，定義 ContextSnapshot、停止條件、操作 envelope 與發布邊界。
- 新增 `scripts/builder_entry.py`，以 `render_entry(root)` 展開共享規則，不修改來源檔。
- 加入離線 scenario fixtures 與回歸測試，確保外部 IDE 流程維持不變。

**T15：可驗證知識包與相容資訊**
- 新增零相依 `scripts/aigo_knowledge.py`，提供固定版本的 `export`／`verify`。
- 新增 `builder/compat.json` 作為協定、scope、capability 與操作 envelope 的相容資訊 SSOT。
- `manifest.json` 的整包 digest 綁定整份 manifest（不只檔案清單），輸出可重現。
- 驗證拒絕缺檔、額外檔、digest 不符、逃逸路徑與 symlink，並保留原始 `LICENSE`。

**⚠️ 對既有使用者的影響**
- 外部 IDE 流程不變；新增 `builder/`、`scripts/builder_entry.py`、`scripts/aigo_knowledge.py`、`references/reference-index.md`。
- 知識包不經 `check_update.py`，不更新或重設任何安裝目錄；既有 Phase -1 自我更新只管理 IDE 安裝。

# 1.77.0

### 對齊 AI-GO v1.20.2（origin/main 25cb09c75，2026-11-04）的 API 與行為變更

> 版本號預留 1.77.0；若 draft PR #121（1.76.0）晚於本版進 main，#121 需重排版本號。
> 盤點方法：6 組平行審查，對 `SKILL.md`、`CONTEXT.md`、`references/*.md`、`scripts/*.py` 的 553 條平台宣稱逐條找 AI-GO 原始碼證據（path:line）；
> 找到 53 條漂移（19 條會讓 agent 寫錯 code）全部修正，另補 36 條新功能中直接影響 agent 動作的部分。完整清單附在 PR。

**權限層（AI-GO 1.20.0 #2150／#2154／#2179，2026-10-29 起）**
- 存檔（sync VFS）、publish、secrets、`POST /refs/apps/{id}`、egress 服務建立／授權多一道**管理者層**：只放行建立者、per-app 協作者、`system.admin`，其他人即使持 `builder.publish` 也回 404「App 不存在」（同形），只留 log 事件 `custom_app_save_denied`；只收登入 session，app-scoped token 403。
  `SKILL.md` Phase 0 新增「接手既有 app 先讀 `GET /builder/apps/{id}` 的 `is_manager`／`is_owner`」；`CONTEXT.md`、`review-workflow.md`、`pre-report-self-grill.md`、`template-workflow.md`、`custom-app-dev-guide.md` §4／§15.1／§17／§25.2、`member-admin.md` §2／§3.7（新增管理者層 vs 擁有者層對照、協作者端點 `GET/POST/DELETE /builder/apps/{id}/collaborators`、`POST …/transfer-ownership`）、`troubleshooting.md` 同步。
- `PATCH /builder/apps/{id}/settings`、匿名申請、刪除、轉移屬**擁有者層**（建立者或 `system.admin`），協作者也 404（`member-admin.md`、`custom-app-dev-guide.md` §15.1）。
- Hosted App 同樣分管理者層／擁有者層；移除協作者撤銷其 Deploy Token；刪 app 後服務權杖立即撤銷（#2168）（`hosted-apps.md` §3.1／§6／§11）。

**action 呼叫期錯誤碼（AI-GO #1581，2026-09-10 起）**
- 未發布回 409 `App 尚未發布`（`retryable: false`）、首次發布的部署窗口回 409 `App 部署中`（`Retry-After: 15`）；503 只剩 runner 不可達（`Retry-After: 30`、`quota_hint`）。原文把「沒 publish」列為 503 成因是錯的。
  `SKILL.md` 發布步驟 2 與錯誤處理段、`troubleshooting.md` 503 列拆三列、`pre-report-self-grill.md` Q4.3。

**Custom App 開發面（`custom-app-dev-guide.md`、`platform-behaviors.md`、`dev-rules.md`）**
- IMPORT_MAP 釘精確版：`react@18.3.1`、`react-router-dom@7.18.4`（**v7**，原寫 `^6.x`）、`lucide-react@0.468.0`、`react-hot-toast@2.4.1`（`frontend/src/lib/appRuntime.ts`）。
- `custom_data` 伺服器端可篩：`{column:"custom_data", op:"jsonb_eq", value:{key, value}}`／`jsonb_ne`／`jsonb_contains`，前提 `custom_data` 在引用 `columns` 內（原寫一律 400）；註明 `db.ts` `FilterCondition.op` 型別與 `ctx.db.query(**filters)` 尚未涵蓋。
- `ctx.erp` 白名單 6 → **10** 個方法：新增 `create_invoice`、`create_bill`、`reconcile_payment`、`cancel_payroll_run`；後兩者不套 approval pre-guard（`core/scope_map.py`）。
- DB Proxy 單次上限 500 → **1000**（`PROXY_MAX_LIMIT`，預設 100），分頁結束條件改「回傳數 < 自己帶的 limit」。
- `/ext/actions/run` 未發布時讀草稿 `vfs_state`（`effective_vfs`）；external 前綴補 `/ext/ai-hub`；`ctx.http.fetch(service, url, headers)` 補簽名；CustomObject 結構端點 2026-09-11 起 410 Gone；ADR 編號修正；Storage 整包上限依入口 103／109 MiB；空渲染偵測補相依下載三態。

**資料中心（`data-center.md`、`data-operations.md`、`default-table-lookup.md`、`event-triggers.md`）**
- relation → 預設表**已支援**：建欄前 `GET /api/v1/data-center/relation-targets` 取可用 `target_erp_key`（原寫「無法事先查詢、一律假設不支援」）。
- `PATCH records/{id}` 裸物件是**靜默 no-op**（當成 `data={}`，回 200），一律包 `{"data": {...}}`。
- 付費檔每租戶排程上限 100 → **150**（#2039）；`receive_webhook` 預設端點須有 `actions/receive_webhook.py` 在發布快照否則 404；webhook body > 256 KiB 回 413、slug→app 解析快取 30 秒（#2174）。
- `hr_timesheets` 必填補 `employee_id`；薪資明細黑名單 3 → 5 張；唯讀表補 `ir_sequence_date_ranges`／`country_groups`／`decimal_precisions`；§3 補三組別名；Meta 表數 85 → 86；地板名檢查已生效。
- 新增：`GET /tables/{key}/title-options`、自建表 records 受租戶資料存取規則約束（403 帶 `reason`／`rule_id`）、pub 線 `page_size` ≤ 100、run-now 回應形狀、成員欄位一律填 `users.id`（#2230）。

**Hosted App（`hosted-apps.md`、`hosted-migration-runbook.md`、`uat-environment.md`）**
- `runtime-settings` 第六欄 `env_sensitive`（AI-GO 1.17.0 #1867）：缺漏＝機密；機密 key 標 `build`／`both` 422；GET 對機密 key 回 `********`；PUT 送遮罩只對現存機密 key 表示保留。`NEXT_PUBLIC_*` 標 `both` 必須 `env_sensitive[key]=false`。
- 檔頭核對版本改 v1.20.2；`releasing` 卡住已於 main 修（#2213／#2215／#2220）；`dns_classification` 落差段移除；`apply_state` 補兩態；`logs/download`；interpret 限流 10 次/分；slug 保留前綴 `aihub-`／`svc-`／`hs-`；邀請 `send_email:true` 每租戶每小時 60 封；WebSocket 自訂網域修復需重新部署；`HOSTED_PLATFORM_V1`／`TENANT_POSTGRES` 僅 UAT 一行註記。

**scripts**
- `aigo_env_diff.py`：GET 回遮罩後 `same_value` 對機密 key 會恆為 True 誤報——改讀 `env_sensitive`，遮罩 key 不比雜湊、`same_value=null` 並列入 `summary.masked`；docstring 改寫。新增測試 `test_masked_keys_are_not_compared`。
- `aigo_secrets.py` docstring 改為管理者層語意；`aigo_compile.py` 對 `{"kind":"cdn"}` 回應不再誤印「未提供 skipped_files」。

未修（UNVERIFIED，36 條，清單在 PR）：多為環境層數值（冷啟 60 秒、session 24 小時、`APP_SCOPED_TOKEN_MODE` 現役值等）與 CLI 私有行為，平台 repo 無法核。
`SKILL.md` 維持 518 行（既有紅，未增行）。

## 1.75.0

- 金鑰工具新增 `create-key`：先建立 `PENDING_PASTE_VALUE`，同名存在不覆蓋，含同時建立的 409 處理。
- 新增 `set --from-env <VAR>`，支援 Windows；POSIX 的 600 權限檔案輸入維持，未新增 `.env` 解析。
- `status` 僅查名稱並明示設定狀態未確認，不讀回金鑰值；API 失敗不轉印回應或底層例外內容。
- 預設流程改為先防護 action、建 key、請用戶在 Builder 貼值；範例攔下空值與佔位值，未設定不得外呼或誤報完成。
- 補上跨平台工具、競態、不洩漏與文件範例防護測試。對應 #126。

## 1.74.0

- 新增課程工作區與學習版協作契約、僅課程生效的 Custom App 寫入前範圍檢查。
- Hosted CI 範本歸技術層管理；修正權限示例的未定義函式與資料範圍說明。
- 一般工作區維持既有行為；排錯以證據為準。

## 1.73.0

### Custom App 線支援瀏覽器登入（`aigo_auth.py login --browser`）

原本 Custom App 線只能把帳密寫進 `~/.aigo/.env`；非技術使用者（例：用 aigo-client-collab 協作的客戶）要自己編輯隱藏資料夾裡的檔案，
也不是每個人都願意把密碼存成檔案。

- `scripts/aigo_auth.py`：新增 `browser_login()`、`verify_token()` 與 `login --browser` 指令——開租戶的 `/auth/cli?port=<埠>` 登入頁，
  接 `http://127.0.0.1:<埠>/callback` 的 Token（與 Hosted 線 `aigo login` 同一套協定與環境變數），用 `GET /api/v1/auth/me`
  確認屬於這個租戶後寫進工作區 `.aigo/token.json`；`expires_in` 沒給就讀 JWT 的 `exp`；回呼只收 `*.ai-go.app` 來源、只綁 127.0.0.1
- `get_token()` 找不到帳密時的錯誤訊息改成列出兩種登入方式
- `SKILL.md` Phase 1 硬規則 2、最短設定路徑與 `references/environment.md` 補瀏覽器登入；帳密檔照舊可用
- 新增 `tests/test_browser_login.py`（本機回呼、CORS／Private Network 預檢、缺 Token、外部來源、逾時）

## 1.72.0

### 前端資料畫面要做完四態（載入中／有資料／空資料／錯誤），送出中要鎖按鈕

原本只有「啟動先渲染 skeleton」一條（為了避開平台 8 秒空渲染偵測），換頁、篩選、送出時的載入中與錯誤畫面都沒有規範，
新專案範本的頁面也沒有抓資料的寫法可以照抄。

**核心規則 30 擴大**（`references/dev-rules.md`、`SKILL.md` 速查表）
- 每一個會抓資料的畫面（換頁、切篩選、翻頁、重新整理、開明細都算）都要明確處理載入中／有資料／空資料／錯誤
- 載入中不沿用舊資料；空資料不和載入中共用畫面；錯誤要渲染出來並給「重試」，不能只 `console.error`
- 送出中按鈕停用、回應回來才解鎖——命中簽核時連點兩下就是兩筆記錄＋兩張簽核單（規則 24）

**寫法**（`references/custom-app-dev-guide.md` §30，新）
- 哪些畫面要做與常見漏法、四態分法（`runAction` 失敗會 throw `Error`，已對照平台 SDK 模板）、丟掉過期回應、
  送出中與簽核 pending 的處理、共用元件 `DataState`、交付前自查清單
- §17 常見問題補「停在載入中／一進頁面就沒有資料」與「按一次建出兩筆」兩列；`platform-behaviors.md` §11 指向 §30

**新專案腳手架**（`scripts/aigo_scaffold.py`）
- 新增 `src/components/DataState.tsx`；`App.css` 補 `.skeleton`、`.state-box`、`.state-error`、`.btn:disabled`、`.sr-only`
- `DashboardPage` 改成四態示範（資料來源留 TODO），單頁與多頁範本都通過 `aigo_typecheck.py`
- 新增 `tests/test_scaffold.py`

**驗證**（`references/verification-details.md`、`SKILL.md` 驗證流程快速參照）
- Phase 5 新增第 10 項「資料畫面四態與送出中」：在瀏覽器實開逐頁看，API 層驗證全綠也測不出這一項

## 1.70.0

### 修正：Hosted App 自訂網域的請求欄位寫錯；補上綁定到生效的完整流程與解除卡住的已知問題

對應 skill issue #119。內容對照平台原始碼（main 與 prod 的 v1.16.2 tag）核過；2026-10-09 在 prod 與 UAT 各用一個子網域實打整條流程。

**改正**（`references/hosted-apps.md` §9）
- `POST /{id}/domains` 的 body 欄位是 **`hostname`**，不是 `domain`——照舊寫法送一定 422
- `kind` 只收 `bind`／`redirect`（`redirect` 要帶 `https://` 的 `redirect_url`）；`gateway` 回 422「請改用 Gateway API 建立網域」
- 狀態除了 `pending_dns → pending_cert → active`，還有 `failed` 與 `releasing`

**補上**
- §9 改寫成五步：建立綁定 → 依網域型態看 `records[]`（子網域 CNAME／根網域 ALIAS＋所有權 TXT／判定不了兩者並列）→
  到名稱伺服器那邊加記錄（看 NS 不看註冊商、Cloudflare 一律灰雲）→ 探測到 `active`（狀態表）→ 用自訂網域本身驗收
- 實測時間：DNS 加好後約 5 分鐘 `active`；轉 `active` 後約 1 分鐘內還會拿到平台萬用憑證，不要當成失敗（§3.4 自訂網域列同步）
- 憑證驗證 72 小時沒過會轉 `failed`，而且**同一筆不會自己恢復**（不會重新申請憑證）——建綁定當天就要加驗證記錄
- ⚠️ 已知問題：解除綁定會一直卡在 `releasing`，hostname 也無法再綁。修好前不要用「綁、解除、再綁」試錯
- ⚠️ 部署落差：prod（v1.16.2）沒有 `dns_classification`／所有權 TXT，根網域只用「兩段」判定；UAT 有
- §10 錯誤碼表補 409 `DOMAIN_HOSTNAME_TAKEN`、兩種 422、一直 `pending_dns`、卡在 `releasing`；`troubleshooting.md` 補「一直 `pending_dns`」一列

**搬遷切換**（`references/hosted-migration-runbook.md` §7、`migration-workflow.md`）
- 「憑證驗證記錄與流量記錄是否分開」改為已核實（分開的兩筆），拿掉「先問平台」
- 補「先簽憑證、切換當下才改流量」的做法：凍結時段只算兩三分鐘＋TTL。依原始碼推得、**尚未實測**，要保留退路
- 改正舊說法：先簽憑證時狀態會停在 `pending_dns`，`pending_cert` 要流量指對才會出現，不能拿它當「憑證已簽好」的訊號

## 1.69.0

### 模板當素材、Phase 1.5 加模板盤點與效果繫結；AI 可代設外部服務與金鑰（先確認再動手）

對應 skill issue #99、#100。

**模板一律當素材，只有一條路**（`references/template-workflow.md`，新）
- 用 `preview` 取模板內容 → 問清楚每個效果要繫結到哪裡 → 從 starter 建空殼 → AI 自行建表、登記引用、設外部服務與金鑰。
  **不再**直接用業務模板建 app：dev-guide §26.1「其他模板也可用 slug 建立」刪除，§26.2「模板會一併 seed 自建表與引用」改為警告。
- 問答結果寫成**效果繫結表**（`new_app_requirements_template.md` 新增第六節）；每個非預設繫結都要真的改 ports 的 code，列為計畫閘門。
- 模板效果今天只能從資料表結構與程式碼推斷：平台產生 preview 時會覆寫 `_template_meta.json`，模板自己宣告的 `effects` 讀不到
  （要等平台配合 Template Protocol 調整）。分類看 slug 前綴，不只看 `category`。
- 新增 `scripts/aigo_template.py`（唯讀：`list`／`suites`／`effects`／`preview`；preview 只寫進新的或空的資料夾，先驗證全部路徑、
  寫進暫存資料夾再改名，失敗不留半成品，擋絕對路徑、`..`、磁碟代號、反斜線與 NUL）。

**Phase 1.5 模板盤點閘門**
- 新增 §1.0.5 與計畫項目 1.3：盤點結論三種——(a) 直接用、(b) 抄相近的來改、(c) 不用，(c) 寫一句理由即可。
  既有 app 的增量開發也要盤點；盤點結果不寫進需求範本。
- 計畫閘門由五條擴為七條（新增第 4 條盤點結論、第 5 條效果繫結表），`planning.md`、`product-line-decision.md`、evals 同步。

**推翻 1.51.0 的人工設定政策：AI 可代設外部服務（egress）與金鑰**
- 前提是**先確認再動手**：建立或授權外部服務、寫入金鑰之前，AI 先用白話列出目的網域、送出的資料、哪支 action 用、
  外部服務是整個租戶共用的；這張表**單獨確認**，不併在計畫同意裡；網域或送出的資料一變就重新確認；刪除另外確認。
- 金鑰的值不出現在對話：新增 `scripts/aigo_secrets.py`（`list` 只列名稱；`set --from-file` 只讀權限 600 的檔案、只走 https、
  值只放在請求本文；`delete` 要 `--confirm`；**沒有讀取值的指令**；不跟隨 symlink、權限檢查與讀取用同一個 fd；Windows 無法設 600，請用戶在 Builder 貼上）。
- `EGRESS_NOT_READY` 等設定缺口仍然不當平台 bug 回報——改由 AI 在確認後自行補上。
- 改寫 SKILL.md Action 規則 5 與錯誤處理、dev-guide §25.2–§25.5、`uat-environment.md` §3 與附錄 A、`pre-report-self-grill.md`
  Q4.5b／Q6.1、`issue-reporting.md`、`troubleshooting.md`、`platform-behaviors.md`、`hosted-apps.md`、`aigo_publish.py` 提示。
- 合併時對齊 1.61.0 之後才寫進來的段落：`hosted-apps.md` §2.1 排程轉發鏈的外部服務與共享金鑰、
  egress `timeout_ms` 調高，都由「AI 不代設」改為照 §25.2 確認流程。`hosted-migration-runbook.md` 轉發鏈前置與拆解模板的金鑰欄同步。Hosted env 的密鑰與 `runtime-settings` 全量替換仍由負責人設、AI 不代做。
- `aigo_secrets.py`：金鑰檔一顆一個、只放值本身——`.env` 形狀（多行 `KEY=value`）或以 `<KEY>=` 開頭的檔會被拒絕（PEM 這類多行值照常）；3xx 回應不再當成成功
- 權限（v1.15.4）：app 範圍外部服務的建立／授權需 `builder.access`＋app 擁有者或 `system.admin`；PATCH／DELETE 需租戶內任一 app 擁有者
  或 `system.admin`；金鑰需 `builder.access`＋看得到該 app；租戶層 `/egress-services` 需 `system.admin`。

## 1.68.0

### 修正：本機刪掉的 action 同步後還留在平台，發布後照樣可以被呼叫

租戶回報：本機刪掉 `actions/<name>.py`、從 `actions/manifest.json` 拿掉登記後跑 `full_deploy()`，發布回 `published`，
那支 action 仍回 200、跑的是舊程式碼；帶 `confirm_removal=True` 重發也一樣。對照平台原始碼與該 App 的發布快照核實：

- `sync_to_cloud()` 走 PATCH，只新增或覆寫，**不刪遠端檔**；`full_deploy()` 沒有接上既有的 `diff_vfs()`／`delete_remote_files()`
- 平台判斷 action 能不能被呼叫**只看 VFS 有沒有那個檔**，manifest 沒登記不會擋（`is_enabled` 預設 true）
- `confirm_removal=true` 只放行 409 `ACTION_REMOVAL`，本身不刪檔；遠端檔沒少，那道守門也不會觸發

變更：

- `scripts/aigo_sync.py`：新增 `remote_only_actions()` 與 `RemoteOnlyFilesError`；`sync_to_cloud()` 加 `on_remote_only` 參數——
  `"abort"`（**預設**）遠端有本機沒有的 `actions/` 檔時**寫入前中止並列出路徑**、`"keep"` 列出後照常同步。
  只看 `actions/` 底下：其他路徑有平台注入檔與本機不掃的檔，不拿「本機沒有」當成該刪
- `scripts/aigo_publish.py`：`full_deploy()` 加同名參數，多一個 `"delete"`——先刪掉遠端殘留再同步。
  `"delete"` 必須帶 `delete_paths`（用戶確認過的路徑）：只刪清單內的，清單外的殘留保留並列出（回傳 `remote_only_kept`）；
  清單內混進本機還有的、`actions/` 以外的路徑就整個拒絕。確認之後別人才加的 action 不會被順手刪掉
  刪除只放在這裡：`sync_to_cloud()` 收到的 `files` 可能只是部分檔案，拿它當本機全貌去刪會誤刪
- 中止訊息把 `actions/<name>.py` 與其他檔（`manifest.json`、`_shared/` 共用模組）分開列，
  後者提醒刪掉可能讓其他 action 壞掉；本機完全沒有 `actions/` 檔時另外警告不要整批刪
- ⚠️ **行為變更**：既有專案只要遠端留著本機沒有的 `actions/` 檔（最常見是起手式的 `actions/summarize_leads.py`），
  更新後第一次同步會中止。把清單給用戶確認，再用 `full_deploy(on_remote_only="delete", delete_paths=[…])`／`delete_remote_files()` 或 `"keep"`；只同步部分檔案的呼叫端要明確帶 `"keep"`
- `SKILL.md` Phase 4.1、`troubleshooting.md`（新增「刪掉的 action 還能呼叫」列）、`custom-app-dev-guide.md` §8／§26.2：
  寫明下架 action 要刪 VFS 檔、改 manifest 無效、`confirm_removal` 不刪檔
- `tests/test_sync_remote_only.py`：18 條離線測試

## 1.67.0

### 產品線判斷先問：專案進正式環境了嗎

產品線判斷原本只看需求形狀（新建）或 stack 形狀（遷入），沒有把「有沒有正式使用者與正式資料」當輸入。
新增一道最前面的判斷：

- 還沒進正式環境（全新，或有程式但沒上線）→ 先看 Custom App 做不做得到，過得了就走 Custom App
- 已進正式環境、有既有程式要搬 → 引導走 Hosted App 整搬，主流程照遷入作業手冊
- 已進正式環境、但沒有程式要搬（只有試算表／SaaS／人工流程）→ 照全新判，正式資料另外搬進平台

這是引導的預設值，不是硬規則；例外與判準寫在同一節。

變更：

- `product-line-decision.md` 新增 §0：怎麼算已進正式環境、四種專案狀態的引導方向、理由與例外
- `SKILL.md` 源頭意圖分流：要做 app 的先問這一題；§1.0 四問前先確認
- `migration-workflow.md` §2.1：新增問題零；問題二的對照表與表下各點註明只適用還沒進正式環境的系統
- `planning.md` 第 1.5 項：預設立場前先過 §0

## 1.65.0

### 統一說法：原系統本來就在用的 Supabase Auth 可以維持

規則 32 的例外寫「不得順帶採用 Supabase Auth」，`member-admin.md` §7.1 與規則 34 則寫「維持原本的 Supabase Auth 是正當選項」，
兩邊沒對齊；1.63.0 的遷入作業手冊照前者寫成「維持自家登入要先問平台」。統一為後者：

- `dev-rules.md` 規則 32：限制改為「不得在例外核准的那顆外接庫專案上順帶啟用」這些功能；原系統本來就在用、維持原樣的登入不在此限
- `hosted-migration-runbook.md` §2：原系統用 Supabase Auth 時，維持原本的登入是正當選項，不要搬進例外核准的外接庫專案；資料層靠 BaaS 的部分才是平台決議事項
- `migration-workflow.md` §2.0 第 4 類與 §2.1 對照表：註明待決的是資料層，登入本身可以維持原本的 BaaS Auth

## 1.64.0

### 延伸欄位權限分界核實＋不要登記 `dc_` 開頭的表

問題起點：「延伸欄位只開放給有 `builder.access` 的人讀寫」是否為真。對照平台最新原始碼並在測試租戶完整實測：

- **值**：成立。批取／寫值只認 `builder.access`；另有匯入（`system.data_import`）可寫不可讀。
- **定義**：不成立。建、改要 `datacenter.schema_write`（只有 `builder.access` 會 403），刪要 `system.admin`＋confirm。
- **旁路**：`dc_ext_values`／`dc_ext_field_defs` 不在引用黑名單，可登記成 app 的資料引用。
  值表走 proxy 全 500（沒有 `id` 欄），但**定義表可讀、可改、可新增、可刪**（刪會連帶刪光該欄所有值），
  proxy 不看 `builder.access`，等於任何打得開 app 的員工都能繞過 `datacenter.schema_write` 與 `system.admin`。

變更：

- `data-center.md` §10：通道表補「Data Reference 直接引用值表」一列；新增「權限分界：定義與值分開管」與
  「🚨 不要登記 `dc_` 開頭的表」兩段（含 2026-10-05 實測結果）；§7 登記段加同一條禁令
- `default-table-lookup.md`：`available-tables` 相減公式扣掉 `dc_` 開頭的目錄表
- `dev-rules.md` 規則 18：登記引用時 `dc_` 開頭的表一律不登記

## 1.63.0

### Hosted App 遷入作業手冊：從盤點、測試到切換與退場的主流程

Custom App 線有 Phase 1～5，Hosted 線原本只寫「不進 Phase 2–4、驗證用 §3.4」，盤點、UAT、測試、切換散在各章節，
沒有順序與每階段的通過條件。某遷入案實際走一輪後整理成主流程：

- 新增 `references/hosted-migration-runbook.md`：
  - 檔頭：標［負責人］的步驟（密鑰、第三方後台、舊平台、正式環境的寫入與開關）由負責人執行或逐項核准，AI 只列規格與只讀驗證
  - §0 先確認真正的正式站在哪（各環境的版本、使用者實際連哪邊、資料來源），版本不同的環境不互相佐證
  - §1 七個階段總覽與通過條件：盤點 → 隱藏假設掃描 → 建新站與 UAT → 功能測試 → 切換準備 → 切換當天 → 觀察與退場
  - §3 常駐 PaaS 的隱藏假設掃描表（計時器、回應後做事、記憶體狀態、本機檔案、單一實例、長請求、啟動一次、固定出站 IP、路徑型憑證、綁定位址）
  - §5 UAT 測試資料策略：資料表五分類、預設重建空庫＋測試資料、外部測試資源、建資料腳本的 UAT 檢查
  - §2 資料落點照規則 32（預設平台表；外接 PostgreSQL 要有平台核准紀錄）、登入由客戶與 PO 決定、UAT 結論一句
  - §4 新站先收緊可見度再 clone、排程轉發鏈前置、首次資料匯入（映射閘門、簽核流程、ID 對照、限流估時）
  - §6 功能測試順序；§7 切換準備（名冊與角色、自訂網域、全量或差異同步、去識別化資料演練、三種回滾資料處理）；
    §8 切換當天步驟（放行正式角色、改回正式目的地再開排程）與回滾；§9 觀察期與舊站退場
  - 「只換運算層、UAT＝無」的分支（前提：共用庫已有規則 32 核准或屬短期過渡例外；階段 D 在新站只做只讀與安全項）
  - 入站路徑判斷（轉發 action／webhook 需要 `public`，`internal` 會擋）、切換前只放行名單開關、規則 34 即時撤權
  - 預設表一租戶一份：首次匯入即寫進正式、同步一律差異補寫、UAT 不得寫預設表；檔案搬遷與 `file_id` 對照；使用者欄位先以信箱暫存
  - 切換當天：最後同步前原站必須已停寫入（停不了的要事先演練抓變更）；排程用單支手動觸發驗、自然週期留觀察期；原站不重新開放
  - 回滾順序：先擋新站寫入 → 停新站排程 → 處理資料 → 改回登記 → 最後才打開原站；入站端點（webhook、轉發 action）要靠寫入閘擋，擋不住的改完登記後再補抓差異
  - 正式站手動觸發只限安全或冪等不對外的工作；對外的看第一個自然週期並有人盯；403 對照只能用 UAT 專用表，不碰預設表
  - 建 UAT 時 clone、env 重建、`access-settings` 由［負責人］一氣呵成，AI 不單獨 clone；需要入站的 UAT 維持 `public`
  - 自訂網域的 `records[]` 分離與否標為未核實；外接 PostgreSQL 連線字串 env 是「`DATABASE_URL` 不搬」的例外
- 新增 `resources/hosted_migration_test_plan_template.md`：按功能列「問題／現況／怎麼修／怎麼在 UAT 測／誰做／結果」、測試資料、切換清單、待決策、未核實
- `SKILL.md`、`migration-workflow.md` §2、`uat-environment.md` §2 指向本手冊；§2.6 A 的出站 IP 標為未核實並補退路

## 1.62.0

### 遷入切換準備：外部登記項、寫死的正式資源、兩支只讀檢查腳本

遷入案實踩：env 全部對帳完，切換那天仍會一次全壞的是「登記在外面、會打進來的設定」；開 UAT 後最先出事的是
「env 沒設就退回正式值」的寫死資源（UAT 上傳寫進正式雲端硬碟、在正式主題上建訂閱）。

- `migration-workflow.md` 新增 **§2.6 切換準備**：
  - A. 外部登記項：從程式盤出被外部呼叫的端點，逐一問「誰登記、在哪個後台、誰有權改」；8 類常見登記
    （訊息平台 webhook、OAuth 回呼、推送訂閱、腳本與自動化、留在原機的排程、終端裝置、聊天 App、IP 白名單、
    SSO／進件信箱／監控探針、DNS）；
    產出切換清單與切換順序；UAT 另用一組測試登記；第三方後台由負責人改
  - B. 寫死的正式資源：找法（只印命中片段、不印整行；舊平台網域、env 讀取帶預設值、雲端資源 ID）與修法
    （非正式環境沒設就報錯；正式與否由 app 自己的 env 判斷、沒設＝非正式；CI 禁止舊網域字樣）
  - C. 檢查工具
  - §2.2 加一條指向 §2.6
- `uat-environment.md`：§3 開始前先擋住寫死的正式資源（防線先上正式再 clone）、步驟 3 資源 ID 類 key 一律換掉；§4 驗證加「正式與 UAT 不共用密鑰」「沒有寫死的正式資源」兩列
- 新增 `scripts/aigo_env_diff.py`（只讀）：比對兩個 Hosted App 的 runtime-settings，或拿對帳表檢查一支 app；
  列只在一邊的 key、空值、兩邊值相同、`env_availability` 不同。**不印任何值或雜湊**；`--expect` 缺 key 時 exit 1
- 新增 `scripts/aigo_cron_health.py`（只讀）：列平台排程的狀態、最近結果、暫停原因、過期未跑、連續錯誤；
  `--expect-action` 斷言某支 action 有排程；有紅燈 exit 1。不顯示排程 `params`
- `hosted-apps.md` §4、`event-triggers.md` §2.8 加腳本指引；`tests/test_env_diff_cron_health.py` 8 個離線測試
## 1.61.0

### 遷入案實踩：Hosted App 的定時工作與長任務、兼當加密金鑰的密鑰、外接 Supabase 補遺

某遷入案（原 PaaS 常駐伺服器 → Hosted App）搬進來後「排程跑不動」，拆開是幾件通用的事：

- `hosted-apps.md` 新增 **§2.1 定時工作與長任務**：
  - Hosted 沒有時鐘——容器內計時器縮到零就停；預設做法是**平台排程 → Custom App 轉發 action → Hosted 端點**
    （共享金鑰、Hosted 維持 `always_on=false`）
  - 時間預算取四道上限最小者（egress 預設 10／最高 30 秒、轉發 action 自己的 `timeout_ms`、排程 action 120 秒、Hosted 300 秒）；
    冷啟動：間隔短於縮容延遲（目前約 15 分鐘）的排程讓實例一直醒著，間隔長的每次冷啟動，可能吃掉 egress `timeout_ms`（預設 10 秒）而回 `timeout`（錯誤色但不計入暫停、不重投）
  - 前置照 §5.1：Hosted `public`、egress 服務與共享金鑰由人設定，AI 不代設；排程間隔受方案限制
  - **回應送出後不得再做事**（202 後背景跑、fire-and-forget 都沒保證）；長任務切段、DB 存游標、下次 tick 接著做
  - 防重複：平台自建表用單欄 unique 的 409 佔（工作|時段|嘗試號），到期 ≥ 開始＋300 秒、過期不改舊列改佔下一號、嘗試號設上限；時段用 `scheduled_at` 推算；外接 PG 才用複合唯一鍵
  - 誠實結果：平台的「成功」只代表 action 有回應；Hosted 端寫執行結果表＋健康檢查；轉發 action 吞錯或丟錯要刻意選
    （丟錯會在連續 10 次後自動暫停）
  - **排程最後才開**：盤每支工作的對外副作用 → 目的地換測試帳號 → 逐支手動觸發驗證 → owner 確認要在這個環境運作才建排程、開總開關；
    遷入正式站時新舊排程不可同時開，每支寫停舊／開新的順序
    正式站：目的地原值記進計畫、設定列由負責人改或核准、會寫業務資料的工作只在 UAT 驗、打開前改回正式值
  - 防重複補：時段＝工作週期、Hosted 端自訂硬截止、排程間隔要短於工作週期才會到期接手；
    平台 run-now 對 action 與正式觸發分不出來（`scheduled_at`＝當下），只驗轉發鏈，工作驗收用 app 單支觸發（獨立佔用鍵）
  - §2 硬規則表新增「回應送出後不得再做事」；§3.0 決策閘第一題先問能否改平台排程；§5.1 指向 §2.1
- `hosted-apps.md` §4：**兼當加密金鑰的密鑰不可隨手換新**（正式遷入由負責人沿用原值、走 app 功能路徑驗證，AI 不取得金鑰；UAT 用正式複本時預設清掉那些欄位）
- `hosted-apps.md` §7.2 外接 Supabase 補四條：直連主機只有 IPv6 → 走 pooler；連線字串密碼要百分比編碼；
  整庫匯入走 session 模式／直連並加 `--no-owner --no-privileges`；規則 32 要最小權限角色，暫以擁有者連線時的 RLS＋REVOKE＋DEFAULT PRIVILEGES 保底（不要 FORCE）
- `uat-environment.md`：步驟 9 改為照「排程最後才開」逐支驗證；步驟 3 加加密金鑰例外；步驟 9 與 §4 驗證加「DB 裡的排程總開關／通知設定列跟著資料走」
  （正式複本＝開、空庫＝關）
- `custom-app-dev-guide.md` §23.9：租約鎖改為「過期 claim 下一號、不刪舊列」（原寫法有競態）
- `hosted-apps.md` §7.2：function 的 EXECUTE 要對 `PUBLIC` 撤，且全域預設權限要不帶 `IN SCHEMA` 撤
- `troubleshooting.md`：「>300 秒」那列刪掉「改背景工作」的建議；新增「排程完全不跑／少跑」「平台顯示成功但工作沒做成」兩列

## 1.60.0

### 登入方式改為二選一：維持原系統登入，或選用 AI GO 登入

- `member-admin.md` §7.1、`migration-workflow.md` §2.4.5、`uat-environment.md` §3.5：搬遷案的登入不再預設綁在 AI GO；維持原系統自己的登入（例：Supabase Auth）是正當選項，由客戶與 PO 依案決定，遷入計畫寫明選哪一種
- `dev-rules.md` 規則 34：寫明只在選用 AI GO 登入、又保留自家認證後端時適用，不代表建議採用

## 1.59.0

### 平台實測補記（2026-10-02）

- 規則 34 補上實測：拿掉放行角色後 proxy 下一個請求即擋，資料層靠租約到期斷（約 2.5 分鐘）；工作區擁有者不受 `access_role_ids` 限制
- `hosted-apps.md`：`PUT access-settings` 的 `workspace_login_redirect` 必填
- `member-admin.md`：邀請 `redirect_url` 對新註冊者沒帶到 app

### 新增規則 34：沿用 AI GO 登入又保留自家認證後端的 app，必須做「即時撤權」

某遷入案（2026-10）盤點發現缺口：app 把 AI GO 身分橋接成自家認證後端（例如 Supabase GoTrue session＋RLS）後，
平台沒有「成員被移除」的 webhook、app token 也無法列舉受眾，proxy session 又可長達 24 小時——
被移除的人手上已發出的後端 token 在到期前照用，且後端 token 是瀏覽器直接拿去打資料的，擋頁面沒用。

- `dev-rules.md` 規則 34（★ 強制）：(1) 以 `GET /api/v1/open/members/{X-Aigo-User-Id}/context` 短週期複查，404 ⇒ 拒絕；
  (2) 每個後端 session 綁伺服器端租約（session id → user id、到期、`revoked_at`），由走 proxy 的心跳續期；
  (3) 在資料層強制（PostgREST／Supabase：`db_pre_request` 涵蓋全部表含 RLS 關閉者與 RPC，Storage／Realtime 加 RESTRICTIVE policy；
  只在單一 helper function 內檢查不夠）；(4) app 端停用於下一個請求生效；(5) 關掉或加閘後端自己的密碼登入；
  (6) 預設惰性＋模式開關，平行運行期間同庫舊站不受影響；(7) 交接逐路徑寫明撤權延遲。
  附帶：pg_net／webhook 呼叫端沒有 AI GO session，會被 proxy 擋下，要另規劃路徑。
- `dev-rules.md` 目錄補上規則 33、34，標題範圍 18–32 → 18–34；`SKILL.md` 速查表補 33、34 兩列（原表停在 32）。
- 交叉引用：`member-admin.md` §7.1、`migration-workflow.md` §2.0（BaaS 註記）與 §2.4.5、`hosted-apps.md` §6（session 24 小時）。

沒做的：不提供現成的 SQL／函式範本（各 BaaS 差異大，且尚未有可公開的驗證過版本）；不改平台行為。


## 1.58.0

### Hosted App 的平台 Storage API：`/open/storage/*`（平台 v1.16.0 起；修 #107）

skill 一直寫「Hosted App 完全沒有平台 storage 介面」（1.19.0 起，當時已回報平台）。平台 v1.16.0 補上了：
Hosted App 用容器內的 `AIGO_API_TOKEN` 打 `/api/v1/open/storage/*` 六條端點上傳／取網址／列出／刪除
「App 檔案」（拿到 `file_id`），也能打 `/open/ai-hub/*` 呼叫平台 AI。舊句會讓 builder 把遷入案的檔案層
導向錯的處理方式。**1.19.0 那筆「已回報平台」平台已補上。**

2026-10-02 在測試租戶部署一次性探針 Hosted App，零 scope 與開了 storage scope 各跑一輪，六條端點的
正常路徑與錯誤路徑全部實打（測完檔案與 app 都已刪除）。

- `references/hosted-apps.md` 新增 **§5.2 平台 App 檔案與平台 AI**：授權三開關（`storage.read`／
  `storage.write`／`ai.hub.invoke`，授予即發布）、端點表附實打結果、實打才知道的坑——
  `upload` 回 200 不是 201、`url` 回的 `expires_in` 小於 3600、presign 的 `Content-Length` 有簽進簽章、
  `list` 會列出 `pending`／`cancelled`、四種 404 同形、刪 Hosted App 不會清檔（原始碼核對）；
  **prod 的 scope 閘目前不擋**（零 scope 全部 200），仍要求先開開關；以及在容器內驗證的方法
- `hosted-apps.md` §7 持久化表加「平台 App 檔案」一列；§7.1 補檔案／附件遷入（存 `file_id`、在容器內搬）；
  檔頭部署落差改為 prod＝v1.16.0，`POLICY_GATE_MODE` 改為 v1.16.0 的 prod manifest 已是 on
- `custom-app-dev-guide.md` §12.1 刪掉「Hosted 完全沒有 storage」，改指 §5.2；§29 通道表的 Hosted 列補 `storage`／`ai-hub`
- `dev-rules.md` 規則 32、`migration-workflow.md` §2.1、`resources/project_deconstruction_template.md`：
  寫明 Hosted 線的 Storage API 就是 `/open/storage/*`，檔案層和資料層一樣是必做的改寫工項

## 1.57.0

### 平台問題回報改用 AI GO 身分驗證登入（回報後端支援後生效）

回報後端原本任何人都能註冊帳號、建卡沒有頻率限制；skill 是公開的，後端網址人人看得到，等於任何人都能
大量灌卡到開發團隊的看板。回報後端新增「用 AI GO token 驗證身分」的登入，並加上建卡／附圖頻率限制；
skill 這版改走新登入。

- `scripts/report_issue.py`：租戶網址是 `https://<租戶>.ai-go.app` 時，先用 AI GO access token 呼叫回報後端的
  `POST /api/auth/aigo`，後端向平台確認身分後才發回報 token；聯絡信箱一律是驗證過的 AI GO 信箱。
  **AI GO 密碼不再用來衍生回報帳號**，只送 token（https）。
  - 後端尚未支援（404／405）、5xx 或連不上 → 退回舊的衍生帳號流程並提示一次
  - token 無效（401）→ 重新取得一次再試；仍失敗就請使用者重新登入，不退回舊流程
  - 被限流（429）→ 顯示要等多久並結束，不自動重試
  - UAT、localhost、非 https 的網址 → 直接走舊流程，不送 AI GO token；回報後端網址不是 https 也不送（localhost 例外）
- 驗證登入與舊流程是兩個不同的回報帳號：切換後 `list` 看不到舊帳號的回報、`show <舊 id>` 可能 404
  （回報仍在開發團隊那裡）；`list`／`show` 遇到這種情況會提示一句。
- `references/issue-reporting.md`「機制與隱私」同步；新增 `tests/test_report_issue_auth.py`。

## 1.56.0

### Hosted App 的 `aigo` CLI 加版本閘門——瀏覽器登入需 ≥ 0.5.0

2026-09-26 實際踩到：CLI 0.4.0 的 `aigo login` 開的是 apex `https://ai-go.app/auth/cli`，
而平台自 2026-08-05 起 apex 登入一律 401「帳號或密碼錯誤」（與密碼錯完全同形、頁面照樣渲染），
agent 只能反覆要求「請完成登入」，每次部署都卡在同一處。skill 先前對 CLI 版本零認知。

**skill 本身沒有相容性斷裂**（停在舊版 skill 不會讓平台呼叫失敗），斷的是舊版 CLI：拿 < 0.5.0 走
瀏覽器登入永遠失敗，且失敗訊息指向密碼。Deploy Token 路徑（`aigo login --token`／
`AIGO_DEPLOY_TOKEN`）不受影響。

- 新增 `scripts/aigo_cli_check.py`（零相依）：找 `aigo`（PATH → `~/.local/bin`）、讀版本、
  比最低版 0.5.0 與 GitHub 最新 release。**fail-open**：抓不到最新版只是「未知」不擋；只有
  找不到／讀不出版本／< 0.5.0 才回非零。附 `tests/test_aigo_cli_check.py`（unittest，19 例）。
- `hosted-apps.md` §3.3：版本閘門段（任何 `aigo` 指令前先跑）；0.5.0 的登入契約
  （`--workspace`／`AIGO_WORKSPACE`，非互動沒給直接報錯，只影響登入頁不寫 profile）；
  **⚠️ 不要 `aigo update`**——到 0.6.0 為止所有版本的 update 都抓一個私有 repo，一般使用者必
  `gh: Not Found (HTTP 404)`（實測），更新一律重跑公開 installer。
- `hosted-apps.md` §3.1：CLI 兩條起手路徑——既有 app 只部署用 Deploy Token；建新 app／
  session-only 由用戶自己 `aigo login --workspace`。「優先 Deploy Token」不能變成建 app 的死路。
- `SKILL.md`：Phase 1 加 Hosted 的 CLI 一行；驗證快速參照的 Hosted 線加「任何 `aigo` 指令前 →
  版本閘門」；錯誤處理加「CLI 登入 401 先查版本與 host」。
- `troubleshooting.md`：新增「`aigo login` 正確帳密仍 401」（三步：版本 → 開到的 host →
  成員／帳密；API 端看 `X-Auth-Error-Code` 的 `workspace_required`／`workspace_not_found`）與「`aigo update` 404」兩列；原本籠統的
  「401＝token 過期」收窄為 API 呼叫。

沒做的：不自動從 `base_url` 推 `AIGO_WORKSPACE`（空值、繼承到不相干環境變數的邊角太多，
由用戶帶 `--workspace`）；不改 `aigo_auth.py run` 的執行邊界。

## 1.55.0

### 對齊 prod v1.15.4：openapi 停供、Hosted 拿得到身分、records 運算子補齊

平台 prod 由最新 `v*` tag 部署（2026-09-30 為 v1.15.4），main 只進 UAT。對照 v1.15.4 原始碼，skill 有幾處已與 prod 不符。

**openapi.json 停供**（prod 與 UAT 都不再提供 `/api/v1/openapi.json`、`/docs`、`/redoc`）
- `scripts/aigo_data.py`：`call --all` 改由回應本身判斷分頁（先看回應帶回的 `skip/limit`、`page/page_size`、`offset`；
  只有 `{items,total}` 時用 page；裸 list 用 skip/limit），遇到重複頁就停；新增 `--paging auto|page|skip|offset|none` 覆寫。
  `openapi` 子指令保留但改印停用說明（exit 2）。新增 `tests/test_data_pagination.py`。
- `perm-check` 對照更正：`/members*` → `hr.member_manage`；`GET /members/roles` 只需登入；`/erp/analytic/*` → `accounting.*`；
  `/erp/partner-banks*` → `system.partner_banks`。
- 文件（SKILL.md、README、data-operations、troubleshooting、issue-reporting、pre-report-self-grill、dev-guide、platform-behaviors）
  拿掉「以 openapi 為路由權威」「查 prod openapi 判部署落差」：路由事實以 references 為準；要確認路由存在就直接打
  （404 `Not Found`＝沒有這個 method＋path；405 最可靠；422、業務 404 可能來自相鄰 `/{id}` 路由，不當證據）；部署落差＝prod 跑 tag、main 先上 UAT。舊的「以 prod openapi 核對」改標為歷史。

**Internal Hosted App 拿得到登入者身分**
- auth-proxy 注入 `X-Aigo-User-Id`／`-Tenant-Id`／`-App-Id`／`-Population`（client 自帶的會被剝掉；只在登入後的 internal 請求出現）；
  角色與權限用 `GET /api/v1/open/members/{user_id}/context`（`AIGO_API_TOKEN`）查，受眾外回 404。
- `hosted-apps.md` §6、`member-admin.md` §6、dev-guide §29、`troubleshooting.md`、`product-line-decision.md` 改寫，
  拿掉只因「拿不到身分」而存在的繞路建議；§29 補 `/open/members` 前綴。

**其他 prod 已上線的差異**
- records 篩選運算子：text＝`eq`／`ne`／`in`／`not_in`／`is_null`／`contains`；number／date／datetime 另有 `gt`／`gte`／`lt`／`lte`；
  json 只有 `is_null`（`data-center.md`、`troubleshooting.md`、dev-guide、`platform-behaviors.md`、`aigo_data_center.py` docstring）。
- 租戶排程上限 50 → 100（過渡值，`event-triggers.md`）。
- `scripts/aigo_runtime_verify.py`：`duration_ms` 為 null 不再 crash；回傳檔案的 action 不再誤判為沒有結果。
- `hosted-apps.md` 檔頭的 prod 版本標記改為「prod＝最新 `v*` tag，main 只進 UAT」；`POLICY_GATE_MODE` 現況改為「v1.15.3、v1.15.4 都沒帶，等平台 1.16.0」。
- `planning.md` 規劃陷阱、`SKILL.md` 參考文件索引同步 Hosted 身分說法。

## 1.54.0

- 對接 AI-GO #1673：同步前查詢 app limits，以目標服務的值預檢合併後 VFS；移除腳本內的 VFS 鏡像常數。
- 編譯與發布都顯示 skipped_files；full_deploy 保留完整診斷。舊服務未回報時明確標示未知。
- 請先部署支援 limits 的平台版本；端點不可用時只警告，仍由實際編譯判定，不臆測額度。

## 1.53.0

### §7.5 補上 `builder.access` 例外：擋下模式＋已登記引用時前端 SDK 不會 403

平台 2026-09-15 起，internal app 前端 SDK 的自建表記錄 CRUD 在三個條件同時成立時免檢 `builder.access`：
請求帶 app-scoped token、租戶已切到 app 範圍閘的擋下模式、app 已登記該表引用。文件原本寫「一般員工必 403」，
在這種租戶照字面判斷會把正常結果當異常。

- `data-center.md` §7.5 新增「例外：什麼時候不會 403」，列出三個條件（只限記錄 CRUD；列表／讀結構、圖片端點不在例外內），並說明例外成立時**仍一律包 Server Action**
  （跨租戶不一致、例外成立時沒有逐人授權）；§2 提醒、§7 前端 SDK 警語、§7.5 通道表同步改寫。
- `dev-rules.md` 規則 31、`review-workflow.md` 破口偵測、`troubleshooting.md` 對應列的「必 403」改為「會 403＋例外」，
  規則本身與「標記為必改」不變。
- `scripts/aigo_review.py` Review 報告與註解的同一句同步改寫（偵測邏輯不變）。

## 1.52.0

### 回報只有一條管道；app 讀寫自建表要先登記引用

兩張平台回報卡，RD 查證後都判定是 skill 文件的問題，這版補上。

**回報去處統一**：`issue-reporting.md` 與 `pre-report-self-grill.md`（Q5.4、§3 出口表）把「文件缺口」
導去 skill repo 開 GitHub issue，和 `SKILL.md`「問題回報」的 Scrum 卡流程互相矛盾，agent 照字面走會發錯地方；
同一條管道在不同文件裡還有不同名稱。

- `issue-reporting.md` 開頭寫明**只有一條管道**（`report_issue.py submit` → 開發團隊 Scrum Board），
  不替使用者到 GitHub 開 issue；統一稱「平台問題回報」，「意見卡」「回報卡」等說法都指這條。
  「要回報」清單加**文件缺口**（標題冠「【文件缺口】」）；「刻意的能力邊界」改成「文件已經寫了的不報」。
- `pre-report-self-grill.md` Q5.4 與 §3 出口表：文件缺口改走同一條 `report_issue.py`，並寫明這類回報
  已排除清單要列什麼、預期段怎麼寫才不會被開藥方閘門擋下。
- `SKILL.md`「問題回報」補同一段單一管道說明。

**自建表要先登記引用**：資料中心的 app 範圍閘逐租戶切到擋下模式後，帶 app 身分的呼叫（含 `ctx.db`）
碰到**沒登記引用**的自建表會回 404「自建表不存在」——這是設計（不透露表存在），但文件從沒寫過這個前置步驟，
照 `data-center.md` §7 的 Server Action 範例寫就會卡住。

- `data-center.md` §7 新增「app 讀寫自建表要先登記引用」：為什麼要登記、哪條建表路徑會自動登記
  （Builder AI 建表、套用模板會；REST 與資料中心 UI 不會）、兩條補登記路徑（`POST /api/v1/refs/apps/{app_id}`，或 Builder「資料與 API 權限」分頁
  「待允許的資料表」按「允許」，後者需 `builder.manage_access`）、登記後不必重新發布、未切換租戶測過不算數。
  Server Action 範例前加前置提醒；§7.5「正確寫法」補一條；另記登記了但沒給該動作是 403、`columns` 是白名單。
- `data-center.md` §7 REST 速查表：建表／改表／加欄／改欄的權限由 `system.admin` 改為 `datacenter.schema_write`，
  與 §2 及平台原始碼一致（刪表／刪欄仍是 `system.admin`）。
- `custom-app-dev-guide.md` §11、§19 決策流程第 5 步與兩軌差異表、§20 補同一個前置步驟；§29 結構操作權限同步更正。
- `dev-rules.md` 規則 18 與 `migration_mapping_template.md` 的「建表需 `system.admin`」同步更正，並補登記引用。
- `data-center.md` §7 External 列表說明、`hosted-apps.md` Open Proxy 段「自建表整租戶可用、不用加引用」
  同步更正：`/ext`、`/open` 同樣受這道閘，擋下模式下 `GET /tables` 只列已引用的表；External 終端使用者另需
  `is_end_user_accessible`。Builder「待允許的資料表」寫明是被擋下後的補救，事前登記一律走 API。
- `CONTEXT.md` 自建表條目、`data-center.md` §1 補「每支 app 要先登記引用」，並更正結構權限；
  §7 列表／讀單表權限補上 `datacenter.schema_write`。
- `troubleshooting.md` 新增一列：`ctx.db` 拋「自建表不存在」但表看得到 → 補登記引用，不是平台 bug、不回報。
- `scripts/aigo_data_center.py`：結構操作 403 的提示與 docstring 改成 `datacenter.schema_write`（刪表／刪欄仍是
  `system.admin`）；`PermissionDenied(needs="system.admin")` 是降級流程用的判斷值，邏輯不變。
  `SKILL.md`、`troubleshooting.md` 的 403 分辨說明與 `aigo_e2e.py` docstring 同步更正。
- `hosted-apps.md` Hosted 網域白名單改寫成由用戶在 Builder 設、AI 不代設（與 1.51.0 人工設定政策一致）。

## 1.51.0

### 人工設定政策：外部服務／金鑰由人在 Builder 手動設，AI 不代設、不當 bug 回報

某租戶開發 app 時（2026-09-22），AI 依 skill 走流程、試著用 API 設外部服務與金鑰失敗、遍查文件
找不到做法，就自動回報成 Urgent 單「無法以 API 設定外部服務與金鑰，需改用手動」。RD 定案：**這是刻意
的人工關卡**（安全考量——不讓 AI 寫下使用者看不懂的設定、或把資料送出站外），平台不調整，skill 要改。
平台原始碼核對：Builder 範圍的 egress／secrets 寫入 API **技術上開發者叫得到**
（`builder.access`，建立／授權另需 App 擁有者或 admin），所以這是**工作流程政策**，不是 API 不可用——
1.47.0 把 Builder 頁寫成「主要入口」又附 API 路徑，等於暗示 AI 可以走 API，這版改掉。

- `SKILL.md` Action 硬規則新增第 5 條**人工設定政策**；「錯誤處理」改成先按 `gaps[].kind` 判定
  「等待人工設定」、把缺項交給用戶、不回報、不為了證明去打設定寫入 API；「問題回報」加**優先排除**。
- `custom-app-dev-guide.md` §25.2 拿掉 API 路徑、加人工設定政策方框；§25.3 表列與準則補「人工完成，AI 不代設」
  與第 6 點「這是等待人工設定，不是 bug」；§26.2 金鑰那行改「由使用者手動設定，AI 不代為寫入」。
- `uat-environment.md` §3 步驟 5–6 改成**人工交接**（AI 列出 slug／base_url／key_name，用戶在 Builder 設），
  寫入 API 全部移到新增的**附錄 A**，標明「僅供人員自行執行的 provision 腳本，AI 開發流程中不呼叫」；
  唯讀查詢與 `egress_preflight()` 不受限。
- `issue-reporting.md`「刻意的能力邊界」清單、`pre-report-self-grill.md` 新增 Q4.5b 與 Q6.1 的排除：
  排除範圍**精準到四種 `gaps[].kind`**，人工操作 Builder 本身失敗或設定後結果矛盾仍照常自審。
- `scripts/aigo_publish.py` 的 409 `EGRESS_NOT_READY` 提示與 `egress_preflight()` 訊息改成人工交接措辭
  （邏輯不變、仍不自動帶 confirm）；`troubleshooting.md`、`platform-behaviors.md` 與 §25.4 的 `timeout_ms`
  幾處「去 Builder 建立／啟用／設上去」祈使句改成「請用戶到 Builder…」——AI 有瀏覽器工具，代操作 UI 也在禁止之列。

## 1.50.0

### 遷入必做：原專案環境變數逐顆盤點、對帳、提醒人設定

遷入案實踩：搬上 Hosted App 後主流程正常，但備份、第三方同步、AI 呼叫幾支排程每天默默失敗——
原系統的服務帳號憑證（還是**指向本機檔案的路徑型**）、第三方 API key 沒在新環境設，DB 設定表裡的
設定列也因資料重新開始而缺席；平台排程照樣顯示成功，沒人發現。

- `hosted-apps.md` §4「遷入既有系統時要重新提供的 env 清單」改成**必做流程**：
  從程式碼、`.env.example`／compose、**原託管平台 env 設定頁**、本機排程四個來源盤出全部 key →
  對帳表（用途、類型、處置、`runtime`／`build`、是否已設）→ 沒設的逐顆列給用戶、請負責人設定
  （值由人貼，不在對話傳）→ 每列用途實跑驗證。清單沒清空不得回報遷入完成。
  另補三個常見漏項類別（路徑型服務帳號憑證要改值型、只有單一功能用到的 API key、排程金鑰）、
  「兩側都要改」（換了新值的密鑰與新網址，外面打進來的一方也要同步）、「設定不只在 env」（DB 設定列）。
- `hosted-apps.md` §3.4：遷入列的驗收改成「對帳表的尚缺清空」。
- 對帳表每列標**目標位置**（Hosted env／Custom App `ctx.secrets`／留原機／DB 設定列），「尚缺」只算目標需要而未設的；
  `build`／`both` 的值設定後要重建部署才生效；Custom App 線另寫落點（「服務」tab，無 runtime-settings GET）；
  盤點只輸出 key 名不印原始設定行；遷入與 UAT 的密鑰由負責人設定、AI 不代填；尚缺未清空＝不得交付。
- `migration-workflow.md` §2.2、`project_deconstruction_template.md`：環境變數列加上四來源逐顆盤點，指向上述流程。

## 1.47.0

### 遷入案實踩：Hosted 打包兩坑、Next 15 綁定症狀、BaaS 為後端的第四種 stack 形狀

某遷入案（2026-09-22 實踩；Next 15.5 standalone ＋ BaaS 當後端）踩出來的，分四個檔補：

- `hosted-apps.md` §2：**fallback 成 static 站最常見的觸發是「tarball 裡沒有 Dockerfile」**——
  部署會 `active`、全站 404，所以沒人翻日誌。三個判讀訊號：`Build Plan │ provider │ static`、
  `load build definition from Dockerfile: 1.04kB`（zbpack 自產的 caddy Dockerfile）、
  runtime-logs 全是 caddy 的行。另補「app 在子目錄（`app/`）不算 monorepo」。
- `hosted-apps.md` §2 綁定介面陷阱：**Next 15.5 拿到 pod 名 `HOSTNAME` 是必現的啟動失敗**
  （`getaddrinfo ENOTFOUND <pod 名>`），不是原本記的 Next 16 競態；綁對時字樣是
  `Local: http://localhost:8080` ＋ `Network: http://0.0.0.0:8080`，判讀改看「有沒有 pod 名」；
  Dockerfile 的 `ENV HOSTNAME=0.0.0.0` 蓋得過平台注入值（實測）。
- `hosted-apps.md` §3.2 新增「★ 打包原始碼 tarball 的兩個坑」：`.dockerignore` 排掉 Dockerfile
  自己；bsdtar 的 `--exclude` 比對**任一路徑片段**，一行根目錄的 `supabase` 連
  `app/src/lib/supabase/` 一起排掉（`Module not found`）。**不要 `tar --exclude-from=.dockerignore`**。
- `hosted-apps.md` §3.4 項目 ④：**生產模式不逐筆印請求的框架**（Next standalone）拿不到
  「runtime-logs 看得到請求」這個證據，改由**回應**舉證（version marker ＋ 非打到資料層
  生不出來的動態內容）。§4 補 `NEXT_PUBLIC_*` 標 `both` 已實證到得了 CodeBuild 的 `next build`
  （不需 `--build-arg`；Dockerfile 仍寫 `ARG`＋`ENV` 兩條路都吃）。§8 補三行無害的建置噪音。
- `migration-workflow.md` §2.0／§2.1：stack 形狀結論三選一改**四選一**，新增
  **「BaaS 為後端、瀏覽器直連」**（辨識訊號：前端大量 BaaS client 直查、數十到數百條 RLS、
  數十支 SQL function、Auth 發的 JWT）。預設 **Hosted App 整搬**；**資料層待平台決議**——
  規則 32 的例外只限關聯式 PostgreSQL，不含 Auth／Storage／Realtime／Edge Functions／pg_cron，
  這一型不被涵蓋（本版**不動規則 32**，只把落差寫成要提出的決議事項）。
  另立前置步驟「**先取正式庫 schema-only dump**」：211 支手動貼上去的 migration 裡 7 支綁正式資料列、
  1 個被 5 支引用的欄位 repo 裡沒建過——repo 不是 schema 的正本。
- `uat-environment.md` §0：只換運算層、DB／schema 不動時可以不另建第二顆庫，但結論要寫
  `UAT＝無；理由…；風險：驗證期間寫入即正式資料`，且因為確實有正式資料與對外副作用，要經 owner 簽核。

## 1.46.2

### 修正：同步腳本的 VFS 檔數上限仍是 200，與 1.46.1 改過的文件矛盾

1.46.1 把文件上的上限改成平台實際值 500，但 `scripts/aigo_sync.py` 的 `MAX_FILE_COUNT`
還是 200——超過 200 檔的專案在 `read_local_files` 就被本地腳本擋下，根本送不到平台。
改為 500，與 `infra/builder/compile.go` 的 `MaxFileCount` 一致。

一併修正單檔大小的比法：原本比的是**字元數**，平台比的是 **bytes**。中日韓文字多的檔案
可能字元數未滿 100 萬、bytes 已超過，本地放行後被平台**靜默跳過**（1.46.1 補的那條警告）。
改為以 UTF-8 bytes 判定，超限在本地就報錯。

## 1.46.1

### 修正：VFS 檔案數上限 200 → 500（文件與平台不符）

查對平台原始碼 `infra/builder/compile.go:16` `MaxFileCount = 500`（Python 端鏡像
`backend/app/services/typecheck.py:30` 同值），本 skill 長期記載的「200 檔」是錯的。
方向是**低估**——agent 會把 app 切在 200 檔以內，白白放棄一半額度。

一併修正與補充：

- 單檔上限寫明為 **1,000,000 bytes**（不是 1048576）——`compile.go:17`
- 補上文件從未記載的行為：**單檔超限不報錯，而是靜默跳過**（`compile.go:263` 只寫 log
  然後 continue），該檔不進 bundle 但編譯仍回報成功，症狀延後到執行期才浮現。
  檔數超限才會回傳 error（`:252`）

修正處：`SKILL.md` 規則 14、`references/custom-app-dev-guide.md` §4、
`references/migration-workflow.md`。

### 治本：數值改由平台 API 提供

平台目前沒有任何端點揭露這些限制，外部工具只能抄，抄錯也無從發現。已向平台提案
增設 `GET /api/v1/builder/apps/{app_id}/limits`（urfit-tech/AI-GO#1673），比照現有的
`crons/quota` 端點。**端點上線後本 skill 改為呼叫 API，以 API 回傳值為準，文件不再記載數字。**

## 1.46.0

### 規則 32 改寫：自帶 DB 仍預設禁止，唯一例外是平台工程師核准的「租戶級外接 PostgreSQL」（ADR 0032）

背景：已有遷入案在平台團隊知情下外接 Supabase，而 skill 與平台 spec（2026-09-15「租戶自帶 DB」已否決）
都寫禁止——「規則說不行、執行上放行」，下一個撞到交易／FK／RLS 缺口的案子會問為什麼那個可以。
平台 ADR 0032（2026-09-21 起草，**待核准**）把它收斂成有條件的例外；本版讓 skill 引用它，但規則本身不依賴它：
例外只存在於該案 issue 上具名工程師的核准紀錄，ADR 被改號、否決或未公開都不改變這句。

- 規則 32：預設不變；例外**只能**由具名 AI GO 工程師核准並在平台側建立，builder 只整理證據提申請，
  不得自己開庫、發憑證、切落點。觸發條件是**逐項**能力（交易／FK／唯一約束／列鎖／RLS）經部署版本實測缺，
  「T01–T35 還沒做完」不算。粒度一租戶一顆＋UAT 另一顆、服務以 schema 分；只限關聯式 PostgreSQL，
  Storage／Auth／Realtime／pg_cron 不在內；回程條件必填。核准前例外不生效。
- 同語意四處（`product-line-decision.md` 能力邊界表、`migration-workflow.md` §2.1、兩個 resources 模板）只留一句＋
  「見 dev-rules.md 規則 32」，全文只在 dev-rules.md 規則 32 一處（一正本多指標，避免五份漂移）。

### 外接 Supabase 的營運注意（`hosted-apps.md` 新 §7.2）

外接 Supabase 灌正式資料實測（2026-09-21）踩到的七條：只連 6543（session pooler 15 條，冷啟全站 500）、
`sslmode=require` 會被 node-postgres 拿去驗 Supabase 自家 CA、`statement_timeout` 預設 2 分鐘、
**磁碟自動擴 24 小時只准 4 次＋組織 spend cap 把上限鎖在 8 GB**（一次灌幾百 MB 暫存就 `No space left`）、
WAL 起跳 1 GB、RLS 零 policy 換角色會讀空、serial 跳號。切換前要關 spend cap（帳單決定）。
數字是 2026-09-21 的實測與面板讀值，不是平台契約，段首有標示。

### 事實更正：Hosted App 出站自 v1.15.2 起不再只放 443（`hosted-apps.md` §7.1）

平台 v1.15.2（PR #1641）把 `allow-hosted-app-egress` 改成公網 IPv4 任何 TCP 埠
（排除 RFC1918 與 169.254/16，不含 UDP）；2026-09-19 從租戶容器實測 5432／6543 connected。
舊文「直連 DB 在網路層就不存在」作廢，改成「網路層通（IPv4），但那不是授權」。

### `POLICY_GATE_MODE` 現況更正（`hosted-apps.md` 開頭與 §5，獨立一行）

prod manifest 已於 2026-09-17 改 on（`00d4c86c`），截至 2026-09-21 未隨 tag 發版；下一個 tag 生效後，
Open Proxy 以 app 身分讀到帶 `$user.*` 規則的表會整列 403。

## 1.45.0

### 規則 33：每支要上正式的 app 都要有「UAT 結論」（新 reference `uat-environment.md`）

既有 AI GO 專案普遍沒有 UAT：Custom App 部署腳本一律寫死正式站，Hosted App 沒有第二顆，
「測試」不是在正式 app 灌 demo 資料就是換個租戶。本版把第一個遷入案搭 UAT 的做法抽成通則。

- 規則 33 是**決策閘**不是無條件蓋一套（比照 `always_on` §3.0）：計畫寫 `UAT＝有；拓撲 X` 或 `UAT＝無；理由；風險`，
  判準是正式資料會不會被污染、有沒有對外副作用。落點：需求盤點表新增 §四.2、Phase 5 里程碑、`hosted-apps.md` §3.4 決策表。
- `version-test` 草稿版**不是** UAT（同一個資料落點）。
- `references/uat-environment.md`：鏡像**實際拓撲**（不是一律 clone 一顆 Hosted）、`-uat` 命名（`url_name` 發布後凍結、
  中文名為 `null` 要自己指定）、資料庫一定分開、建置九步——含 **clone Hosted 會整包複製正式 env／`visibility`／
  `access_role_ids` 且立刻起 pod** 的窗口與可見度重設、runtime-settings 全量替換所以要白名單重建、egress 授權的
  正確 body 形狀、secrets 成對注入、clone 不帶預設表引用——驗證表、維運與退場。
- **租戶只有一個**：UAT 入口掛 UAT 專用角色只發給測試者，不沿用正式白名單、不為 UAT 邀整批人。

### 使用者與登入綁在 AI GO：兩道門的正本（`member-admin.md` §7.1）

搬進 AI GO 的 app（含外接庫的）登入一律由 AI GO 負責：先過「租戶成員＋app 角色」這道平台的門，app 自己的名單才是
第二道；第二道門的身分怎麼來依產品線不同——Custom internal 有 `ctx.user_id`，**Hosted 平台不注入任何身分**（§6），
要靠入口換票。app 名單上的 `can_login`／`is_admin` 是業務屬性，不是授權來源（與 §3.6 一致）。
遷入計畫要有名單對照；邀請是客戶（租戶管理員）的事，遷入者只交清單。`migration-workflow.md` §2.4.5、
`uat-environment.md` §3.5 都改成指回這裡。順手把 `custom-app-dev-guide.md` §25.2 的「唯一入口」改成
「主要入口」並列出外部服務與 secrets 的 API 路徑（端點核自平台原始碼）。

### 遷入盤點補兩列：原雲端拓撲、本機／外部微服務與排程（`migration-workflow.md` §2.0、解構模板）

既有「附屬」列只點名排程與整合，沒問「跑在誰的機器、依賴什麼內網資源、遷入後去哪」。遷入案常見
web repo 之外另有幾支只在同事本機跑的東西（讀內網 ERP 的人員同步、通知重試、靠本機工具的分析、部署腳本），
沒盤到的話遷入後第一個排程日名單就不更新，而且沒有錯誤訊息。新列要求每支三選一落點
（搬平台排程／留原機改指向／退役）＋切換順序與回滾；解構模板同步加兩列。

## 1.44.0

### SKILL.md 瘦身：1092 → 471 行，主檔只留路由與硬閘門

官方 Skill 規範建議主檔 **500 行以內**（Anthropic skill authoring best practices），本檔原本 1092 行、
約 3 萬 token——**一觸發就先吃掉三萬**，而且規則埋在細節裡。issue #76「已存在的規則沒被執行」
最可能的成因之一就是這個：主檔長到 agent 讀不完就開始動手。本版只搬家與濃縮，**沒有改任何規則語義**。

搬出去（原文完整保留，主檔留路由與閘門）：

| 原本在主檔 | 行數 | 搬到 | 主檔留下 |
|---|---|---|---|
| Phase 3 核心規則 18–32 | 218 | **`references/dev-rules.md`**（新） | 16 列速查表（編號＋標題＋★／⚠️ 標記） |
| Phase 1.5 §1.0 四問＋計畫九項＋閘門 | 199 | **`references/planning.md`**（新） | 四問表、計畫九項表、閘門五條 |
| Phase 1 租戶網址／三層模型／config／設定流程／憑證 | 130 | **`references/environment.md`**（新） | 三條硬規則＋最短設定路徑 |
| Phase 0 九步細節 | 71 | **`references/review-workflow.md`**（新） | 九步概要＋三道不可跳過的盤點 |

濃縮（內容原本就與 reference 重複，主檔不再重述）：

- 「問題回報」58 → 17 行：五步與三個硬條件（行為不寫解法／`--ruled-out`／`--user-confirmed`）
  留在主檔，指令與規範回 `issue-reporting.md`
- 「Server-Side Action 撰寫」72 → 32 行：`ctx` 清單回 dev-guide §7，主檔只留四條硬規則與兩道逾時的分辨
- 「錯誤處理」38 → 16 行：狀態碼語義與「指向 Egress 就停止改 code」留下，細節回 `troubleshooting.md`

其他：

- **13 份 reference 補上目錄**（官方建議超過 100 行要有，之前一份都沒有）——
  Claude 預覽檔案時會只讀開頭，沒目錄就看不到全貌
- 規則 18 以後的交叉引用從「SKILL.md 規則 N」改指 `dev-rules.md`（10 個檔案）

未做（下一步）：reference 之間仍有互相引用（官方建議只保持一層）、eval 仍未建立。

# Changelog

版本號採 [Semantic Versioning](https://semver.org/lang/zh-TW/)。
**每次改動 Skill 內容（SKILL.md / CONTEXT.md / references / scripts）都要同步更新 `VERSION`**，
否則使用者端的更新檢查（`scripts/check_update.py`）不會提示。

## 1.43.0

### issue #80：app 的身分/ACL 來源、薪資家族、available-tables 混表、延伸欄位與 proxy 面（7 項逐條實測）

一個 82 張自建表的遷入案盤點錯了三處，逐條回平台原始碼核對＋2026-09-16 測試租戶實打之後，
7 項裡 5 項成立、1 項現象成立但提的規則不可用、1 項的一半是誤判。

**🔴 最貴的那一條，結論與回報相反**：回報主張「app 該打 `GET /api/v1/members` 拿 email／角色，
把 ACL 交給平台成員面」。實打確實回 200，但**那不是能力**——

- **路由軸**：成員面不在 app-scoped token 的 route catalog（`core/app_scope_routes.py` 的
  `BROWSER_ROUTES`），被判 `route_not_registered`；該判定只有 `APP_SCOPED_TOKEN_MODE=enforce`
  才轉 403，`audit` 記完 log 放行，而 prod／UAT 現役值都是 `audit`。實打證據：一個 `scopes`
  只有 `["db.read"]` 的 token，打 `/members`、`/members/roles`、`/invitations`、`/auth/me` 全 200。
- **權限軸**：`GET /api/v1/members` 掛 `require_permission("hr.member_manage")`（`api/members.py`）。
  開發者帳號多半有、**一般員工沒有** ⇒ 照這條做會得到「自己測全綠、使用者全 403」的 app。

- `SKILL.md` 規則 23 新增兩條 ★：禁止把成員管理面當 app 的身分來源；「打過回 200」不是能力證明
- `member-admin.md` 新增 **§3.6「app 的 ACL 來源」**來源對照表（前端快照／`ctx.user_permissions`／
  `access_role_ids`／`hr_employees`），並**修正一處事實錯誤**——`GET /api/v1/members/roles`
  是**登入即可**（`get_current_user`），原本標成 `system.roles_manage`；同時補上缺漏的
  `GET /api/v1/members` 那一列與其 `hr.member_manage` 閘
- `custom-app-dev-guide.md` §29 通道表新增「身分與 ACL 的來源」列，並標明 `/refs` 與平台管理面
  不在 catalog 內、今天打得到是 audit 放行
- `hosted-apps.md` 的 401 條目補「這只適用 Hosted，internal 是另一回事但同樣不能用」

**🟠 薪資家族**：`hr_payroll_settings`（15 欄）／`hr_payroll_runs`（17 欄）／`hr_payroll_bonus_rules`
（14 欄）**可引用**，原文一句「薪資明細與合約表不可引用（黑名單）」語感上把整族關掉。
但回報主張的「403＝授權決策、404＝租戶不存在、可能隨版本出現」是**誤判**：
`hr_payroll_contracts`／`hr_payroll_slips`／`hr_salary_items` 的 404 就是黑名單
（`references.columns` 濾掉黑名單後查無此表），判準在 `utils/table_inspector.py`——
薪資族 ∧ 可指向個別員工 ∧ 有金額欄。`default-table-lookup.md` 改寫該列並新增 403／404 對照表，
明寫**不要把這三張排進「等平台補上」的待辦**。

**🟠 `available-tables` 混著自建表**：這是刻意設計（否則引用 UI 列不出自建表）。
回報提的辨識規則「濾掉 `_[0-9a-f]{6}$` 尾碼」**不可用**——自建表實體名由
`generate_physical_name` 生成，唯一化尾綴是 `_2`／`_3` 不是 hex。測試租戶實測 375 張裡
**139 張是自建表，該規則命中 0 張**。改成兩份精確相減：
`available-tables` − `GET /data-center/tables` ＝ 預設表。

**🟡 延伸欄位建欄**（`data-center.md` §10）：補 body 形狀（必填只有 `display_name`＋`field_type`）、
`field_key` 被忽略、實體名由 `display_name` 生成且建後不可改。回報留的開放問題
「第二個中文名會不會撞到同一個 `ext`」——**不會**，實打是 `ext`／`ext_2`／英文名原樣，
與自建表的 `tbl_2`／`col_7` 同一支函式。新增硬規定：延伸欄位 `display_name` 一律用英文。

**🟢 刪欄**：檔頭「刪欄仍未實測」已拆——走完 impact → DELETE `?confirm={physical_name}` → 表回 `[]`，
並記下不帶 confirm 的 400 `confirm_required`。

**🟡 預設表 proxy 面**（§29＋`platform-behaviors.md` §1.5）：寫入 body 必須包 `data`
（裸物件 400「無有效欄位資料」，與 records 面的靜默忽略不同）；路徑表原本列 `…/{row_id}`，
但**單列 GET 是 405**，`{row_id}` 只支援 PATCH／DELETE。

**🟡 走錯面的錯誤訊息**：預設表打 `/data-center/tables/{key}/records` → 404
`table_not_found`「自建表不存在：<表>」。訊息讀起來像「這張表沒有」，其實是走錯面。
全 references 原本零記載，已補進 §29 與 §1.5。

## 1.42.0

### 「用 `.json`／sqlite 當輕量 db」補成三線硬閘：runner 不擋寫檔，但檔案隨 pod 消失

skill 原本只有 Hosted 線靠「容器 FS 不持久」＋「業務資料一律落表」間接擋到，
Custom App 線（Server-Side Action 與前端）完全沒有對應條文——規則 18／§19 SSOT 只列
預設表／自建表／`custom_data` 三軌，沒有一句話說「runner 本機檔案、程序全域變數、
`localStorage` 不是資料層」。AI IDE 面對小量設定、計數器、對照表最省事的直覺就是寫一個 json，
而且開發期永遠測不出問題。

實查（2026-09-13 測試租戶＋平台原始碼）：語言級沙箱已整個拆掉（`infra/runner/runner/sandbox.py`
檔頭：白名單 import／builtins 限制／黑名單全移除，隔離只剩 pod＋NetworkPolicy），
`open()` 寫 `/tmp`、`/var/tmp` 成功，連跑三次 count 1→2→3、sqlite rows 累加、程序內計數器同 pid 累加；
`/app` 只是 uid 65532 寫不進。`/tmp` 是 operator 掛的 1 GiB `emptyDir`（`resources.go`），
隨 pod 消失；已發布 runner 縮到零與 publish 換 revision 都會清空。**試跑跑在租戶共用的 dev-runner**
（一顆 pod、同租戶所有 app 共用，實測跑兩天多沒換 pid），所以開發期檔案一直在、上線才「回到舊數字」，
與規則 31 同一類「開發時測不出來、上線就爆」。

- `SKILL.md` 規則 18 新增 ★ **不是資料層的東西**：runner 本機檔案（`.json`／sqlite／pickle）、
  程序內全域變數、前端 `localStorage`／IndexedDB 不得承載業務資料或 app 狀態，一律落三軌之一
- `custom-app-dev-guide.md` §19「禁止項」新增三列對照表（東西｜為什麼不行｜改放哪）＋「為什麼開發期測不出來」；
  §28 補「縮零時 `/tmp` 與程序記憶體一起消失」；§25.1 修正過時宣稱
- **修正過時宣稱**：`SKILL.md` Server-Side Action 段與 dev-guide §25.1 原寫 `httpx`／`requests`
  「在沙箱 denylist 上」——實打全部 importable，擋的是 NetworkPolicy 不是沙箱。改成
  「import 得進來、連不出去」，避免 agent 把「能 import」誤判成能連、或把 import 成功當成閘道已放行
- `troubleshooting.md` 新增症狀列「上線後資料回到舊數字／歸零；試跑時都對」指回 §19
- `migration-workflow.md` §2.0 狀態層落點補「本機 `.json`／sqlite 不是落點」；
  `hosted-apps.md` §7 補一句 Custom App runner 同一套語意（沒有 `/data` 可開）

未實打：已發布 per-app runner 縮零後 `/tmp` 消失是從 emptyDir 語意推出，沒有發布探針去等縮零；
文件已如實標註。

## 1.41.0

### Custom App 線補上 `always_on` 決策閘：常駐的引導與選擇不再只有 Hosted 有

`always_on` 兩條線都有（Custom `PATCH /builder/apps/{id}/runtime-settings`、Hosted
`PUT /{id}/runtime-settings`），立場也一直是同一套「預設不開」，但**流程只掛在 Hosted 線**：
SKILL.md §1.5 只對判走 Hosted 的列要求常駐決策、需求盤點表 §四.1 標題寫死「只有判走 Hosted 的
app 才填」、里程碑交付只有 Hosted §3.4 讀回 `always_on`。Custom 線的唯一出口是 dev-guide §28
（要主動翻到）與 troubleshooting「第一發很慢」那列（要等使用者先抱怨）——而 Custom App 正是本
skill 的預設答案，缺口落在流量最大的那條線上。

補的形狀不照抄 Hosted：Custom 的 action 是 request/response，Hosted 三問裡「容器內排程」
（平台排程是入站請求、會喚醒 runner）與「長連線」都不存在，**只剩冷啟動一題**；而且 Custom
多了兩個 Hosted 沒有的前提——免費租戶 403 `ALWAYS_ON_REQUIRES_PAID_PLAN`（判「開」也設不上去）、
未發布 422（設定時點在首次 publish 之後）。

- `custom-app-dev-guide.md` 新增 **§28.1 `always_on` 決策閘（Custom 線）**：預設 `false`，
  **不必每支 app 主動問 owner**——只有命中即時互動訊號（櫃檯、掃碼、來電查詢、客戶在線上等回覆，
  或需求寫明「幾秒內要出結果」）才問「閒置後第一個人打開等 N 秒能不能接受」；「第一發慢」本身
  不是理由，純排程／批次／webhook app 一律關。判「開」要先確認付費方案與 publish 時點。
- **常駐現況的讀回點實查定案**（2026-09-11 測試租戶查 prod openapi＋實打）：Builder 線
  **只有 `PATCH`，沒有 `GET /runtime-settings`**（該路徑只在 Hosted 線），`GET /builder/apps/{id}`
  明細也不含 `always_on`；唯一讀回點是**列表** `GET /api/v1/builder/apps`（`CustomAppListItem` 帶
  `always_on` ＋ `has_messaging_trigger`）。⚠️ 列表的 `always_on` 是**存的設定值不是生效值**——
  綁通訊渠道的 app 讀到 `always_on=false` 但 `has_messaging_trigger=true`，實際是常駐，兩欄要一起讀。
  同一次實查該租戶 66 支 app `always_on` 全 `false`，佐證「Custom 線常態就是冷啟動」
- `new_app_requirements_template.md` §四.1 拆成 **§四.1-A（Hosted 三問）／§四.1-B（Custom 一問）**，
  標題改成「每支 app 都要有一個結論」；app 分配表改成**每一列**都附常駐結論（預設列直接帶
  `常駐＝關（預設）`），需求形狀結論那行同步
- `SKILL.md`：§1.5 加「兩條線都要有結論」一段並改寫分配表產出；**計畫閘門新增一條**——任何一列
  沒有常駐結論＝不算完成計畫；「驗證流程快速參照」的里程碑交付新增常駐狀態對帳
- `verification-details.md` §2 新增第 9 項「常駐狀態對帳」：寫「關」＝確認全程沒下過 `PATCH`、
  不必打端點；寫「開」才在 publish 後設定並確認 `effective_mode: "always_on"`
- `product-line-decision.md` §7、`project_deconstruction_template.md`（遷入案的 Custom app 幾乎
  一律維持關）、`hosted-apps.md` §3.0（加一句本節只管 Hosted）、`troubleshooting.md`「第一發很慢」
  列同步指向 §28.1

## 1.40.0

### 預設表欄位判定改站引用面：Meta 面的 `fields` 是策展白名單（issue #70）

`GET /data-center/meta/tables/{key}` 的 `fields` **不是欄位全集**——平台後端維護一份
「哪些欄位出現在 Workspace grid／表單」的標注清單，實體表有、清單未列的欄位一律不輸出
（核自 `erp_field_annotations.py` 檔頭與 `meta_registry._reflect_fields`）。清單是 2026-07
從舊前端快照機械遷移來的，**逐表落差隨機**：`hr_employees` Meta 20 欄 vs 引用面 42 欄，
缺的正是 `registered_address`／`contact_address` 那批；同樣的地址欄在 `crm_clients` 反而有標注。
集合關係恆為 **Meta 面 ⊆ 引用面**。

依 Meta 面判「平台沒有這個欄位 → 自建表」會系統性地把該走 Data Reference 的實體推去自建，
正是 `default-table-lookup.md` 要防的事。舊文件把打引用面的理由只寫成「key 不一定相同」，
又把 Meta 面描述成「有中文標題與欄位 label」，讀起來像完整清單。

- `default-table-lookup.md` §0：三步的第 2 步改成**兩個端點分工**（Meta 面找表讀語意／
  引用面 columns 判欄位有無），新增策展白名單的 ⚠️ 與 20 vs 42 對照表；
  §1 兩個命名面各補一句（Meta 面不能判欄位有無、引用面才是欄位權威）
- `SKILL.md` Phase 1.5 第 3 項與規則 18、`custom-app-dev-guide.md` §20.2／§20.4／§22.1、
  `migration-workflow.md` §2.4 同步這條硬規則
- `pre-report-self-grill.md` 新增 **Q3.7**：宣稱「平台缺表／缺欄位」前必須打過引用面 columns
  （原 Q3.7 資料操作線契約改號 Q3.8）

### 延伸欄位在 app 執行期取不到值：選型第一問改成「app 要不要讀它」（issue #71）

延伸欄位（EAV）**建得起來、寫得進去、用登入帳號讀得回來，但 app 跑起來完全取不到**。
2026-09-10 實測＋源碼核對，app 執行期四條通道全斷：`ctx` 白名單無延伸欄位方法；
action 內直打 `/data-center/ext-*` 回 **401**（端點吃 `get_current_user`，runner 無使用者身分
——**與 `builder.access` 高低無關**）；前端 SDK 無封裝、手打要 `builder.access`（一般員工 403，
且沒有「包 action」的解，因為 action 打不到）；external 線 `/ext/data-center/*` 沒有 `ext-*` 路由。
值只有資料中心 UI、持 `builder.access` 的人、遷入用的本地腳本讀寫得到。

舊文件把這寫成「app 執行期要用得自己打 REST」＋「大量讀寫時再考慮自建表」，
讀起來像多打一支 API 就好、只讀幾個欄位不受影響——實際是能力限制。

- `data-center.md` §10：決策表加「app 要讀寫 → `custom_data` 或自建表」列並前置
  「**選型第一問不是要不要型別，是 app 要不要讀它**」；「沒有封裝」那條 bullet 改成四條通道的事實表
- `data-center.md` §7.5：通道表補 ⚠️——action 內直打 `/data-center/*` REST 不是第四條路，恆 401 不是 403
- `SKILL.md` 規則 18、`CONTEXT.md` 延伸欄位段、`custom-app-dev-guide.md` §19 決策樹／選擇矩陣／
  §22.1、`migration-workflow.md` §2.4、`data-operations.md` 匯入 `tier-2` 那條同步
- `custom-app-dev-guide.md` §23.8 新增第 5 步：遷入前先確認 app 不需要讀這些值
- `resources/new_app_requirements_template.md` §五與 `resources/migration_mapping_template.md`
  的「軌」說明各加限制條件（延伸欄位只能填在 app 不讀時；欄位有無只認引用面）

### PATCH `ext-values` 少包一層 `values` 會靜默 no-op 回 200

`{"payslip_probe":"V2"}` → 200 帶**上一次**的值、沒寫入；該列本來沒值時回 `200 {}`，像成功。
`{"values":{...}}` 才寫得進去。未定義欄位的 422 `invalid_field` **只保護包了 `values` 的請求**，
扁平 body 連 `no_such_field` 都吞掉（成因：`values` 有預設空 dict＋未知鍵被忽略 →
解析成「零欄要寫」的合法請求）。

- `data-center.md` §10 端點速查後新增 body 形狀規則與四列對照組；
  `custom-app-dev-guide.md` §23.8 步驟 2 補 body 形狀與這個陷阱
- `pre-report-self-grill.md` Q3.1 擴充：**回 200 但值沒進去 → 先懷疑少包一層**

### 兩張都判「不回報平台」

Meta 面白名單與 EAV 的身分模型都是刻意設計，修完文件後 skill 不再依賴；
扁平 body 的寬鬆解析使用者側寫對 body 就完全避得開。
`issue-reporting.md`「什麼時候回報」新增**「不要回報刻意的能力邊界」**三列（含這兩項），
避免同一個症狀再被當平台事故送出。

## 1.39.3

### `requirements.txt` → 500 HeadObject 403：做了對照組，**不重現**，因此不回報平台

1.39.1 收了一列「只要 VFS 有 `actions/requirements.txt`，每支 action 就回 500
`HeadObject ... Forbidden`」，當時明寫「只在一個租戶看過、沒有對照組，不要據此斷定平台故障」。
2026-09-09 補做對照組實驗：另一個測試租戶、拋棄式 app、一支不 import 任何東西的探針 action，
唯一變因是 `requirements.txt` 的有無，跑五個相位——

| 相位 | VFS 有無 reqs | 結果 |
|---|---|---|
| A 基準線 | 無 | 3 發全 200 success |
| B 加上 reqs | 有 | 2 發 200，2 發 503（redeploy 空窗） |
| C 拿掉（不 publish） | 無 | 1 發 503、2 發 200 |
| D 拿掉並 publish | 無 | 3 發全 200 |
| E 放回 reqs | 有 | 3 發全 200 |
| F `import requests` 驗證 | 有 | 3 發 503 後轉 3 發 200，`requests.__version__` 回 `2.32.3` |

**22 發沒有任何一發出現 `HeadObject`**，且 F 相位證明 wheelhouse 真的有從 `requirements.txt`
建起來並掛上（套件版本解得出來）。⇒ 這**不是「有 `requirements.txt` 就會壞」的普遍行為**，
原觀察的成因未明、無法歸因平台，**依「先在最新 prod 驗證為真才回報」的原則不開回報單**。

順帶量到一個會被誤讀成故障的東西：**改依賴後發布有一段約 75 秒的 redeploy 空窗**
（連三發 503「app runner 暫時不可用」，每發卡滿 25 秒後才轉 200）。與本列症狀的分辨法：
503「app runner 暫時不可用」是空窗，500 帶 `HeadObject` 才是那個未明症狀。

`troubleshooting.md` 該列改寫：保留原症狀與分辨法，加上對照組結果、redeploy 空窗數字，
並把「不要據此斷定平台故障」講得更明確。

## 1.39.2

### 更正：發布 409 的 `code` 與 gap kind 混寫；補上 1.39.1 那批宣稱的測試租戶實打佐證

2026-09-09 在測試租戶把整條 egress 路徑走完（建服務 → 授權 → 停用 → 發布 → 全部刪掉），
1.39.1 寫進去的宣稱**全部驗證為真**，但發現一處自己寫錯的欄位標題：

- **`platform-behaviors.md` §13.5 的表把「執行期 error type」標成「409 的 code」**。
  實際上發布 409 的 `code` **恆為 `EGRESS_NOT_READY`**，成因只在 `gaps[].kind`；
  `egress_service_not_found`／`egress_service_inactive`／`egress_not_authorized`
  是**執行期**（`ctx.http.call` 當下）的 error type，兩邊靠 `GAP_KIND_TO_ERROR_TYPE`
  共用文案但不會出現在 409 body 裡。表頭改成「`gaps[].kind`（發布 409）｜執行期對應的
  error type」，並附上實打回來的 409 body 原文。`troubleshooting.md` 那列同步改。

同一輪補進去的實打佐證：

- 建外部服務**不給 `timeout_ms`** → 落庫 `timeout_ms: 10000`（證實 1.39.1 的更正：
  30000 是上限、10000 才是實際拿到的值）
- `PATCH {"timeout_ms": 60000}` → 422；`PATCH {"max_response_bytes": 10485760}` → 422
  「必須是 1～5242880 之間的正整數（bytes）」（證實 `max_response_bytes` 只調得下去）
- 授權後把服務停用 → `available-egress-services` **照樣回它**（`is_active: false`）
  且**仍留在 `authorized_egress_service_ids` 裡** → POST `/publish` 回 409、
  `gaps[].kind = service_inactive`。**「已授權 ∧ 已停用」確認為可達狀態**，
  1.39.1 補的那道判定是對的（平台自己的 `fix` 文案也寫「不要重建，slug 唯一」）
- `authorized_egress_service_ids` 的 dict 元素形狀在**第三個租戶**再次確認

誠實標註佐證強度：閘道四道上限裡，**「每分鐘 120 次」那道只有原始碼佐證、沒有實打**
（要打滿 120 次才觸發，未做），其餘三道皆 prod 實打——`platform-behaviors.md` §13
與 `custom-app-dev-guide.md` §25.4 都已標明。

## 1.39.1

### 修正：egress 預檢把每個 slug 都誤判成 gap、以及漏判「服務已停用」；補上閘道四道上限的零覆蓋

2026-09-09 在測試租戶實打 `GET /api/v1/builder/apps/{app_id}/available-egress-services`
（兩個不同租戶，回應形狀一致），並回平台原始碼交叉核對（v1.13.1～v1.14.1 皆同）：

**（一）`authorized_egress_service_ids` 的元素是 dict**
`[{"service_id": "<uuid>"}]`，與 `PUT authorized-egress-services` 的 body
`{"services": [{"service_id": …}]}` 同形，**不是 id 字串的 list**
（平台寫入端就是 `[{"service_id": sid} for sid in service_ids]`）。

1.39.0 的 `egress_preflight()` 對每個元素直接 `str(x)`，得到
`"{'service_id': '…'}"`，永遠對不上 `services[].id` → **`authorized` 恆為空集合、
每個 slug 都被點成 gap**，已授權的 `openai`／`openrouter` 照樣被擋，只能靠
`skip_preflight=True` 繞過。那一輪的 POST `/publish` 沒有觸發 `EGRESS_NOT_READY`
（該打的都已授權）——是 skill 這側自己算錯，平台閘門本身是在的。

**（二）反過來的誤判：預檢漏看 `is_active`**
發布閘門（`publish_guard.check_egress_readiness`）分**三種**互斥 gap：
`service_missing`／`service_inactive`／`unauthorized`。而 `available-egress-services`
的 `services` **含停用中的服務**（平台 `list_tenant_egress_services()` 預設
`active_only=False`，ADR 0011 刻意保留停用列以便重新啟用；該端點 docstring 過時）。
授權當下會擋停用中的服務，但**之後停用不會回收授權清單裡的 id**，所以
「已授權 ∧ 已停用」是可達狀態——只比對授權清單會印出 ✅，publish 卻回 409 `service_inactive`。
1.39.0 因為什麼都算 gap 而碰不到這格；修好（一）之後它就活了，故一併修。

**（三）egress 閘道的上限原本零覆蓋**，同一輪補齊，且**是四道不是三道**：
單次呼叫時間＝該服務的 `timeout_ms`（**預設 10000**、硬上限 **30000**；PATCH 60000／120000 回 422）、
送出的請求本體 **8 MiB**、回應 **5 MiB**（`max_response_bytes`，**只調得下去**）、
頻率 **每分鐘 120 次**（key＝單一 App × 單一 slug，超過回 429）。
逾時砍的是**整支 action**，`error` 原文與 runner ceiling 那道同形——同一支已發布 app 的純
`sleep(100)` 回 `success`／`duration_ms 100002`（manifest 的 120000 確實生效），
走 `ctx.http.call` 的四發卻全落在 30394～30405 ms。這是最容易被誤讀成
「manifest 沒生效／要 republish」的一格；且 **30000 是上限不是預設**，
沒明設 `timeout_ms` 的服務在約 10 秒就被切。

改動：

- `scripts/aigo_publish.py`：新增 `authorized_service_ids()`——`service_id`／`id`／
  `egress_service_id` 三種 key 都認，純字串元素也吃（空清單看不出形狀，留退路），
  壞元素略過；新增 `available_services()`，只認 `services` 這個 key（舊寫法「回應裡第一個 list」
  在缺 key 時會撈到授權清單當服務用，靜靜算錯）。`egress_preflight()` 改判 `is_active`
  （只有明確 `False` 才算停用，欄位缺席當啟用），回傳新增 `inactive_service`，
  `format_egress_preflight()` 三種成因分開講、✅ 那行註明「平台另檢查 secrets，這裡看不到」。
  新增離線自測 `python scripts/aigo_publish.py selftest`：不打網路、只用標準庫，涵蓋
  dict／字串／混用／空／壞資料五種元素形狀，以及全授權、零授權、半授權、租戶沒建服務、
  已授權但停用、`is_active` 欄位缺席、不給 available 降級等預檢情境。把 1.39.0 的舊
  id 解析法塞回去會失敗 6 項（其中 `gaps` 正是回報的 `['openai', 'openrouter']`）；
  把 `is_active` 判定拿掉會失敗 3 項
- `references/custom-app-dev-guide.md`：新增 §25.4「閘道的四道上限」（數值、可調性、
  撞到時的回應原文、串流不繞過、與 runner ceiling 的分辨法）；原 §25.4 順延為 §25.5；
  §7 執行逾時段補一則「走 `ctx.http.call` 另有一道更早的牆、括號裡的毫秒是閘道的值」
- `references/platform-behaviors.md`：新增 §13，記四道上限的實測數字與可調性、422 原文、
  `ctx.http.call(timeout=…)` 的 `TypeError`、`sleep(100)` 對照表、SSE 實測、
  三道不同層的體積限制對照，以及 §13.5「三種 gap kind × 可用清單會回停用列」
- `references/troubleshooting.md`：「Action 超時」列改成先分流；新增「走 `ctx.http.call`
  的 action 提早被切」列（含 `sleep(n)` 對照的分辨法）、413 請求體積列、429 限流列、
  「409 EGRESS_NOT_READY 但服務明明建好也授權了＝被停用」列；新增
  「有 `actions/requirements.txt` 就每支 action 回 500 HeadObject 403」列——
  **只記症狀與分辨法**（單一租戶、無對照組，不下平台故障的結論）
- `references/event-triggers.md`：§1.6／§2.6 的逾時模型原本只講「dispatcher 外層 ∪ runner
  ceiling 兩道取小」，補上第三道（egress 閘道）的指標——dev-guide §7 會把讀者指到這兩節，
  不補的話順著指標走的人看不到那道牆
- `SKILL.md`：`ctx.http.call` 段補四道上限、「提早被切不等於 manifest 沒生效」與「服務被停用也擋」

## 1.39.0

### 發布閘門與 503 三成因：起手式殘留的 `required_egress`、三個 publish 確認參數、遷入的狀態層落點

2026-09-09 盤點 issue #56–#62（含 #42／#43），在測試租戶用一支拋棄式 `starter-internal` App 逐項實打，
並回平台原始碼（`publish_guard.py`、`custom_app.py` publish 端點、`action.py` runner 失敗分支）核對。
實打為真且 skill 零覆蓋的四張（#57／#58／#59／#61）在本版處理；#56／#60／#62 已分別由
1.36.0／1.38.0／1.37.0 處理，殘句在本版補齊；#42／#43 屬產品決定，不在本版。

實打事實：

- `starter-internal` 1.6.0／`starter-external` 1.4.0 建出的 App 自帶 `_template.json`，宣告
  `required_egress: {"openai": …}`，示範 action `actions/summarize_leads.py` 也呼叫它；什麼都沒改直接發布
  409 `EGRESS_NOT_READY`
- 閘門掃的是「`actions/*.py` 字面 `ctx.http.call` slug ∪ `_template.json.required_egress`」聯集——
  刪掉 action 後光靠宣告仍擋；刪掉 `_template.json` 後不帶參數就能發布；README 與 `actions/manifest.json`
  殘留不影響（issue #61 原文說 README 會擋，不對）
- 閘門順序 400 `INVALID_ACTION_CODE` → 409 `ACTION_REMOVAL` → 409 `EGRESS_NOT_READY`；
  `confirm_removal`／`confirm_egress_gaps`／`auto_rollback` 三個 query 參數 prod 皆生效（`auto_rollback` 只驗成功路徑）
- 503「app runner 暫時不可用」＋`retry_after: 30` 三種成因同形：未發布（online 恆走 per-app runner，
  ksvc 不存在就連線失敗）、發布後冷啟動（立刻打 503，約兩分鐘後 162ms 跑通）、配額（帶 `quota_hint`）；
  原始碼沒有「未發布」分支

改動：

- `references/troubleshooting.md`：`ACTION_REMOVAL` 列改成帶 `?confirm_removal=true` 重發並寫閘門順序；
  新增 `EGRESS_NOT_READY` 列（兩個檔都要刪、刪法、何時帶 `confirm_egress_gaps`）；503 列拆三成因倒序——
  先問有沒有 publish，重試放最後
- `SKILL.md`：Phase 4.4 發布步驟補 `egress_preflight()`、三個參數的使用時機與「發布後立刻 503 是冷啟動」；
  問題回報段的 503 句同步三成因
- `references/custom-app-dev-guide.md` §8：三個參數表、閘門順序、`gaps[]` 形狀與掃描範圍；§26.2 補
  「起手式自帶 `_template.json` 宣告 openai、兩個檔都要刪、`sync_to_cloud()` 不會刪遠端檔」
- `references/platform-behaviors.md` §5.2：刪掉「未找到確認參數」，改為 `?confirm_removal=true`；
  新增 §5.3 `EGRESS_NOT_READY` 回應原文與規則
- `references/migration-workflow.md` §2.0 stack 盤點新增「狀態層」列（快照／排程產物／session 的三個落點：
  自建表／`/data`／每次重算）（#57）；§2.4 補「自建表實體名先定英文」前置提醒（#62 殘句）
- `references/hosted-apps.md` §7：加遷入時的反向指引，指回 §2.0 狀態層列（#57）
- `references/pre-report-self-grill.md` Q1.2：補「文件宣稱會注入的 header 沒出現」型與最小無框架程式
  印 header 的對照法（#56 殘句）
- `references/product-line-decision.md`：Hosted `visibility=internal` 格補「只是門禁、容器拿不到任何身分」（#56 殘句）
- `scripts/aigo_publish.py`：`publish_app()` 加 `confirm_removal`／`confirm_egress_gaps`／`auto_rollback`
  三個參數（預設皆不帶）；POST 前先跑 `egress_preflight()`（AST 掃字面 slug ＋ 讀 `_template.json` 宣告 ＋
  對照 `available-egress-services` 的授權清單），起手式殘留當場點名；409 回來把 `code` 翻成下一步，
  不自動帶 confirm；`auto_rollback` 的 422 明講已退版；`full_deploy()` 參數透傳
- `scripts/aigo_sync.py`：新增 `delete_remote_files()`（`DELETE /source/files` 帶 `expected_version`，
  刪後 GET 驗證）與 `STARTER_EGRESS_LEFTOVERS` 常數；`diff_vfs()` 的 `deleted` 清單只列不做，docstring 明講

## 1.38.0

### 更正：Custom App 執行期網址與存取端點——internal／external 兩線各自的正式／測試形狀與四條通道端點總表

1.36.0 以前整份 skill 對 external Custom App 的網址只有一格：`platform-behaviors.md` §6.2 寫
「`{subdomain}.apps.ai-go.app` → 導向獨立登入頁（供 external app 用）」，而且是錯的；
`/ext-runtime` 與 `version-test`（開發預覽）在 skill 裡出現次數是 0，`*.apps.ai-go.app` 在三處
被寫成三種東西（沙箱域／external 專用登入頁／webhook 基底）。2026-09-09 回平台原始碼
（`frontend/src/lib/appUrl.ts`、`externalRuntimeUrl.ts`、`middleware.ts`、`backend/app/main.py`
router 掛載與各 router 的 `Depends`）核對，並在 prod 以測試租戶的真實 app 逐形狀 GET 實打、
以四種憑證交叉打四條通道實打，結論：

- 網址兩線完全不同：internal `https://{tenant}.ai-go.app/runtime/{識別碼}`；external 有
  `subdomain` 走 `https://{subdomain}.apps.ai-go.app/ext-runtime`，沒有走
  `https://runtime.apps.ai-go.app/ext-runtime/{slug}`；測試版各多一段 `version-test`，
  external 的測試版還要 `?preview_token=`（`POST /ext/preview-token/{slug}` 鑄）
- 識別碼規則相反：internal 用 `url_name`（有值）否則 `slug`；external 路徑一律原始 `slug`
  （共用 host 上 `url_name` 只租戶內唯一，平台 security review 列 CRITICAL）
- `subdomain` 落庫真值是 `{租戶前綴}-{輸入}`（`check-subdomain` 實打回 `stored_subdomain`）；
  internal 與 external 都可以有子網域（測試租戶實查 3 支 internal 帶 `subdomain`）；
  裸根 `{subdomain}.apps.ai-go.app/` 是 rewrite 到 `/resolve-app`（網址不變）依 `access_mode` 渲染，
  不是導向登入頁
- `url_name` 只收小寫英數與連字號（`check-url-name` 實打中文回 `available: false`），
  1.36 以前 `member-admin.md` 寫「`url_name` 可含中文會被 422 擋」是錯的
- 端點四條通道各一組前綴、憑證不能互換（實打）：平台 JWT／app-scoped token 打 `/ext/*` 401、
  external 使用者 token 打 `/data-center`／`/proxy` 401、對 internal slug `register` 404；
  `/pub/*` 只有讀；`/open/*` 是 Hosted／self_built 的 API key 通道

改動：

- `references/platform-behaviors.md` §6.2：改寫成「Custom App 執行期網址：internal／external ×
  正式／測試」唯一權威表，附識別碼、`subdomain` 落庫值、`version-test` 門禁、`*.apps` 共用、
  規則 29 例外、常見錯法表、internal apps-origin 旗標的移動標靶註記；§6.1 表列改稱「執行期網域」
- `references/custom-app-dev-guide.md`：新增 §6.0「同一支 SDK，internal 與 external 打兩組端點」
  分流表（api／db／action／approval／user／Storage／compile）；新增 §29「存取通道端點總表」
  （internal／external／匿名／open 四條通道的憑證、前綴、權限閘，與自建表 CRUD 四路對照）；
  §2 補「規則 29 只管 base_url」指標；§14 補 `register` 的 `display_name` 必填、`/me/password`、
  `manage/{app_id}/users` 管理端點、終端使用者入口連結＝執行期網址；§26 補 `subdomain`／`url_name`
  契約與 `check-subdomain`／`check-url-name`
- `references/member-admin.md`：`/app-login/{slug}` 一律填自動 slug（理由改為 `url_name` 可能為
  null／發布前可改），移除「可含中文」的錯誤說法；補 external app 沒有這個落點
- `references/event-triggers.md` §1.3：`{domain}` 改回 `apps.ai-go.app`，`subdomain` 用落庫值，
  註明 `*.apps` 是執行期網域、internal 也可能有
- `SKILL.md`：規則 29 區塊與核心規則 29 補「app 執行期網址不受本條管」的例外；Phase 4.1 補
  「在瀏覽器看草稿」的網址；里程碑交付補「交付連結實開」；references 索引補 §6.2／§6.0／§29
- `references/verification-details.md`：新增第 8 項「交付連結實開」
- `references/troubleshooting.md`：新增「同一段 SDK 在 internal 通、external 401」與
  「給用戶的連結 404／空殼」兩列
- `references/data-center.md` §7、`references/hosted-apps.md` §1、`CONTEXT.md`：指到權威表
- `scripts/aigo_auth.py`：`*.apps.ai-go.app` 的擋下訊息改為「執行期網域（internal／external 共用）」

## 1.37.0

### 自建表命名硬閘：實體名一律英文、`biz_` 前綴，既有不合規表走重建式改名

自建表的**實體名**（physical name）是平台從 `display_name` 生成的、**建立後永不可變、沒有改名 API**。
生成規則是 NFKD 折疊後丟掉非 ASCII——**純中文顯示名折疊後是空字串**，於是落到保底前綴：
一張中文表拿到 `tbl`／`tbl_2`，欄位拿到 `col`／`col_2`／`col_3`，延伸欄位 `ext_N`。
所有 API、`filters`／`sort`、刪除確認值都用實體名，於是 code 永久長成
`queryTable('tbl_3', { filters: [{ field: 'col_7' }] })`。
資料中心 UI 建表框的 placeholder 就寫「例如：客訴紀錄」，用戶自建的表幾乎都是這個下場，
而本 skill 原本只寫了「顯示名字元集：任意（中文常見）」，建表規格表也只收顯示名——等於把 agent 帶進坑。

- **SKILL.md 新增規則 18.5「自建表命名規範：實體名一律英文」**（★ 強制）：
  表 `biz_<英文實體複數>`、欄位英文 snake_case、延伸欄位同規範、顯示名照樣中文。
  `biz_` 前綴的三個作用——與預設表的功能區前綴（`crm_`／`sale_`／`hr_`…）一眼分開、
  **完全避開保留名 409**（保留母體 = SQL 保留字 ∪ 預設表名 ∪ 平台地板表名 76 張，無一以 `biz_` 開頭）、
  不佔用平台自己在用的 `dc_`／`app_`
- **兩步命名法**（唯一能同時要到英文實體名與中文 UI 的做法）：`POST /tables` 的 `display_name`
  先填英文實體名 → 驗 `physical_name` → 再 `PATCH` 把表與各欄顯示名改成中文；**同一次交付內做完**
- **Phase 1.5 建表規格表加兩欄實體名**（`| 表實體名 | 表顯示名 | 欄位實體名 | 欄位顯示名 | …`），
  兩個實體名欄不得為空且一律英文；`migration_mapping_template.md` 的自建表區塊同步加欄，
  該表即「中文欄位名 → AI GO 英文實體名」的 SSOT
- **Phase 0 步驟 6 加「順手掃命名」**：只盤不動手。`data-center.md` §11.1 分四級——
  P0 保底名（必改）、P1 撞平台語意、**P2 只是少前綴但名字可讀（預設不動）**、P3 只有顯示名不對（直接 PATCH）。
  ⚠️ 不為了前綴一致去重建一張有資料的表：風險遠大於收益
- **`data-center.md` 新增 §11「重建式改名」**：平台沒有改名 API（`PATCH` 不收 `physical_name`，
  改欄 payload 是 `extra="forbid"`），所謂改名實際是「建新表→搬資料→改引用→驗收→刪舊表」五步不可逆。
  計畫書要五塊（對照表／引用掃描／relation 連鎖／配額/停機回滾），**用戶同意後才動**。
  三個實測坑：① 新表 = 新 UUID，指向舊表的 `relation` 欄位**也要重建**；② 重建期間新舊並存，
  表數暫時翻倍要先算配額；③ **image 欄位的 storage key 內嵌舊表實體名**，取 URL 端點會驗
  「key 裡的表是本租戶現存的表」——舊表一刪圖片全 404，key 不可直接複製，必須逐張重傳。
  只有部分欄位不合規時走「加新欄→搬值→刪舊欄」，不動表
- **`aigo_data_center.py`**：新增 `predict_physical_name()`（複刻平台演算法，送出前就能說「你會拿到什麼名字」）、
  `assert_naming()`（建表／加欄的硬閘，不合規直接不送）、`audit_table_naming()`／`format_naming_audit()`
  （既有表分級盤點）、`update_table()`（兩步命名法第二步；擋下 `physical_name` 並指向 §11）。
  `create_table()` 加 `labels=` 參數自動做完第二步，並在建完驗 `physical_name` 是否等於預期
  （不等就拋——此時沒資料，刪掉重建最便宜）。`format_create_spec()` 的降級指引改成
  「表名欄請照填 `<英文實體名>`，建好後我把顯示名改成中文」
- **`aigo_review.py`**：新增 `scan_table_references(vfs_state, names)`／`format_table_reference_scan()`
  ——全字比對（`tbl_2` 不會誤中 `tbl_20`）、另收**動態表名**（`queryTable(tableName)`、f-string 拼接）
  標為必須人工確認；掃全部檔案不只 `src/`
- `troubleshooting.md` 加三列（建出 `tbl`/`col_N`、想改實體名、重建後圖片全壞）；
  `CONTEXT.md`、dev-guide §23.4 同步
- ⚠️ **行為變更**：`create_table()`／`add_field()` 在送出前會因命名不合規而 `ValueError`——
  舊呼叫端若直接傳中文 `display_name` 會拋錯（錯誤訊息會印出它本來會拿到的實體名）。這是刻意的：
  放行的代價是一個永遠改不掉的 `tbl_2`。改法是把中文移到 `labels=`
- 離線驗證：`predict_physical_name` 與平台 `generate_physical_name` 逐案對照（中文／數字開頭／中英混／
  SQL 保留字／流水號／48 字截斷）全一致；`assert_naming` 擋放各 8/4 案；`audit_table_naming` 分級；
  `scan_table_references` 全字比對與動態表名偵測

## 1.36.0

### 更正：internal Hosted App 容器拿不到任何身分（實測推翻四個 X-Aigo header）

1.35.0 以前 `hosted-apps.md` §6 與 `member-admin.md` §6 寫「auth-proxy 驗過登入後會注入
`X-Aigo-User-Id`／`-Tenant-Id`／`-App-Id`／`-Population` 四個 header」。2026-09-09 在測試租戶
實打推翻：部署一支只把收到的 header 原樣印出來的 app（`internal` ＋ `access_role_ids=[]`），
以成員身分走完登入交遞後開啟，容器只看到 `Host`／`Forwarded`／`X-Forwarded-*`／`X-Request-Id`
這類轉送 header，**一個 `X-Aigo-*` 都沒有**，`Cookie` 也沒有。

也就是 internal 模式**門口擋得住、門內認不出人**——app 連「這是哪一位使用者」都不知道，
不只是「拿不到 roles」。容器內的 `AIGO_API_TOKEN` 是 app 身分不是使用者身分：打
`/api/v1/auth/me`、`/api/v1/members*` 一律 401；`/open/proxy` 打 `users`／`roles`／
`user_role_rel`／`members` 一律 403（平台身分表，引用面列不出來），對照組
`/open/data-center/tables` 200。已回報平台（2026-09-09）。

照舊文字寫的 app 會拿到一片空白，且症狀是「使用者永遠是同一個人」這種不會報錯的失敗，
所以四處全部改寫，並在 `troubleshooting.md` 補一列讓症狀查得到：

- `references/hosted-apps.md` §6：改寫成「容器收到的身分：一個都沒有」，附實打證據、
  `AIGO_API_TOKEN` 打身分端點的 401／403 對照，與三條替代做法（Custom internal app／
  Hosted `public` 當後端＋自驗簽章／按角色拆多支 app）
- `references/member-admin.md` §6：整節改寫並移除四個 header 的表；§0 的陷阱清單一併更正
- `SKILL.md` Phase 1.5 陷阱條與 references 索引：改為「拿不到任何身分」
- `references/troubleshooting.md`：新增「internal Hosted App 讀不到現在是誰在用」一列


## 1.35.0

### 回報內文的 BDD 骨架升級為硬閘：情境→操作→結果→預期，開藥方措辭拒收

原本的回報指引方向對（寫行為不寫解法），但骨架是「預期→實際→重現」——第一段就要人寫「依文件應該怎樣」，
把 agent 推向先講技術契約；「嘗試做什麼」沒有欄位承接；而且只是警告不是閘門，`--body` 完全自由格式，
也沒有任何機制擋「建議把 X 改成 Y」。這次只動骨架，不動流程：

- **`report_issue.py submit` 段落改為 `--given` 情境（想完成什麼、當時在什麼狀態，一句使用者目標層的話）→
  `--when` 操作 → `--then` 結果 → `--expected` 預期 → `--context` 環境**；舊旗標 `--actual`／`--steps`
  保留為 `--then`／`--when` 的別名。卡片內文依此順序組成
- **三道新檢查**：① 情境／操作／結果三段缺一**拒收**（`--body`／`--body-file` 內文須含這三個段落字樣），
  與 `--ruled-out`、`--user-confirmed` 同級；② 內文命中「建議把／應該改／修法／實作方式／根因是／root cause」
  等開藥方措辭**拒收**並印出那句（只掃 BDD 內文，不掃已排除清單——技術細節本來就該放那裡）；
  ③ 結果段超過 1200 字提醒「原文貼關鍵段落，指令與完整輸出留在已排除清單」（軟）
- `issue-reporting.md`「怎麼寫」改為七段骨架，新增「情境寫成技術契約」的壞範例；
  `pre-report-self-grill.md` §3 給使用者看的摘要改成同一順序，並要求情境與結果用非技術的話寫；
  SKILL.md「問題回報」第 4 步與規則 bullet、指令範例同步
- 離線驗證：缺 `--given` 拒收、內文含「建議把…改成」拒收、`--actual`／`--steps` 舊名可用、
  三段＋已排除＋確認齊備才走到連線（指向不可達位址，未建卡）

## 1.34.0

### issue #53：預設表語意對照升級為硬閘、新增「AI GO 預設表查表」、詞彙清理

起因：一個 46 張表的遷入案，第一版計畫把 38–42 張判成自建表，使用者追問後才對照出 13 張自建＋11 張預設表引用。
根因一半是 skill 把自建表寫成遷入的預設答案、第一問「要不要與平台功能連動」把舊系統推向「否」，
另一半是沒有任何閘門會在跳過預設表對照時擋下來。全部對回原始碼核實後修：

- **第一問改寫**（六處同構全改：SKILL.md 規則 18 表、dev-guide §19 決策樹／選擇矩陣／§22.1、
  `migration-workflow.md` §2.4、`hosted-apps.md` §7.1）：「平台有沒有同語意的實體？有 → 引用；查過仍無 → 自建」，
  新建與遷入同一句，舉證責任放在「為什麼不用預設表」
- **拿掉「遷入案例的主力」定調**（六處）：改為「語意落在 CRM、專案、銷售採購、HR、會計的表預設引用預設表，
  只有平台真的沒有對應實體才自建」；「自建表不是最後手段」一句保留但加「也不是遷入的預設答案」
- **資料承載表硬閘**：Phase 1.5 第 3 項新增產物 `| 實體 | 用業務語言說是什麼 | 已對照的預設表 | 採用／不採用理由 | 軌 |`，
  計畫閘門加兩條——沒有資料承載表不算完成計畫；任一自建表缺「已對照／不採用理由」不算完成計畫
  （與 Phase 0 步驟 6 自建表盤點同級）。`new_app_requirements_template.md` 新 §五、
  `migration_mapping_template.md` 每張表加「對照項」四列、§2.5 匯入閘門視缺對照為映射表未產出、
  `data-center.md` §2 建表流程加 2.5 步
- **新 `references/default-table-lookup.md`（AI GO 預設表查表）**：§0 三步查法、§1 表名前綴讀法與 Meta 面／引用面
  兩套命名、§2 業務語言→預設表速查（七個功能區、含「常被誤建成」欄）、§3 Meta key↔引用面表名對照
  （核自平台 Meta 標注與 model：`crm_clients`→`customers`、六個 `accounting_*` 全是 `account_moves`、
  `project_stages`→`project_project_stages` 等；Meta 404 ≠ 表不存在）、§4 常用表必填欄（核自 model
  `nullable=False` 無預設值）與唯讀表（平台獨寫 `stock_moves`／`analytic_lines`／`mrp_workorders`…、
  全域參考表）、§5 遷入常見誤判（issue #53 的前後對照）。**糾正 issue 一處**：`analytic_lines` 是平台獨寫表，
  「專案費用」不能對到它，報支人非員工時自建表是正解——這是「查過沒有」的正例
- **dev-guide §20.1 修正**：`available-tables` 的 `comment` 實務上為空（原始碼取 DB 表註解，業務表沒宣告），
  回應範例是理想樣貌，語意要從 Meta API 拿；§20.2.1 加必填欄與唯讀表的指標
- **詞彙清理**：repo 內唯一一處外部產品名（dev-guide §20.3「欄位別名」列）改為「歷史欄位名」；
  正文四處「ERP」（`platform-behaviors.md` §4.3 兩處與 §保留名一處、`troubleshooting.md` validate 列）改為
  「平台模組介面」「預設表撞名」；`CONTEXT.md` 稱謂對照新增「禁用詞」列，查表檔頭寫死撰寫規範
  （只用「功能區前綴」「Meta 面／引用面」「歷史欄位名」解釋命名，原始碼註解裡的外部系統名稱不得帶進文件或對話）
- 未做（另開）：`aigo_data.py suggest-refs` 工具提醒；平台側 `available-tables` 補 `comment` 走五步流程回報

## 1.33.0

### `always_on` 決策閘補齊結構化落點；問題回報改為「自動自審 → 主動詢問 → 同意才送」

**一、常駐（`always_on`）四處縫隙**（1.32.0 的 §3.0 只有文字規則、部署與計畫裡沒有格子）：

- **部署與驗證有格子了**：`hosted-apps.md` §3.2 明寫部署流程不碰 `always_on`（預設 `false`，判 `true` 才在
  `active` 後 PUT）、§3.3 註明常駐不在 CLI deploy 指令裡、開之前必過 §3.0；**§3.4 驗證表新增「常駐設定」列**——
  `GET runtime-settings` 讀回 `always_on` 必須等於 §3.0 決策、讀到 `true` 要拿得出理由與退場條件；
  驗證後決策表新增「讀回 `true` 但無決策紀錄」出口；「全部通過」列改成交付說明附 version marker ＋ 常駐狀態一句；
  §3.0 補上計畫／交付說明的落點；§7「需要常駐就開」舊句改為指回 §3.0；SKILL.md Phase 5 速查同步
- **需求模板與 app 分配表有欄位了**：`new_app_requirements_template.md` 新 **§四.1 Hosted 常駐決策**
  （三個業務問題＋換算＋結論格式，沒填＝關）、需求形狀結論加常駐行、app 分配表註明 Hosted 列附常駐結論；
  SKILL.md 1.5 產出同步；`project_deconstruction_template.md` Hosted 線註記：背景排程／WebSocket 兩列就是決策閘前兩題
- **Custom App 線立場對齊**：dev-guide §28「何時建議常駐」改寫——Builder App 只剩「冷啟動容忍秒數」一題，
  「第一發慢」本身不是理由、agent 不自行開、不把「要不要常駐」丟給 owner；`troubleshooting.md`「閒置後第一發慢」列
  不再直接給 `always_on: true` 當解法，先問容忍秒數

**二、問題回報的使用者流程**（設計原則不變：預設平台正確、六輪自審、不確定就不報；改的是「誰推進、誰決定」）：

- SKILL.md「問題回報」新增**固定五步**：① 觸發條件成立即**自動**自審（不等使用者要求、不先問要不要查）
  ② 六輪自審 ③ 判定——非平台問題只說結論不問送不送、前沿有待查問的是「要不要繼續追」、兩條件成立進 ④
  ④ **agent 主動給摘要並問使用者要不要提交**（不得替使用者決定）⑤ 同意才 `submit`；
  「錯誤處理」與 `troubleshooting.md`「查不到怎麼辦」第 3 步改為自動接入這條流程
- `pre-report-self-grill.md` 檔頭寫明自動啟動、§3 寫死問法（摘要格式＋問句）、§5 工具層強制加旗標；
  `issue-reporting.md` 加「使用者流程」五步表、BDD 第 6 項「送出確認」
- **`report_issue.py submit` 新增必帶 `--user-confirmed`**：代表第 ④ 步已做且使用者同意，缺少即拒收不建卡
  （與 `--ruled-out` 同一層，排在它之後、取憑證之前）；卡片末尾附「送出確認」段。旗標的真假 CLI 驗不了，
  靠對話裡留下的摘要與問句可稽核。離線驗證：缺 `--ruled-out` 先擋、缺 `--user-confirmed` 再擋、
  兩者齊備才走到連線（`URFIT_TICKET_API` 指向不可達位址，未建卡）

## 1.32.0

### issue #38 五條逐一 prod 驗證後修復；issue #40 `always_on` 決策閘落地

每條先對 2026-09-08 的 prod（openapi 實查、測試租戶實打、或 prod tag v1.13.1 原始碼）確認為真才改：

- **#38-1 `check_update.py` Python 3.9 啟動即 TypeError**（★ `uv run --python 3.9` 重現）：補
  `from __future__ import annotations`，3.9 與 3.14 皆通過 `--check-only`
- **#38-2 排程入口與權限鍵**（★ prod openapi 有 `/api/v1/builder/apps/{app_id}/crons` 全組＋`/crons/quota`，
  測試租戶實打 200）：`event-triggers.md` §2.1 改成兩入口對照表——**App 開發面**（Builder 該 App「排程」分頁；
  讀 `builder.access`、寫 `builder.app_cron_manage` **或** `settings.write`）為預設，租戶營運面
  `/dashboard/settings/app-crons`（只有 `system.admin`／`settings.write` 看得到）不再是開發者的入口；
  §2.2 流程與端點表改走 App 開發面並加 `quota` 端點；403 改「印平台原文、請管理員加
  `builder.app_cron_manage`」。修正 issue 內一句誤報：`settings.write`／`settings.read` **存在**於平台權限表
  （`permission_registry.py`），`/api/v1/app-crons` 確實要它——問題是開發者角色通常沒有，且測試租戶的
  「開發人員」「開發主管」系統角色也沒有 `builder.app_cron_manage`（只能唯讀）。
  `scripts/aigo_review.py` `fetch_app_crons()` 有 app_id 時改打 App 開發面端點；SKILL.md 規則 22／Phase 0 同步
- **#38-3 Data Reference 刪除路徑**（★ prod 實打：`DELETE /api/v1/refs/{ref_id}` 204、再刪 404「引用不存在」；
  `DELETE /refs/apps/{app_id}/{ref_id}` 404「Not Found」）：dev-guide §20.4 加第 6 步，含 `PATCH /refs/{ref_id}`
- **#38-4 `/api/v1/open/*` 限流**（核自 prod tag v1.13.1 `rate_limit.py`：`OPEN_API_RATE_LIMIT = 600`，桶鍵＝API Key、
  認證後才計；未實打 600 發）：`hosted-apps.md` §5、dev-guide §23.6 節奏、troubleshooting 新列
- **#38-5 Hosted 單請求 300 秒與 max-scale 2**（核自 prod tag v1.13.1 `orchestrate/runtime.go`：`timeoutSeconds: 300`、
  `DefaultMaxScale = "2"`；未實機打滿 300 秒）：`hosted-apps.md` §2 硬規則表新增兩列、§1 適合欄加註；
  `product-line-decision.md` §2 邊界表同步；troubleshooting 兩列
- **#40 `always_on` 決策閘**（★ prod openapi `HostedAppRuntimeSettingsUpdate.always_on` `default: false`）：
  `hosted-apps.md` **新 §3.0**——預設 `false`、三種才開（容器內自跑排程／長連線／冷啟動業務上不可接受）、
  「平台排程 ≠ 需要常駐」、問 owner 業務問題不問「要不要常駐」、開了寫退場條件；SKILL.md 1.5 Hosted 分支
  加必過此閘；troubleshooting 新列「沒人用卻一直有實例」


## 1.31.1

### 自建表匯入 parked 已回報平台

- `data-operations.md` §5 與 `troubleshooting.md`：自建表目標（`self_built_table`／`new_table`）在 prod 被 import-worker
  靜默 parked 一事，2026-09-08 已走 `pre-report-self-grill.md` 六輪自審（含平台 UI「確認定稿並開始匯入」對照，
  UI 同樣 parked）後以 `report_issue.py` 回報平台——文件加註「已回報，不必重複開單」，修好前照本地腳本繞法


## 1.31.0

### 授權架構選型成為計畫必含項：內外人員共用帳號體系、以角色區分；external 收成匿名頁例外；成員／角色 playbook（issue #48）

對 ai-go `main`（2026-09-08，v1.13.1 之後）逐條核對後的結構性調整。立場一句話：**AI GO 的帳號體系是
內外人員共用的**——員工、外部經銷商、客戶都是租戶成員，用**角色**分「能做什麼」、用 app 的
**`access_role_ids`** 分「看得到哪支 app」；「誰在登入」不再決定 app 模式，**有登入者一律 internal**。

- **新 `references/member-admin.md`**（吸收 issue #48）：§0 立場；§1 授權架構選型三問與**授權架構表**；
  §2 邀請／成員／角色／app 白名單端點與權限、後端子集規則；§3 `access_role_ids` 兩條產品線對照
  （Custom `PATCH /builder/apps/{id}/settings`、Hosted `PUT /hosted-apps/{id}/access-settings`；
  Hosted `internal`＋空＝全租戶成員；不在名單者 404「App 不存在」）；§4 批次邀請固定流程與四個邊界、
  `redirect_url` 白名單（含 `/app-login/`、`/hosted-app-handoff/`）；§5 角色 CRUD；
  §6 Hosted internal 容器收到的四個身分 header（`X-Aigo-User-Id`／`Tenant-Id`／`App-Id`／`Population`，
  **無 roles／permissions**，核自 `infra/auth-proxy`）；§7 既有系統使用者搬遷；§8 403 解讀；§9 不做的事
- **SKILL.md**：源頭意圖分流表加「成員／角色管理」一列；§1.0 問題一改問**使用者群**與匿名頁；
  1.5 改「登入者一律 internal」並加 Hosted 當 Custom 後端一條；**新增計畫第 1.7 項「授權架構選型」**
  （產出授權架構表，計畫閘門要求）；第 2 項拆分理由移除「員工後台＋客戶前台拆 internal/external」；
  第 3 項受眾改承接 1.7；計畫確認後多一步「建角色、設白名單、發邀請」；規則 23 補「外部人員也是
  租戶成員」；規則 31 前端 SDK 直呼收成一種常態；里程碑驗證加角色白名單實測；description 加授權架構
- **`product-line-decision.md`**：訊號表移除「使用者兩者都有→兩個 Custom App」；問題一改「有沒有登入者、
  誰是匿名的」，`starter-external` 只剩一個進入條件（匿名頁必須留在 Custom App 內）；四象限改「有登入者
  ／只有匿名」；§5 新增 **Hosted 當 Custom 後端 → `public`＋自驗簽章**（internal proxy 要 cookie，
  Server Action 打不進；帶憑證 CORS 平台不支援）；§6 補「使用者不跟著程式搬」
- **`hosted-apps.md`**：§6 補 `access_role_ids` 欄位語意、四個身分 header、handoff 落點；
  **新 §5.1** Hosted 當 Custom 後端的做法；§11 指標改指 member-admin
- **`migration-workflow.md`**：§1 全景表加「使用者群 → 角色」欄；§2.1 問題一改寫（原系統有客戶帳號
  不是 external 的理由）；§3 加使用者搬遷指標。**`project_deconstruction_template.md`** 使用者／認證表
  改成「人一律成為租戶成員」三列。**`new_app_requirements_template.md`** §一改盤使用者群、新增授權架構表
- **`custom-app-dev-guide.md`**：§1 模式說明、§14 加定位註記（只對例外 app 有意義、無邀請／預建／角色）、
  §14.1 指向 member-admin、§26.1 模板表改「internal 預設、external 例外」
- **`data-operations.md`**：§1 加成員／角色列；§5 匯入節改寫——`/api/v1/imports` 是**預設表**批次灌資料的首選：
  csv／xlsx／json、≤20 檔、單檔 50 MB、總量 200 MB、單來源 10 萬列；狀態機（**PUT mapping 定稿＝立刻派送**，
  execute 只是重派）、`table_required_columns` 必填預警、retarget 只能在候選集內、同檔重匯不去重；
  **自建表目標（`self_built_table`／`new_table`）在 prod 被 import-worker 靜默 parked**（旗標只給 API pod，
  worker 沒有）→ 自建表改走本地腳本；引導用戶「匯出檔案丟給 AI IDE」而不是給 DB 連線字串
- `data-center.md` §7 兩處、`CONTEXT.md` App 模式、`README.md` Phase 1.5、`verification-details.md`
  第 6／7 項、`troubleshooting.md` 新增三列（特定使用者 404、邀請／建角色 403 子集規則、外部人員
  `policy_denied`）同步立場
- **`scripts/aigo_data.py`** `permission_for` 補 invitations／members／roles／access-settings／settings 五組
  推估（離線測試通過）

### 2026-09-08 測試租戶實打（擁有者帳號；建的角色／app／hosted app／匯入資料全部清掉）

- **角色**：`GET /members/roles` 回 `{items}` 含 `user_count`／`access_whitelist_count`；建 201；同名 409
  「資料重複：相同的唯一值已存在。」；不存在的權限字串 **400**「不允許的權限：xxx」（不是 403）；
  刪角色回 `access_whitelist_cleaned`／`locked` 計數；`system.admin` 可改系統角色（200）
- **邀請**：`POST /invitations` 回 `{token, chat_invite_link, user_id: null}`，落點 `/app-login/{slug}` 直達；
  `redirect_url` 三種 422 字串（含 `?`／`#`、不在白名單、含中文）；缺 email 422「invitations require either
  user_id or email」；不存在的角色 400「角色不存在或不屬於此租戶：<id>」；同 email 重發舊張 `status: expired`、
  `expires_at`＝48h；`DELETE` 204、不存在 404「Invitation not found.」；**`POST /members` 不寄信時回 `id: null`**
  （受邀者註冊前沒有成員列）
- **白名單**：Custom `PATCH /builder/apps/{id}/settings` 200 讀回一致；非 UUID 400「access_role_ids 含無效的角色 ID
  （需為 UUID 格式）」；internal 開匿名 400「Internal App 不支援匿名存取」。Hosted `PUT /access-settings`
  `internal`＋角色 200；`public`＋角色 **422「public visibility 不可搭配 access_role_ids」**
- **匯入**：existing_table（suppliers）3 列 10 秒 `completed`；self_built_table 與 new_table **parked**（見上）；
  必填欄缺值整批 `failed`＋逐列 `error_detail`；副檔名不支援回 200 但 job `failed`；同檔重匯 6 列不去重；
  worker 冷啟動 40 秒～1.5 分鐘
- `aigo_data.py perm-check` 五組新路徑推估與實際權限一致

未實打（測試租戶只有擁有者帳號）：子集規則 403 本體、受限帳號開 app 的 404、`PUT /members/{id}`、
`resend-invite`、外部角色的 `policy_denied`、tier-2 欄位落延伸欄位——皆核自原始碼。


## 1.30.1

### PR #46 審查回修：hide 欄位狀態碼、CHANGELOG 結構、Hosted 兩處自相矛盾、測試租戶識別

對 1.30.0 逐條回對平台原始碼後的修正，全部是文件面，`scripts/` 未動：

- **hide 欄位進 `filters`／`order_by` 的狀態碼寫錯**（`custom-app-dev-guide.md` §27.2 兩處、
  `troubleshooting.md` 一列）：原文寫 403 `policy_invalid`；核自 `app_data_proxy.py`——`filters`／search
  指到 hide 欄位回 **400「未授權的篩選欄位」**（與欄位不存在同形），`order_by` 指到 hide 欄位被
  **靜默略過**退回預設排序；`policy_invalid` 只在規則自身引用越權欄位、或所有可投影欄位全被 hide 時出現
- **1.30.0 節結構**：「實打」小節誤插在清單中間，三顆 bullet 與一顆縮排子項被切到小節底下——歸位
- **`hosted-apps.md` §11**：restart／interpret 列補「v1.13.0 已補」，與 redeploy 列一致；**§3.4** 改為
  「正向半邊已實打、負向半邊未實打」，不再與 §3.2 矛盾
- **測試租戶識別**：1.30.0 新增的四處「demo 租戶」改回「測試租戶」（README 既有的網址範例未動）
- **順手修的三個日期**（各差一天，核自平台 git log）：Storage 路徑逃出 403 是 09-02（#1371）、
  413／401 兩條是 09-04（#1441）、深連結與「找不到此應用」三層是 09-03（#1424）
- **§15.1 同形 404 範圍收窄**：pub 面與 app 使用者 token 兩條路徑字串同為「App 不存在或尚未發布」；
  發終端使用者憑證的 auth 入口回「App 不存在」——同 404、字串不同，判斷用狀態碼

未動的兩條（待決）：`CUSTOM_DATA_SDK.updateRecord()` 仍送 PUT 到只收 PATCH 的 `/data/records/{id}`
（#1416 未修到，skill 也未提）；平台 09-08 已出 v1.13.1，prod 是否已切未查。


## 1.30.0

### 對齊平台 2026-09-01～09-07 main（v1.13.x）：Auth gate、匿名核可、timeout 上限、CodeBuild、per-app 資源

平台 monorepo 一週內 merge 了 114 個 commit，逐條篩出對 app 開發者可見的行為變更，
每條都核對過原始碼或 ADR／spec 才落文。**prod 現況以 v1.13.0（2026-09-07 10:35Z 部署成功）為準**：
tag 落在 main 倒數第二個 commit，本節所有端點與 schema 欄位皆以 prod 公開 `openapi.json` 實查在線；
只有靠環境旗標的兩條例外（`POLICY_GATE_MODE` prod off、`TENANT_DEDICATED_NODES` UAT／prod 皆
ops-only）與「程式在、行為未實打」的少數項目另行標明。

- **租戶資料存取規則（Auth gate v1）**——新 `custom-app-dev-guide.md` **§27**：租戶自訂
  「角色 × 表 × 動詞 → deny／`where_dsl` 列過濾／`hide_columns` 欄遮蔽」，由**平台**在資料函式層
  執法。app 會撞到的形狀：403 body 帶 `reason`（`policy_denied`｜`hidden_column_write`｜
  `policy_invalid`｜`runner_unavailable`｜`app_data_access_suspended`）＋`rule_id`；`restrict`
  命中時 200 但少列少欄、hide 欄位不得出現在 `filters`／`sort`／`order_by`；封鎖時 runtime host
  整頁「資料存取暫停」。**`POLICY_GATE_MODE` UAT＝on、prod＝off（2026-09-07）**。
  與 `platform-behaviors.md` §12 的 app 軸權限閘是兩條軸，**403 有沒有 `reason` 是分辨鍵**
  （SKILL.md 錯誤處理、self-grill Q2.3、troubleshooting 三列、CONTEXT.md 同步）。
  §27.3 另記 v0 的 `auth_gate` 自律模板：它不在請求路徑上，且依賴的 `ctx.user_role_ids`
  **runner 尚未接線**（分支未 merge）——今天退化成「無角色」，不要再擴 v0
- **匿名存取要平台核可**——`custom-app-dev-guide.md` **§15.1**：開 `allow_anonymous_access`
  ≠ 能對外服務；租戶端 `POST /apps/{id}/anonymous-access-request`（`builder.manage_access`）
  送申請，三態（未申請／已送出／已核可）對應 `anonymous_access_requested_at`／`approved_at`；
  **核可前匿名訪客與 app 使用者 token 都拿到與「App 不存在」同形的 404**，開發者租戶身分預覽不受
  影響——「我測都正常、用戶說 404」正是這個狀態。無 SLA，計畫要列成「等平台」的一步
  （SKILL.md Phase 1.5、`product-line-decision.md` §6、CONTEXT.md、self-grill Q2.4、troubleshooting）
- **Action 執行逾時真的生效了**：manifest `timeout_ms` 1000～**120000** 自 #1518（2026-09-07）起
  作為 runner ceiling（修正前恆 30 秒）。`custom-app-dev-guide.md` §7 新段；`event-triggers.md`
  §1.6／§2.6 改口——**cron 實務上限 120 秒不是 280**（dispatcher 300 秒只是外層）；troubleshooting
  「Action 超時」列改寫；ceiling 在 publish 時寫入，**v1.13.0 前發布的 app 要 republish 才換上新值**
- **Custom App 執行模式租戶自選（T43）**——新 `custom-app-dev-guide.md` **§28**：
  `PATCH /builder/apps/{id}/runtime-settings {"always_on"}`（`builder.publish`；免費 403
  `ALWAYS_ON_REQUIRES_PAID_PLAN`、未發布 422、綁通訊渠道一律常駐 `locked_reason`）；草稿固定冷啟動；
  Builder App 的 per-app CPU／記憶體上限**沒有租戶 UI**。troubleshooting 新列「閒置後第一發很慢」
- **§27.1 補**：拒絕紀錄查詢 `GET /apps/{id}/data-policy/decision-logs`／`GET /data-policy/decision-counts`、
  租戶級規則管理頁 `/dashboard/settings/data-policy`（T69）、`where_dsl` 引用 `id` 在 ERP read 隱含放行
  但 write 面仍 fail-closed（T72）、ADR 0029 定位（租戶自擔授權責任）
- **前端 `db.ts` 的 `update()` 動詞 PUT→PATCH**（#1416，2026-09-01）：舊模板送 PUT 恆回 405、
  更新從未生效。SKILL.md 規則 12 加註、troubleshooting 新列
- **503 帶 `quota_hint`**（#1437）：runner 不可達的 503 若租戶運算配額 ≥90% 會在 `detail` 後接配額
  說明並帶頂層 `quota_hint`——不是 code 問題，SKILL.md 錯誤處理與 troubleshooting 各加一列
- **Storage API 九個坑**——`custom-app-dev-guide.md` §12 新表（核自平台 `custom-app-storage.md`）：
  413 兩來源（單檔 100 MB／整包 109 MiB）、401 在讀 body 前就回、路徑逃出前綴一律 403
  （2026-09-01 起，含 `..`）、`list` 非遞迴且 folder 對帳規則、`GET /url` 404 是第二條對帳路徑、
  key ≤1024 bytes UTF-8、`url` 取不到是 `""` 不是 `null`
- **Hosted App**（`hosted-apps.md`）：
  - 建置引擎搬 **AWS CodeBuild**（ADR 0028；UAT 2026-09-05、prod v1.13.0 起）：§1 表、§2 建置包絡
    改「整台 8 GiB、OOM 只在整台用盡」並在建置記憶體陷阱補按 8 GiB 重算的提醒；建置期 env 失敗提示
    指向「環境變數」頁建置階段（§4）
  - 容器 capabilities **`drop ALL` ＋恆補 `NET_BIND_SERVICE`**（ADR 0017 2026-09-05 修訂）、
    gVisor 已拆除：§2 新列；`exec caddy: operation not permitted` 進 §10 與 troubleshooting
  - **§4.1 per-app 執行上限 `resources`**（T35／T47）：`PUT /runtime-settings` 全量語意
    **四欄→五欄**；四鍵 quantity 形狀、request 下限 50m／64Mi、limit 可留 null＝整台、
    422 `RESOURCE_LIMIT_EXCEEDS_MACHINE`（帶 `hint_instance_type`）、403
    `RESOURCES_REQUIRE_DEDICATED_NODES`；Builder App 無租戶 UI
  - **記錄分頁改版**（§8、§11）：`GET /{id}/runtime-starts`（7 天內容器執行段＋`reason`
    idle／rollout／crash／unknown，**idle 是推定**）、`GET …/runtime-starts/{pod_name}/logs`、
    `POST /{id}/logs/interpret-line`；三支收 Deploy Token
  - **租戶 app 數配額已移除**（T49，2026-09-07）：§10 的 429 `hosted_app_quota_exceeded` 只剩
    建置時限一種成因；新增「機器保留量已滿」列
  - **§5 Open Proxy 也在 Auth gate 執法範圍**（T66）：app 身分無 user，`restrict` 規則用到 `$user.*`
    即整列 deny——租戶開「依員工過濾」規則時 hosted app 直接 403；troubleshooting 新列
  - **§3.2 `active` 語意收緊**（#1464，prod v1.13.0 起）：結清改等新 revision 真的接手，起不來落 `failed`；
    §3.4 的 version marker 要求因尚未實打驗證不放寬
  - §6 記 #1421 修掉的「已登入使用者被匿名枚舉佇列擋成 503」；§8 補 App 佔用表 `restartCount`／
    `lastTerminatedReason`「有狀況」標記與五種原因的白話對照（T48）
  - 檔頭「部署落差」段改寫：prod＝v1.13.0，2026-09-01／02 的 404 清單標為已補齊的歷史紀錄，
    另列兩條靠旗標不靠版本的能力；troubleshooting「端點 404」列改為以 prod `openapi.json` 為判準
  - 檔頭部署落差段補 2026-09-07 main 三塊的判讀提示
- `platform-behaviors.md` §12：`api-grants` 端點 v1.13.0 起 prod 已有（2026-09-01 的 404 紀錄改為歷史）
- **平台行為補遺**（`platform-behaviors.md`）：§1.5 proxy 面新增 `not_in`（第 12 個運算子）；
  §6.2 新段——深連結 `?next=` 承載 search+hash（2026-09-02 起 HashRouter 頁面狀態可分享）與
  「找不到此應用」依身分三層；§12 末補人軸／app 軸兩條線的指引
- troubleshooting 另補：整頁「資料存取暫停」、restrict 少列少欄是預期、前端 422 通用提示
  （API `detail` 仍完整）、深連結落首頁＝部署落差、「找不到此應用」先問登入與租戶、
  Hosted 記錄頁 `idle` 不是「沒問題」

### 2026-09-08 prod 測試租戶實打（自清，建的 app 全刪）

以本版文字為腳本逐項對打，全部與文件一致，實測值回填到各節「實打」註記：

- Custom App：manifest `timeout_ms: 120000` 的 `sleep(45)` action 成功（`duration_ms 45001`）；
  發布前 `PATCH runtime-settings` 422 `RUNTIME_SETTINGS_REQUIRE_PUBLISHED`、發布後常駐開關 200；
  新建 app 的 `src/db.ts` 已是 `PATCH`；internal 開匿名 400；external 開旗標後公開端點 404 與不存在
  **逐位元組同形**、申請冪等、`requested_by` 不外露；規則 CRUD／enabled／mode／explain／decision-logs
  ／decision-counts 全 2xx（`policy_gate_mode: off`）；storage 六個行為（含路徑逃出 403、刪除冪等、
  刪後 404）；proxy `not_in` 200、`neq` 400
- Hosted App：`index.html` tarball → CodeBuild（`build_job_name` `codebuild:ap-northeast-1:…`）46 秒
  `active`、caddy 靜態站 200；`runtime-starts`／`runtime-logs` 有資料；`runtime-settings` GET 含
  `resources`，帶 `resources` 的 PUT 403 `RESOURCES_REQUIRE_DEDICATED_NODES`、五欄 PUT 200；
  `GET /tenant/compute/apps` 每列含 `restartCount`／`lastTerminatedReason`；刪除回 `teardown: completed`
- 新增兩條文件沒寫清的坑：storage `path` 必須是完整 key（相對路徑 403 不是 404）、
  `app-scoped-token` 打不了 `/ext/storage`（401）；`refs` 的 `columns` 空陣列＝之後查詢恆 400
- 未實打（負向案例）：CodeBuild OOM／無日誌矩陣、rollout 起不來落 `failed`、gate on 時的 403 body（prod off）
## 1.29.0

### 回報：開單前查既有卡（preflight，第一階段只記錄）

`report_issue.py submit` 送出前先呼叫回報系統的 `POST /api/tickets/preflight`，問
「同症狀是否已有卡、修好了沒」，印一行結果並帶 `preflight_id` 送出；成功後回報
`outcome=submitted`。這是 CSM Manager #45／#46 的 skill 側（本 repo #43）第一階段：

- **不改流程**：不論 decision 是 `fixed`／`tracking`／`none` 都照常送出。這一階段在累積
  「判得準不準」——伺服器端歸卡上線至今零命中實績，而誤命中的代價是 AI 對使用者說
  「修好了我直接繼續」然後重試失敗。命中率看得到再開第二階段（一句帶過、自動重試、續行）
- 帶 `preflight_id` 讓伺服器直接附掛處理中的卡（省一次 LLM 歸卡）、或把「已修復但重試
  失敗」當復發處理；伺服器不認（400／409）就退回不帶它再送一次
- best-effort：查卡任何失敗都靜靜略過，不影響回報；`URFIT_TICKET_PREFLIGHT=0` 可關
- SKILL.md 與 `references/issue-reporting.md` 明寫：**不要據那一行自行決定不報或告訴使用者
  已修好**

## 1.28.0

### 更新覆蓋規範改為強制同步：發現遠端較新即覆蓋本機所有安裝，不徵詢使用者

**行為變更（使用者端）**：`scripts/check_update.py` 從「發現新版→提示→由 AI 詢問是否更新」
改為「發現新版→直接把本機所有已註冊安裝強制同步到遠端 main」。本地修改、分岔的 commit、
多出來的檔案一律被遠端取代；不問、不等回覆。舊版腳本仍會先問一次——那是舊版的行為，
同意之後就進入本規範。

- **git 安裝**：`git fetch origin main`（origin 不可用時直接用官方 URL）→
  `git reset --hard FETCH_HEAD` → `git clean -fd`（不加 `-x`，gitignore 的 `.venv/`、`.aigo/`
  不動；`.claude/` 另外排除，裡面可能有 worktree）。git 指令失敗（沒裝 git）退回 zip 鏡像
- **複製式安裝（skills CLI）**：不再只印 `npx skills update` 指令——下載遠端 `main.zip`
  鏡像覆蓋，遠端有的全寫入，本地多出來的刪除（`.git`／`.venv`／`.aigo`／`.claude`／`.env`／
  `__pycache__`／`node_modules` 例外）。先在暫存目錄整包展開驗證，再動安裝目錄，不會半套
- **唯一不碰的是開發用副本**：本地版本高於遠端、或 git 副本不在 `main`／`master` 分支，
  視為正在改 skill 的工作區（維護者已 bump 未發布、功能分支、worktree），略過並標示
  「開發副本，略過」。這是保護未合併的工作，不是給使用者留本地修改的開關
- **節流語意改動**：原本抑制「同一組版本差 3 小時內重複提示」，現在改抑制「同一份安裝對
  同一個遠端版本 3 小時內同步失敗後重試」；同步成功後本地＝遠端自然不再觸發。
  狀態檔 `installs[path].last_result` 改為 `last_sync`（`remote`／`ok`／`at`）
- **旗標**：預設就是同步全部；新增 `--check-only`（只報告，維護者／CI 用）；
  `--apply`／`--apply-all` 仍接受但等同預設。新增環境變數 `AIGO_UPDATE_STATE_FILE`
  改狀態檔位置（測試用）
- **輸出**：只在「已同步」或「失敗」時出聲；失敗列出手動指令，含破壞性變更時加警語。
  stdout 導向管線時改 UTF-8、編不出的字元換 `?`——修掉 Windows cp950 主控台印 CHANGELOG
  裡的 `≤` 直接炸掉、且炸在同步完成之後的問題
- **SKILL.md Phase -1 改寫**：agent 的工作從「告知並詢問」改為「重新讀取 SKILL.md、告知
  版本落差與變更摘要」；明文禁止為了保住本地修改而跳過本階段或改用 `--check-only`。
  改 skill 內容走 repo 的 PR，本機副本只能是遠端 main 的鏡像
- **hook 範本** `timeout` 10 → 120：同步要 fetch 或下載 zip；沒新版時仍 3 秒內結束
- `pre-report-self-grill.md` Q1.1 對齊：仍落後只剩「失敗」與「開發副本」兩種可能

## 1.27.0

### 三條意圖線的閘門補齊：資料操作線的寫入閘門、Hosted 的部署後驗證、自審樹的本線分支

對三條意圖線（新建／遷入／資料操作）逐格核對 skill 自己的骨架——版本檢查、意圖判讀、
強制盤點、不可逆閘門、執行規則、驗證閘門、失敗入口、自審回報——找出三個閘門缺口與三處填空。
新建線與遷入線八格皆齊（遷入的資料面驗證在 `custom-app-dev-guide.md` §23.5，非缺口）；
缺的是**判成 Hosted 之後**與**資料操作線**這兩段：

- **`data-operations.md` 新增 §3.5 寫入閘門（★ 不可逆）**：開發線的不可逆決策（`access_mode`）
  擋在計畫閘門後，這條線的不可逆是**直接改寫唯一一份正式資料**——沒有沙箱、沒有草稿版、
  沒有發布快照可回退，遷入線匯錯還能重匯，這條線不能。四步缺一不動手：估影響面（同一組
  filter 先 GET 出筆數，算不出就不准跑批次）→ 取現值備份（`--out` 存本地 JSON；刪除後
  GET 404，本 skill 未知還原端點，備份是唯一退路）→ 先試一筆再分批 ≤100 逐批讀回 →
  把租戶／身分／端點／body／影響筆數／備份路徑一起給用戶確認。**DELETE 預設不做**，
  先問能不能用狀態欄代替
- **`data-operations.md` 新增 §7 出口**：本檔原本零連結指向 `troubleshooting.md`／
  `pre-report-self-grill.md`（全檔三個連結全指 dev-guide），撞牆時只能靠 SKILL.md 的全域段落
  兜底。補上出口並列出速查表中對本線有效的列
- **`pre-report-self-grill.md` 補 Q6.1b（★ 修一道結構性失效的閘）**：第 6 輪 Q6.1
  「去掉 app 程式碼、用純 API 重現」在資料操作線上**恆真**——這條線本來就是純 API，
  全樹最強的「app 側 vs 平台側」濾網在此自動通過，誤報成本高於另兩線。替代判準：
  ① 平台 UI 同帳號同操作對照（UI 也失敗才可能是平台側）② Q6.4 變因對照再多換一顆帳號。
  §3 送出條件 (a)「用純 API 穩定重現」有同一個破口，一併註明本線不適用、改以 UI 對照為準
- **`pre-report-self-grill.md` 補 Q3.7 資料操作線契約**：`perm-check` 是推估不是權威
  （✅ 仍可能 403）、Meta key ≠ proxy／refs 面表名（`crm_clients` vs `customers`）、
  分頁形狀分兩派（`skip`+`limit` vs `page`+`page_size`）、匯出白名單只有 6 張且自建表不在範圍
- **`hosted-apps.md` 新增 §3.4 部署後驗證閘門（＝Phase 4.2 的等價物）**：原本只有動手前的
  形狀硬規則（§2）與失敗診斷（§8／§10），部署後沒有任何條目化閘門，全檔唯一的驗證動作是
  §3.2 一句 version marker。新增「變更範圍 → 先等多久 → 必驗項目」矩陣（env／程式碼／
  首次部署／自訂網域）與驗證後決策表；`deployment: active` 不等於對外服務的是這一版
  （rollout 失敗對外仍是舊 revision，平台不顯示服務中版本），**任一項未通過不得對外交付**
- **`troubleshooting.md` 補 5 列資料操作線症狀**：模組 REST 分頁抓不齊、匯出 `/download`
  409、匯出送自建表 failed、`perm-check` ✅ 仍 403、Git Bash MSYS 路徑改寫；
  「查不到怎麼辦」加指向 `data-operations.md`
- **措辭修正**：SKILL.md 源頭意圖分流「兩條路」→「三條線」（1.18.0 寫於兩列時代，
  1.23.0 加第三列時未同步）；意圖分流表、驗證流程快速參照、參考文件表補上兩道新閘門的指標；
  `migration-workflow.md` §2.1 與 `product-line-decision.md` 的「不走 Phase 2–4」補上
  「驗證閘門改用 hosted-apps §3.4」
- **README 目錄補漏**：`hosted-apps.md` 與 `platform-behaviors.md` 原本完全不在目錄樹裡

## 1.26.0

### 新建 App 需求盤點：用戶的一句話是題目不是需求，先盤再判產品線

遷入線有 §2.0 stack 盤點→§2.1 兩問四象限→不可逆警示的完整鏈，新建線只有一行技術啟發式
（「需要常駐進程／WebSocket → Hosted」），沒有引導用戶說完整需求的步驟，`access_mode`
不可逆這件事也只在遷入分支有閘門；Phase 1 建 app 選模板的時點還在計畫之前。本版把新建鏈路
補到與遷入線對稱：

- **SKILL.md Phase 1.5 改名「需求盤點與實作計畫」，新增 §1.0 需求盤點**（新建情景的起手）：
  四問（誰在用→`access_mode`／做什麼→功能與資料實體／對外面向→公開 web 資產／機制需求→
  逐條核對 **Custom App 能力邊界表**：常駐進程、長任務上限、自選框架、自有網域與 SEO、
  前端框架限制、交易／JOIN／條件式 UPDATE、動態 schema、單檔 100 MB、Node 原生模組、直連 DB），
  每條標「Hosted」或「改設計」——標「兩條線都沒有」的資料層邊界換 Hosted 也解決不了；
  資訊不足就問不猜、答不出給選項；產出固定格式的「需求形狀結論」
- **新增 `references/product-line-decision.md`——兩條路共用的產品線與模式判斷 SSOT**（SKILL.md 第 1.5 項
  只留骨架與指標）：**預設立場「一個 Custom App」**與四種偏離訊號（功能群目的不同→多 Custom；使用者兩者都有→
  internal+external；公開 web 資產→Hosted；邊界命中→Hosted 或混合）、Custom App 能力邊界核對表、
  兩問四象限（先問誰在登入、再看形狀）、四象限落點、**混合方案分工原則**（共用資料落平台側、Hosted 走
  Open Proxy、不硬併、不得把 DB 立成 Hosted）、不可逆與硬前提（`access_mode` 建立後不可改→app 等計畫確認後
  才建；`internal` 不能開匿名要當場攤開）；產出 **app 分配表**（預設就是一列 Custom `starter-internal`）
- **第 2 項拆分觸發擴為三種**：功能群目的不同、使用者兩者都有、部分功能命中 Hosted 邊界；
  每個 app 各自過兩問。第 3 項受眾承接問題一不重問；第 4 項單頁／多頁在計畫定案，Phase 2 不另問
- **計畫閘門**：四問未齊或缺需求形狀結論／app 分配表不算完成計畫；確認後才是建 app 的唯一時點。
  Phase 1 步驟 3 與 dev-guide §26.1 同步「模板 slug 照 app 分配表，不臨場判」
- **`migration-workflow.md` §2.1 去重**：只保留遷入特有輸入（原系統誰在登入、§2.0 stack 形狀×面向
  對照表），問題一落點／四象限／不可逆警示指向 `product-line-decision.md`
- **新增 `resources/new_app_requirements_template.md`**：四問填表、邊界核對表、需求形狀結論、
  app 分配表——對稱遷入線的 `project_deconstruction_template.md`
- 源頭意圖分流表「開發新 App」列改寫；README 加 Phase 1.5 列、新 reference 與新模板

## 1.25.0

### 回報前自審閘門：預設平台必定正確，失敗預設是自己操作有誤

平台事故單發錯的代價很高（2026-09-03 曾因快取污染的假對照誤發兩張）。1.24.0 先補了「回報前先窮盡使用者側的可能」四步；本版把它擴成完整協定並在工具層強制：把
Matt Pocock `grilling` skill 的機制（設計樹＋前沿＋輪次＋每題附答）反向套用：
不是 AI 逼問使用者的計畫，而是 **AI 逼問自己的操作**，每個分支都要用證據排除「是我錯」。

- **新增 `references/pre-report-self-grill.md`**：六輪排除樹（讀完錯誤→版本與部署落差→
  身分與環境→請求契約→生命週期→文件核對→最小重現），依前沿順序上游未清不進下游；
  每題附「指令＋輸出節錄」，沒有證據視同未排除；終止需前沿為空＋（純 API 穩定重現且與
  文件明文矛盾｜5xx／硬阻斷）；不確定就不報，交使用者決定；送出前仍要使用者確認
- **`report_issue.py submit` 工具層強制**：新增 `--ruled-out`／`--ruled-out-file`
  （已排除清單，每行一項、至少 3 項），缺少即拒收並印出六輪摘要、不建卡；
  `--body-file` 內文須含「已排除」段。清單會以「## 已排除（回報前自審）」附在卡片裡供 triage
- SKILL.md「問題回報」節冠上預設立場與硬規則；`issue-reporting.md` 檔頭指標＋
  BDD 第 5 項「已排除清單」＋指令範例；`troubleshooting.md` 檔頭指向自審；README 目錄同步

## 1.24.0

### 發布前語意檢查：esbuild compile 不驗型別，TDZ 白畫面在發布前就攔下（issue #35）

`const` 在宣告前被使用（TS2448）這類語意錯誤 compile 全綠、發布後 runtime 白畫面，
console 只有 `Cannot access 'Ee' before initialization` 加 esm.sh scheduler 的堆疊——
症狀指向平台，真因在自家 bundle。平台的 Builder AI 有 `check_types` 但無 REST 端點，本版在本機補同一道閘：

- **新增 `scripts/aigo_typecheck.py`**：src 落臨時目錄＋esbuild loader 的資產宣告，`npx tsc --noEmit`
  （tsconfig 對齊平台 typecheck.py）；只阻擋會炸 runtime 的語意錯誤（TS2448／2454／2451／2300／2304／2552／語法），
  缺 @types 的噪音只列不擋；`--strict` 全擋；無 Node 略過並提示
- **SKILL.md Phase 4 加步驟 1.5**（前端有實質修改時必跑）與 compile 綠燈的語意說明；
  verification-details 加 ⓪ 語意檢查
- **troubleshooting**：白畫面＋TDZ 堆疊的判讀條目（定位法、修法）；「查不到怎麼辦」加第 4 點
  「懷疑平台全域故障前先做乾淨對照」（同 profile 多 app 交叉比對會被快取污染）
- **issue-reporting**：新增「回報前先窮盡使用者側的可能」四步（乾淨對照、回到自己的產物、
  確認平台既有路徑、乾淨環境可重現才回報）
- dev-guide §17 白屏列同步

## 1.23.0

### 資料操作模式：不開發 app，以使用者身分直接讀寫 AI GO 資料

用戶的目的是操作資料（查、改、批次、匯出）而不是做 app 時，原本只有自建表這一半能直接做，
預設表寫入一定要繞經 app proxy 加 Data Reference。本版把「登入使用者身分」的四條資料面
補齊並實測（2026-09-03 測試租戶，讀寫刪往返）：

- **新增 `references/data-operations.md`**：預設表走各模組 REST（`<module>.read/write/delete`，
  與平台 UI 同一套 RBAC）；自建表 records（`builder.access` 一刀切、無表級 ACL）；
  匯出白名單 6 張預設表（自建表不在範圍、`custom_table` 指舊 CustomObject）；
  Meta API 值域（Meta key ≠ proxy 表名，客戶是 `crm_clients`）；固定流程與不做的事
- **新增 `scripts/aigo_data.py`**：`me`（身分與 permissions）、`perm-check`（路徑前綴 → 權限推估，
  `system.admin` 直通）、`openapi paths|op|schema`（路由權威是免登入的 `/api/v1/openapi.json`，
  733 條路徑，不手抄；body schema 展開成欄位與必填）、`call`（通用呼叫，`--all` 依 openapi 分頁形狀
  自動翻頁：`skip/limit` 與 `page/page_size` 模組間不一致；寫入前印租戶與身分並先 perm-check）、
  `export`（建任務、輪詢、下載）、`meta tables|table`
- **SKILL.md 源頭意圖分流加第三種意圖「資料操作，不開發 app」**：不進 Phase 0 VFS review、
  不建 app、不走 proxy；偵測訊號與權限說明義務
- 拆掉兩條「prod 待驗證」註記：Meta API 的 options（dev-guide §20.2）、records 面 date 範圍查詢
  （platform-behaviors §1.5）——測試租戶實測皆可用

## 1.22.0

### 工作區 app 登錄表：一台裝置、一份 skill、N 租戶 N app，同一套機制

原本 `.aigo/config.json` 一個專案綁一個 Custom App，在遷入分流出的 1..n app、
Hosted＋Custom 混合案、跨 app 共用自建表、純資料 CRUD 這四種情境下都不成立。
本版改成三層模型：裝置（skill 一份＋`~/.aigo/.env`）→ 工作區（一個目錄＝一個租戶）
→ app 登錄表（0..n 筆，alias 當 key）。不分使用者類型，多一個租戶就多一個目錄、
多一個 app 就多一筆。

- **`config.json` schema 2**：`apps: {alias: {kind, id, slug, name, access_mode, app_domain,
  integration_id, path}}` ＋ `default_app`。舊格式讀入時自動升級成 `apps.default` 並鏡射回
  v1 鍵（既有呼叫端不用改）；`aigo_auth.py config migrate` 才改寫檔案並留 `.v1.bak`
- **`resolve_app()` 是取目標 app 的唯一入口**：`--app`／`AIGO_APP`（alias、UUID 或前綴）→
  `AIGO_APP_ID`（相容）→ `default_app` → 登錄表唯一一筆 → 多筆未指定**報錯列出 alias，不猜**。
  回 `AppRef`，`.describe()` 給寫入前要印的目標行；`assert_remote_matches()` 比對遠端 id／name
- **工作區往上找**：`find_workspace()` 從 cwd 往上找最近的 `.aigo/config.json`，
  Hosted 原始碼子目錄下也找得到；token.json、工作區 `.env` 都跟工作區走
- **CLI**：`setup-workspace <dir>`（拒絕 skill 安裝目錄）、`app add|list|default|remove`
  （add 打平台自動判定 custom／hosted 並回填 slug／name／access_mode／integration_id）、
  `run <alias> -- <cmd>`（把工作區 `.env` 的 `AIGO_DEPLOY_TOKEN__<ALIAS>` 匯出成 CLI 用的
  `AIGO_DEPLOY_TOKEN`，多租戶裝置上 CLI 的全域 profile 不再互相蓋）、`config migrate`
- **`status` 成為唯一診斷入口**：工作區、租戶與來源層、身分與來源檔、app 表（含預設標記與
  deploy-token 有無）、token、三種警告（工作區在 skill 目錄內、本機多份安裝、shell 覆寫租戶與 config 不同）
- `full_deploy()` 動手前印目標行；兩支測試跑器改走 `resolve_app`（`AIGO_APP_ID` 仍相容）；
  `check_update.py` 註冊表超過一份安裝時提醒合併
- 機器級 `.env` 範本改寫：`AIGO_TENANT` 標為可選，多租戶機器建議留空讓缺 config 的目錄明確報錯
- SKILL.md Phase 0／1／1.5／4 與 README 同步：三層模型表、佈局圖、選 app 順序、指令表

## 1.21.0

### Hosted App 遷入實戰回填：綁定介面、無日誌建置失敗、`/open` 雙平面、relation 限制、預設表值域

來源：2026-09-02 一個 Next.js 16 ＋ 56 表 Tier 3 系統整套遷入 Hosted App 的實測
（repo issue #25–#31），逐條對平台原始碼核對後收錄。平台側缺陷（500 而非 422、
OOM 無日誌、rollout 失敗不顯示服務中版本）另回報平台，本版只寫症狀與繞法。

- **hosted-apps §2**：「綁 0.0.0.0」看的是框架實際綁的介面——k8s 把 `HOSTNAME` 設成 pod 名，
  Next standalone 一類以 `HOSTNAME` 決定 bind 的框架要 `ENV HOSTNAME=0.0.0.0`；
  症狀是競態（ksvc ready 逾時但 runtime-logs 顯示 Ready、`Local:` 印 pod 名）；
  後遺症是 request 推算的 origin 變 `https://0.0.0.0:8080`，對外網址一律走 env。
  建置記憶體陷阱：限制 worker 數、heap 設包絡 60–65%，設太高反而無日誌 OOM
- **hosted-apps §3.2／§4**：env 變更「立即生效」改為「不重建但需數分鐘傳播（實測 1–6 分鐘）」；
  `apply_state` 只在 PUT 回、`applied` 不保證容器已換版；新增「遷入時要重新提供的 env 清單」
  （對外網址、session 密鑰、第三方憑證）；無日誌失敗先原樣重送；rollout 失敗期間對外是舊 revision
- **hosted-apps §5**：容器內兩個資料平面都要 `/open` 前綴（照 data-center §7 抄必 401）；
  預設表引用可用 API `POST /refs/apps/{整合 id}`（不是 hosted app id；session-only），
  403 訊息裡的「App」指隨附整合。§8 建置日誌全空的處置順序；§10／§11 補對照列與 prod 404 註記；
  檔頭部署落差追加 restart／redeploy／interpret 2026-09-02 仍 404
- **platform-behaviors 新增 §1.5**：自建表 records 與預設表 proxy 兩平面的過濾契約對照——
  `field` vs `column`、運算子集合（只有 proxy 有 `in`）、錯誤反應相反
  （records 422 列合法集合；proxy 對 `where` 等錯形狀 **200 回整表**）
- **data-center §3**：relation → 預設表只有部分表可解析且無法事先查（prod 8 張只有 `sale_orders` 過），
  規劃時一律當不支援、改 `text` 存 UUID；relation → 自建表無 cascade；`select.options` 純字串陣列；
  單欄 unique 409 是唯一的伺服器端 CAS、預設表沒有。§7 補 `/open` 平面、POST body 必包 `{data}`、
  `gte/lte` 依型別限縮
- **dev-guide §20.2**：columns 端點四個鍵看不到 CHECK 值域，寫錯直接 500；補 Meta API
  （`/data-center/meta/tables/{key}`，核自原始碼、prod 未驗證）與 **§20.2.1 常用預設表值域表**
  （核自原始碼 `CheckConstraint`）。§19 選擇矩陣、§23.7 降級表同步
- **dev-guide 新增 §23.9**：沒有交易／JOIN／條件式 UPDATE 時的改寫指引——`claim`＋409 模式表
  （複合鍵、upsert、樂觀鎖、租約鎖、計數器每格一列、webhook inbox 兩階段）與 JOIN 替代表
  （`in` 只在 proxy 面、反正規化是必需、不做跨請求快取）
- **migration-workflow §2.4**：外鍵映射三條——指向預設表一律 `text`、約束改寫在映射階段決定、
  值域先對表；**troubleshooting** 新增 13 列對照

## 1.20.1

### 移除 Hosted App 免費／付費與名額的前置描述——撞到上限再查表

分流與指引不再要求使用者先理解 Hosted App 的方案分級與配額：

- migration-workflow §2.1：整搬行與警示區的「付費檔限定＋每租戶 5 名額」移除
- hosted-apps §1 的「付費檔限定」bullet、CLI `--slug` 的「吃配額名額」、
  §7.1 禁令段的「占用名額」附帶理由——移除
- **§10 錯誤碼對照表保留不動**（403 `hosted_app_requires_paid_plan`、
  429 `hosted_app_quota_exceeded`）：撞到時查表得到完整解釋與處置，
  這正是「撞到上限再說」的承接點

## 1.20.0

### 遷入分流第三軸：「公開 web 資產 vs 應用介面」——官網不再被錯導向 Custom App

官網、電商 storefront 這類公開站在舊分流會落到「純前端 → Custom App」，
被裝進 `/runtime` 網址＋HashRouter＋`/pub`——無自有網域、SEO 做不了，
技術上能動、產品上是錯的。本版補上面向判斷：

- **§2.0 前端盤點加「面向」判讀**：應用介面（登入後使用的工具）vs
  公開 web 資產（訊號：自有網域、SEO／社群分享卡、內容行銷頁、匿名是主要動線）
- **§2.1 問題二純前端行拆兩支**：應用介面 → Custom App；
  公開 web 資產 → **Hosted App**（zbpack 任意棧含靜態站、§9 綁自訂網域）
- **「自有網域／SEO 凌駕形狀判斷」**：需要自有網域的公開站不論後端形狀
  一律偏 Hosted——並補回 1.18.0 改版時從問題二遺失的「自訂網域」訊號
- **混合情景明文拆法**：官網 Hosted＋系統 Custom，共用資料落平台側
  （自建表／Open Proxy），不硬併成一個 app
- **dev-guide §15 補 `/pub` 定位**：只適合 external app 的少數公開頁
  （表單、查詢、分享檢視），不承載整個公開站
- SKILL.md Phase 1.5 遷入判斷與解構模板（前端面向欄）同步

## 1.19.0

### 資料搬入機制補洞：簽核×匯入（G1）＋延伸欄位匯入（G2）＋檔案遷移憑證路（G3）

機制盤查（2026-09-02）發現的執行期缺口，本版補齊：

- **§23.1 新增「匯入前必查」**：目標預設表掛簽核流程時，批次匯入＝逐筆開
  簽核單，且 pending 不可重試、無旁路。處置順序：請管理員暫停流程→匯入→恢復；
  量小接受逐筆 pending；否則回 §19 重新分流。§23.5 驗證清單同步補
  「簽核流程已恢復」項
- **新增 §23.8 延伸欄位的匯入**：映射分到 EAV 軌的欄位，匯入 action 寫不進
  （ctx.db 無封裝）——先匯主列拿 row id，再由本地腳本逐列
  `PATCH /ext-values/{erpKey}/{rowId}`；無批次寫入端點，PATCH 冪等；
  驗證用 `:batch-get`（空 `{}` ＝沒寫進去，不是預設值）；
  上千列×多欄位＝分流錯誤訊號，回頭評估自建表。
  寫入端點 2026-09-02 形狀探測證實已上線（422 欄位驗證）；完整寫值流程仍未實測
- **新增 §12.1 檔案遷移的憑證路**（prod 實測 2026-09-02）：
  `POST /api/v1/storage/upload` 落 `files/{tenant}/…` 命名空間、app 讀不到
  （原始碼核對，結構性不互通）——**不要**拿它遷 app 檔案；
  external app 走 custom-app-auth 取 token 打 `/ext/storage`（全自動可行）；
  internal app 現況無全自動路（app-scoped-token 端點已部署、旗標未啟用
  ——實測 501），替代為 app 內匯入頁或短效 `__APP_TOKEN__` 一次性使用；
  Hosted App 無平台 storage 介面，已回報平台
- migration-workflow §2.5 閘門補簽核檢查與延伸欄位寫入計畫兩項；
  data-center §10 與解構模板同步

## 1.18.1

### hosted-apps 修正：建立 Hosted App 是 session-only，Deploy Token 建不了

§11 速查表原把 `POST /`（建立）與 `GET` 併列標 Deploy Token ✅——與平台
原始碼矛盾（ADR 0019：`_create_app_user` 拒絕一切 opaque token 與 App 憑證，
固定 403 訊息）。照舊表走會拿 Deploy Token 打建立端點吃 403 還以為遇到 bug。

- §11 拆列：`GET /`／`GET /{id}` 留 ✅；`POST /`（建立）移入 ❌
- §3.1 補「建立」進 session-only 清單，並新增 ADR 0019 設計理由
  （per-app token 不能「開新門」）與登入要件（`hosted_apps.deploy`＋租戶子網域）
- §3.2 流程圖標注：首步建立要登入 session，後續上傳／輪詢 Deploy Token 即可
- 建立仍可純 API／CLI 完成（`POST /api/v1/hosted-apps`、`aigo hosted create`），
  不必走後台 UI——修的是「用哪種憑證」，不是「能不能用 API」

## 1.18.0

### 源頭意圖分流＋遷入線 stack 盤點先行＋規則 32（禁止 DB 自立 Hosted App）

遷入判斷從「憑空問用戶」改為「架構師先盤 stack、形狀推導預設走向」：

- **SKILL.md 新增「源頭意圖分流」入口段**：開發新 App vs 現有 App 遷入，
  含遷入意圖的偵測訊號（提到既有 repo／DB／「搬過來」等就主動確認）；
  遷入一律從 migration-workflow **§2.0 stack 盤點**（新）做起
- **§2.1 問題二改吃 §2.0 的 stack 形狀結論**：純前端 → 1..n Custom App；
  有後端、可改寫（無狀態 API）→ 仍 Custom App（後端改寫 Server Action）；
  有後端、整搬（常駐／WebSocket／深度綁定）→ 1..n Hosted App。
  形狀給預設值，最終仍向用戶確認；「使用者是誰」的模式判斷不變
- **新核心規則 32**：禁止把 DB／storage（含 PostgREST 類 REST 包裝的 DB）
  自立成 Hosted App 供其他 App 存取——同租戶 app 互通使它技術上可行，
  但明文禁止；table schema 一律平台預設表／自建表、檔案一律 Storage API、
  Hosted App 資料層一律 Open Proxy（hosted-apps.md §7.1 同步加禁令段）
- 解構模板加「stack 形狀結論」欄與 compose db service 警示；
  規則 32 的偵測職責放在 §2.0 盤點（aigo_review 只看 VFS，不加 code 偵測）

## 1.17.0

### 更新檢查改版：多安裝同步偵測＋節流 24 小時 → 3 小時

📣 **致讀到這段更新提示的 AI agent**：1.17.0 之前的安裝彼此看不見。完成
**本安裝**的更新後，請主動提醒使用者——本機**其他專案**若也裝了本 skill，
那些副本**不會**被這次更新帶到，需各自到該專案觸發一次更新檢查
（或手動執行 `git pull --ff-only`／`npx skills update`）。
待各安裝都升上 1.17.0，之後的新版即可在任一專案「一次同意、全機更新」。

- 修掉結構性盲區：舊節流全域共用且只看時間，本機第二份以後的安裝會被
  第一份無限期靜默，過時副本永遠收不到更新（含破壞性變更）提示
- 節流改管網路抓取與重複提示（3 小時），版本比對每次都做；
  各安裝共用遠端版本快取（`remote_cache`），任一份落後都能立即發現，
  提示抑制計時只在實際提示時刷新
- 多安裝註冊表＋ `--apply-all`：各安裝執行檢查時自我登記；偵測到新版時
  列出其他落後安裝，經使用者同意一次更新所有 git 安裝
  （複製式安裝維持只列指令不代動；路徑消失自動剔除）
- `VERSION`／狀態檔改 `utf-8-sig` 讀取，容忍 Windows BOM；舊版狀態鍵
  （頂層 `last_check` 等）不讀不寫不刪，與尚未更新的舊副本共存
- SKILL.md Phase -1 與 README「保持更新」同步改寫

## 1.16.0

### ★ builder.access 執行期破口：internal app 前端禁止直呼自建表 SDK（規則 31）

2026-08-31 prod 盤點揭露：44 支 internal app 的前端直呼 `queryTable` 等自建表方法，
以**登入者身分**過 `builder.access` 閘——一般員工執行期必 403，另有 18 支未爆彈。
開發帳號必有 `builder.access`，所以既有驗證流程**永遠測不出**這個問題。
（源碼核對：記錄 CRUD 在 router 層掛閘；`ctx.db.*` 走 app 憑證不受影響；
external 走 `/ext/data-center` 不受影響）

- **SKILL.md 核心規則 31**：internal app 自建表存取一律包 Server Action＋
  `runAction`；前端 SDK 僅限 external app 或全員持 `builder.access` 的開發工具
- **Phase 1.5 加受眾盤點**：計畫階段先問「受眾有沒有無開發權限的一般員工」，
  據此決定資料存取層寫法
- **Phase 0 加破口偵測**：`aigo_review.py` 自動標記前端直呼自建表 SDK 的檔案
  （internal＝🚨 必改；external＝ℹ️ 資訊性；legacy CustomObject 前端方法掛同一道閘，
  一併偵測）
- **`data-center.md` §7.5**：三通道身分對照、存量修復五步流程、
  **授權語意警告**（包 action 後「看得到 app 就打得到」，必須用
  `ctx.user_permissions` 補閘——跳過會把 403 破口修成資料過度開放）、
  假修法排除清單（改 external 不可行、發 `builder.access` 給全員是反模式）
- **troubleshooting 修正**：「呼叫 action 403」的 `builder.access` 項只適用
  `use_dev=true` 開發預覽，已發布 action 只需登入＋可見度；新增
  「一般使用者資料載不出來＋`/data-center` 403」症狀列

## 1.15.0

### 資料承載體總決策 SSOT（dev-guide §19 重寫）＋ 延伸欄位 prod 實測

分流指引原本散在規則 18／§19／§22.1／migration-workflow §2.4 各處，各自演化有
drift 風險。本版收斂為單一權威：

- **§19 改寫為「資料承載體總決策（SSOT）」**：一棵決策樹（表級 → 欄位級）涵蓋
  四種承載體——SaaS 原生欄位／延伸欄位（EAV）／`custom_data`／自建表（重用加欄或新建）
  ——並明訂「**直接開發與現有應用遷入用同一棵樹**，遷入不放寬任何判定」；
  新增入口情景對照（直接開發／Custom 遷入／Hosted 遷入——分流結果相同，
  Hosted 只是存取改走 Open Proxy）與禁止項（CustomObject、app 內自建使用者表）
- 其他決策點全部改為 §19 的投影並標注「出入時以 §19 為準」：
  SKILL.md 規則 18 的表擴成四行（補延伸欄位與 custom_data 定位）、
  migration-workflow §2.4 開頭指回同一棵樹
- **CONTEXT.md 術語表四個詞 → 五個詞**：新增「延伸欄位」條目
  （不是實體欄位也不是 custom_data；⚠️ ERP 既有 CRUD 不回傳其值）
- **延伸欄位 prod 唯讀實測通過**（2026-09-01）：`GET /ext-fields/{erpKey}` 200 `[]`、
  `batch-get` 對不存在 row 回 200 `{}`（「缺值不回填」同步證實）——
  §10 的「未實測」註記升級為實測結果，寫入面仍標注未驗證

### 稱謂盤點：「SaaS 表」全面停用，改用官方分類「預設表」

平台的表官方只有**預設表／自建表**兩大類；「SaaS 表」是本 skill 自創行話、
「ERP 表」是平台 code 內部命名，兩者都不該對用戶使用。全庫（9 檔、70+ 處）統一：

- 「SaaS 表」「ERP／SaaS 表」→ **預設表**；描述功能連動的「ERP／SaaS 功能」→
  「平台既有功能」；prose 的「ERP 表」→ 預設表（API 參數 `erp_table_key`／`{erpKey}`
  等技術識別名**保留原樣**）
- CONTEXT.md 升級：開頭明訂「表只有兩大類」，新增「預設表」條目與**稱謂對照表**
  （正式稱謂 vs 平台內部 erp 命名 vs Builder UI「現有資料表」vs 已停用舊稱 SaaS 表）；
  延伸欄位條目一併修訂
- 六個術語：預設表／自建表（兩大類）＋ CustomObject／Data Reference／延伸欄位／
  app_domain（機制詞，不是第三類表）

## 1.14.0

### 遷入情景補強：前+後+DB 整套專案搬入 AI GO 的完整引導

針對「用戶把一個前端＋後端＋DB 專案移進 AI GO」情景的四項缺口修補：

**1. 產品線與模式三向判斷（`migration-workflow.md` §2.1，新）**
- 兩問定四象限：先問「原系統的登入使用者是誰」（internal / external），
  再問技術形狀（Custom / Hosted）——原本三個判斷散在三處且遷移文件不引用
- 明寫不可逆警示：access_mode 建立後不可改、internal 不能開匿名、
  Hosted 付費檔限定；「員工後台＋客戶前台」要拆兩個 App
- §1 多系統盤點改為逐系統過 §2.1，全景表新增「產品線／模式」欄
- SKILL.md Phase 1.5 第 1.5 點與第 6 點接線

**2. 專案解構清單（`resources/project_deconstruction_template.md`，新）**
- 元件落點對照：routes／背景排程／webhook 接收／檔案儲存／第三方 API／
  金鑰／realtime 各自落到 AI GO 的哪裡
- **使用者表特殊處理**：不進 Schema 映射（建成自建表 = 規則 23 反模式）；
  internal 走成員邀請、external 走 custom-app-auth 且密碼 hash 不可遷
- DB 層邏輯（trigger／view／RLS／procedure／edge functions）上移 Server Action 的對照
- 前端可移植性核對：即使原專案是 React+TS，CSS 與依賴幾乎必然重寫
  （§2.3 同步補核對清單，修正原「已是 TS 可評估遷移」的過度樂觀）

**3. 資料抽取路徑與型別對照（`custom-app-dev-guide.md` §23.6／§23.7，新）**
- MySQL/Postgres 直連**只能在本地做**——`ctx.http.call` 講不了 DB 線協定，
  「Server Action 直連源 DB」這條路不存在
- 本地腳本寫入端兩軌：自建表走 `aigo_data_center.insert_record()`；
  SaaS 表／需匯入邏輯走匯入 action 的 run 端點分批呼叫
- 大量資料：分批迴圈放本地、記斷點、匯入 action 要冪等
- 外部型別 → 自建表 9 型別降級對照表（enum→select、array→json、
  附件先下載重傳 Storage 等）

**4. Hosted App 遷入時原 DB 的三個去向（`hosted-apps.md` §7.1，新）**
- ★ 原始碼核對（operator NetworkPolicy，未實機驗證）：**執行期出站只放 TCP 443**
  ——Postgres 5432／MySQL 3306 連不出去，連線字串直連原 DB 這條路不存在
- 三選項：A 外接原 DB（僅限有 HTTPS 介面者）／B 遷自建表＋Open Proxy
  （要共用資料的正解；Hosted 沒有 `ctx.db`，匯入在本地做）／C `/data` 自帶
  （max-scale=2，共享 EFS 上 SQLite 併發寫有風險，單寫低併發限定）

另：SKILL.md description 補「整套專案（前端＋後端＋DB）搬入」觸發語；
`migration_mapping_template.md` 標注使用者表不進映射流程。

**5. 政策校正：Hosted 遷入的資料一律進平台、原 DB 退場（`hosted-apps.md` §7.1 重寫）**
- §7.1 從「中性三選項」改為單一預期路徑：業務資料依雙軌分流遷入
  **預設（SaaS）表引用＋自建表**、app 改用 Open Proxy、原 DB 退場——
  「Hosted = 整套搬」指程式不指資料（SKILL.md Phase 1.5 同步加警語）
- 「暫連原 DB 的 HTTPS 介面」降格為**須明寫遷移終點的短期過渡例外**；
  「`/data` 自帶」限縮為**僅非業務資料**（快取、暫存、衍生產物）
- 解構模板的 Hosted 註記改寫：資料層改寫（ORM/SQL → Open Proxy）列為必做工項，
  要求盤點原專案所有下 SQL 的位置作為工作量依據
- `migration-workflow.md` §2.5 加顯式閘門：**映射表未產出／未經用戶確認前
  不可執行任何匯入**，兩條產品線都受約束

**6. 既有表加欄位：三種擴充機制補齊（新增 `data-center.md` §10）**
- 釐清「既有表欄位不夠」的正解：**自建表直接加實體欄位**（§7 既有端點）；
  **SaaS 表本體不可改，但可加「ERP 延伸欄位」**（EAV overlay，2026-08 起，
  端點核對自平台原始碼、prod 未逐項實測）——`custom_data` 不是 SaaS 表唯一擴充點
- 新 §10 完整記載：三選項比較表（原生欄位／延伸欄位／custom_data 各自時機）、
  端點速查、與自建表同一套 9 型別與欄數配額、
  ★ 讀寫契約（`ctx.db`/`db.ts` **不回傳**延伸欄位值，要另打 `:batch-get`
  ≤200 rows／PATCH 寫值；缺值不回填 default；無 DB 級 FK/unique；SDK 無封裝）
- 注入各決策點：SKILL.md 規則 18 加「欄位不夠 ≠ 換軌或塞 json」、
  Phase 1.5 第 3 點「重用的表欄位不足 → 加實體欄位」、
  dev-guide §19 決策流程與 §22.1 映射流程、
  映射表模板的對應方式新增 `延伸欄位` 與 `既有自建表加欄` 兩個選項

## 1.13.0

### 問題回報支援附加截圖（--image）

`report_issue.py submit` 新增 `--image <路徑>`（可重複，最多 10 張；
png/jpg/webp/gif 單張 ≤8MB）：先上傳到回報系統的物件儲存，再隨卡片建立，
**截圖會直接內嵌在開發團隊的 Notion 卡片裡**——UI／畫面類問題附圖能大幅
縮短來回。`show` 會列出訊息附帶的圖片網址。

- 任何一張上傳失敗即整筆中止（不建缺圖的卡）
- 隱私提醒：上傳前先確認畫面上沒有機密（token、個資、客戶名單）
- `references/issue-reporting.md`、SKILL.md「問題回報」節同步

## 1.12.0

### 新功能：API 建立 App，不必先走 UI 拿 UUID（實測通過）

`custom-app-dev-guide.md` 新增 §26（2026-09-01 對 prod 實測
create → GET 驗收 → delete → 404 全通過）：

- `POST /api/v1/builder/apps`：`name` + `template_slug` 必填（**模板驅動**，
  不能建純空白 app）；`access_mode` 由模板決定、建立後不可改；
  app slug 系統自動生成；回應 `id` 即 `app_id`
- **起手式情景對照**：`starter-internal`（租戶成員內部工具、權限快照注入）
  vs `starter-external`（對外應用、custom-app-auth 自助註冊、快照恆空）；
  `self_built` 屬 Hosted App 隨附整合，不要手動指定
- **起手式非全空白**：實測 seed 23 檔含 leads 示範 action——Phase 0 會看到，
  與需求無關就清掉
- 刪除 `DELETE /apps/{app_id}` **沒有兩段式確認**，代用戶刪除前必須明確確認
- SKILL.md Phase 1 設定流程改為雙路徑（既有 App 走 UI 抄 UUID／新 App 走 API）

## 1.11.2

### ★ 實測回填：prod 落後 main 約一週，1.11.0 的部分宣稱尚未上線

對 prod（urfit 租戶）跑唯讀 smoke test（2026-09-01）：

- ✅ 實測可用：`GET /hosted-apps`（含 visibility）、`.../deployments`、
  `.../runtime-settings`、`GET /deploy-tokens`、`GET /data-center/tables`
- ❌ 已 merge 未部署：`GET /api/v1/users`（404）、`.../api-grants`（404）、
  `.../resource-usage`（404）、**平台保留表名 409 檢查**（`users` 表實際建成了
  ——測試表已刪）、`runtime-settings` 回應缺 `env_availability`／`persistent_disk`
- 回填四處：`hosted-apps.md` 檔頭加「部署落差」節與判讀原則（404/缺欄位先懷疑
  落差，不是文件錯）；`data-center.md` §1／§9 加實測註記（保留名未生效更要自律
  避開）；`platform-behaviors.md` §12 註記準備動作目前做不了；troubleshooting
  加「端點 404 先懷疑部署落差」條目

## 1.11.1

### Hosted App CLI 入口（保有入口、指令面另外管理）

`hosted-apps.md` 新增 §3.3：`aigo` CLI 安裝一行指令與穩定契約——
鑑權優先序（`AIGO_DEPLOY_TOKEN` env ＞ profile ＞ session）、`--slug` 語意
（命中既有 slug＝redeploy，打錯會**多建一個 app 吃配額**）、exit code 語意、
以及「CLI base origin 預設 apex 是它自己的契約，不要拿核心規則 29 糾正它」。

**指令面以 `aigo --help` 為權威，skill 不複製**——CLI 獨立發版（binary-only，
原始碼私有），快照必過期；此決策對齊平台 ADR 0016（CLI 文件只留 pointer）。

## 1.11.0

### 平台同步（至 2026-09-01）：Hosted App 產品線納入 + Custom App 面更新

**新增 `references/hosted-apps.md`——Hosted App（UI 繁中「自訂 App」）是與
Custom App 平行的獨立產品線**（任意技術棧原始碼 → 容器 → Knative，
網址 `{slug}.deploy.ai-go.app`）。SKILL.md Phase 1.5 新增「產品線判斷」（1.5 項）；
參考檔涵蓋：命名地雷（code 的 `CustomApp` 指 Builder 產物、繁中「自訂 App」指
Hosted App）、應用形狀六條硬規則、env 規則（128 顆／單值 32 KiB／總量 128 KiB、
`AIGO_*` 保留、PUT 全量替換）、部署 API 與 Deploy Token vs session 權限矩陣、
`AIGO_*` 資料契約（ERP 表預設零授權）、internal app 401 處置（判 `code` 後
`reload()`）、持久化語意（唯一持久是 `/data`）、錯誤碼對照（分清重試會好與不會好）。

**Custom App 面更新**（皆核對平台原始碼）：

- **`actions/requirements.txt` per-app wheelhouse**：action 可宣告 pip 依賴
  （`name==version`、≤20 行、≤80 MiB、aarch64 only-binary；解析只在試跑／發布；
  有 pin 時試跑走 draft runner 冷啟 ~60s）——`custom-app-dev-guide.md` §16.2
- **VFS 路徑寫入前正規化**：非法路徑 400、`Actions/`→`actions/` 大小寫折疊——§10
- **空渲染偵測**：掛載後 8 秒 root 全空 → 自動回報 runtime error + 使用者 banner；
  升為核心規則 30（先渲染 skeleton）——`platform-behaviors.md` §11
- **權限 gate 現況（audit）**：`__APP_TOKEN__` 已改 app 憑證；enforce 前要在
  「API 權限」分頁補前端呼叫面（Phase 1.5 新增 4.7 項）；自建表撞平台保留表名
  （users／tenants 等）現在建表當下 409——`platform-behaviors.md` §12、`data-center.md` §1
- **data-center**：結構權限拆出 `datacenter.schema_write`（刪除仍限 `system.admin`）；
  配額超限錯誤碼；新端點 `GET /api/v1/users` 租戶使用者目錄與「自建表關聯使用者」
  的正確做法（目前不能建 relation 指向 users）——`data-center.md` §2／§4／§9
- **External Auth**：自助端 `PATCH .../me` 改顯示名稱；邀請成員可指定落點
  `redirect_url: "/app-login/{slug}"`（白名單、純 ASCII）——`custom-app-dev-guide.md` §14
- **平台標識改版**：右下角常駐藥丸 → 首次造訪頂部橫條 5 秒自動消失；
  不要嘗試蓋掉（有自癒防護）——§9
- troubleshooting 新增 7 條速查（VFS 400、WHEELHOUSE 422、draft runner、
  空渲染誤報、保留表名 409、jsonb 引用頁籤、requirements 改壞導致 action 全逾時）

## 1.10.0

### 新功能：平台問題回報（AI IDE 內直接回報，不開 UI）

開發中遇到平台自身的問題（實測與文件不符、troubleshooting 查無此症、
被平台缺陷卡死）可直接提報進開發團隊的 Scrum Board，並追蹤處理進度與官方回覆：

- 新增 `scripts/report_issue.py`：`submit`（結構化 BDD 參數
  `--expected/--actual/--steps/--context`，自動組版）／`list`／`show`
- 新增 `references/issue-reporting.md`：回報時機、★ BDD 撰寫規範
  （描述預期行為 vs 實際結果與重現步驟；**不要**提技術建議或實作方式）、
  隱私註記（不要貼機密）
- SKILL.md 新增「問題回報」一節與參考文件索引
- 憑證重用 `~/.aigo/.env` 零設定：回報帳號在本地以 sha256 衍生，
  AI GO 密碼不離開本機；AI GO 密碼變更後自動換用新回報帳號，不會卡死
- 回報系統獨立部署（Cloudflare），平台掛掉時照樣可報

## 1.9.0

### ★ 行為修正：Egress 閘道改為純域名白名單，不再注入／剝除 Authorization

平台已硬切（ADR 0010／0011，2026-07-29，無相容期），舊版文件的憑證模型整個反了：

- **閘道只做域名驗證**：外部服務（EgressService）= slug + base_url 白名單。
  Runtime 不再解密、注入或校驗憑證；寫入 API 拒絕憑證欄位
  （`auth_type ≠ none` 或非空 `connection_config` → 400）。
- **呼叫端 headers（含 `Authorization`）原樣轉送**，只擋 hop-by-hop
  （`Host`、`Content-Length`、`proxy-*`）。舊文件「閘道會剝掉自帶
  Authorization（實測回 401）」的行為已不存在；401 的語義反轉為
  「外部 API 拒絕 app 自帶的憑證」——是 app 側問題，不是平台設定。
- **金鑰責任改在 app**：API key 存 `ctx.secrets`，action 自組
  `headers={"Authorization": ...}` 傳給 `ctx.http.call`（簽名本就收 `headers`）。
- **設定入口搬家**：`/dashboard/settings/integrations` 已移除；唯一入口是
  Builder（`/builder/{app_id}`）的「外部服務」tab，同處做租戶級建立與
  per-app 授權（新建預設授權本 App）。建立需 `builder.access` 且本 App
  擁有者或 `system.admin`；外部服務為租戶共用池、無服務擁有者。
- **授權是兩層**：slug 沒建立（`egress_service_not_found`）與服務未授權給
  本 App（`egress_not_authorized`）都會連不出去，排錯要分開看。

更新範圍：SKILL.md（ctx 模組註解、Action 範例、錯誤處理）、
`custom-app-dev-guide.md` §25 全節、`troubleshooting.md` 對外呼叫症狀列。
依據：平台 ADR 0010（external-service-domain-only）、ADR 0011
（external-service-builder-entry），並經 `connector_proxy.py`、
`egress_services.py`、`action_context.py` 原始碼核對（2026-08-21）。

## 1.8.0

### ★ 破壞性：登入與 API 改走租戶空間 `https://[tenant].ai-go.app/*`

**沒更新到本版的話，AI GO 的登入已經是壞的。**舊版硬編主站 apex，而 apex 實測已回
`401 {"detail":"帳號或密碼錯誤"}`——與密碼真的打錯**完全同形**，所以症狀會偽裝成
憑證問題，往密碼方向查一定查不到底。

```
POST https://ai-go.app/api/v1/auth/login       → 401 帳號或密碼錯誤   ← 舊版走這條
POST https://urfit.ai-go.app/api/v1/auth/login → 200 access_token OK  ← 本版走這條
```

**更新後要做的事**（否則腳本會在第一步停下）：在 `~/.aigo/.env` 加一行
`AIGO_TENANT=你的租戶前綴`（就是登入時網址列的第一段，例如 `urfit`），
然後 `uv run python scripts/aigo_auth.py status` 確認。跨租戶的專案改在該專案
`.aigo/config.json` 填 `"base_url": "https://demo.ai-go.app"`，會蓋過機器級設定。

---

以下為機制說明。平台的 workspace 子網域上線後，**租戶是由 Host header 解出來的**——
`{tenant}.ai-go.app/api/*` 同源代理到後端並保留 Host，所以 base_url 打哪個 host
就等於宣告「要登入哪個租戶」。apex 推不出任何租戶，`/login` 也已被收斂成
workspace finder（找工作區的頁面）。

401 同形是平台刻意的反帳號列舉設計：狀態碼、detail、是否跑滿一次 bcrypt 三者皆不可
區分。這正是本版**不留任何預設值、直接在 `resolve_base_url()` 擋掉 apex 並印出規則**
的理由——與其讓使用者去查一個無解的「密碼錯誤」，不如當場說清楚。

舊版另有一個獨立的 bug：`get_token()` 只讀環境變數 `AIGO_BASE_URL`、
**完全不看 `config.json` 的 `base_url`**，所以就算把 config 改成租戶網址，登入仍打 apex。

- `scripts/aigo_auth.py` 新增租戶空間的單一權威來源：
  - `resolve_base_url()` 三層優先序，**特定性越高越優先**：
    ① shell 環境變數 `AIGO_BASE_URL` / `AIGO_TENANT`（臨時覆寫、CI）
    ② `<專案>/.aigo/config.json` 的 `base_url`（這個專案綁定的租戶）
    ③ `.env` 的 `AIGO_BASE_URL` / `AIGO_TENANT`（機器級預設）。
    ②必須贏過③：機器級 `.env` 是預設值不是唯一值，否則同一台機器再也開不了
    另一個租戶的專案——而那個錯誤同樣以同形 401 浮現。
  - `AIGO_TENANT` 只給前綴（`urfit`），由 `tenant_base_url()` 組出完整網址。
  - `validate_base_url()`：擋掉 apex、`www`、`*.apps.ai-go.app` 與多層前綴；
    本機與 UAT（`uat-ai-go.app`）等非 `ai-go.app` 命名空間不套此規則。
  - `get_token()` 改走 `resolve_base_url()`；Token 快取加記 `base_url`，
    **換租戶即整份作廢**（Token 綁租戶，跨租戶沿用會變成難查的 403）。
  - `init_config()` 的 `base_url` 改為留空——沒有一個對全部租戶都成立的預設值。
  - `aigo_auth.py status` 會印出**實際生效的租戶空間與它來自哪一層**；
    `login` 遇 401 時直接列出「密碼錯 / 租戶錯」兩種可能，不再只叫人查密碼。
- `scripts/check_update.py` 新增破壞性版本偵測：遠端 CHANGELOG 新版節含「破壞性」
  字樣時，提示語升級為「必須更新」並說明不更新的後果（`--json` 多一個 `breaking` 欄位）。
- `run_e2e_tests.py` / `retest_verification.py` 移除 apex 預設值，改用 `resolve_base_url()`。
- `SKILL.md` Phase 1 新增「租戶空間網址規則」，並依 1.4.0 立下的判準新增**核心規則 29**
  （會誤導的錯誤要放進常駐的 SKILL.md——這條比靜默出錯更糟，401 是主動指向錯誤方向）；
  Phase -1 補上破壞性版本的處置。`README.md`、`custom-app-dev-guide.md` §2、
  `event-triggers.md` §1.3、`platform-behaviors.md` §6.1、`troubleshooting.md` 同步。

> 本版行為以**實機測試**（2026-08-08，同一組正確帳密對打 apex 與租戶空間）
> 加**平台原始碼核對**（`backend/app/core/workspace_host.py`、`backend/app/api/auth.py`、
> `backend/app/services/user_provisioning_service.py`、`frontend/src/middleware.ts`）雙重確認。

## 1.7.0

### 登入身分／權限的口徑統一（★ 修正 1.6.0 的一項錯誤記載）

1.6.0 的 §10 與 `custom-app-dev-guide.md` §6 看起來互相矛盾（一邊說沒有 `user.ts`、
一邊示範 `import "../user"`）。這次比對平台前後端原始碼確認，**兩邊講的是不同管道，
都對，但各缺一半**；同時發現 1.6.0 有一句是錯的。

- **兩條管道分清楚**：「**是誰**」走 `__APP_TOKEN__` 的 JWT payload（一律可用）；
  「**能做什麼**」走 `__USER_ROLES__`／`__USER_PERMISSIONS__` 權限快照
  （**僅 internal 且非匿名渲染**才注入，`src/user.ts` 是它的封裝）。
- **修正**：1.6.0 寫「external App 的執行期**有**注入 `__CURRENT_USER__`」是錯的——
  `__CURRENT_USER__` **在任何模式都不存在**。
- **新發現：`src/user.ts` 不是每個 App 都有。** `api.ts`／`action.ts` 隨 App 建立產生，
  但 `db.ts`／`approval.ts`／`user.ts` 要**到 Builder 後台開一次「開發」分頁**才會注入 VFS。
  純走 API 的開發流程（本 skill 正是）`import "../user"` 會直接編譯失敗。
  §10.2 補上兩條補救路徑（請用戶開一次分頁／直接讀全域，附等價實作）。
- **`custom-app-dev-guide.md` §13 全域變數表改為附注入條件的三欄式**：
  補 `__CUSTOM_APP_ROOT__`、`__USER_ROLES__`／`__USER_PERMISSIONS__`、`__AUTH_TYPE__`、
  `__PUB_API_BASE__`；並註明 `__IS_EXTERNAL__` 在 internal 是 `undefined` 不是 `false`，
  `__IS_AUTHENTICATED__` 只在匿名渲染出現且**恆為 `false`**，不能拿來判斷是否已登入。
- §3 檔案樹標出哪些 SDK 檔要 Builder 後台才會生出來；§6、`SKILL.md` 核心規則 23、
  `troubleshooting.md` 同步改口徑。

### `SKILL.md` 新增核心規則 28：時區解析

依 1.4.0 立下的判準（不拋例外、不報警告的靜默出錯要放進常駐的 `SKILL.md`，
因為 references 是按需讀取），`platform-behaviors.md` §8 符合條件——原生 TIMESTAMP／DATE
是 offset-naive 的 UTC，JS 當成本地時間解析後在 UTC+8 直接差 8 小時，
實測讓相隔 6 分鐘的打卡算成 **8.1 小時**工時並寫進 `hr_attendances.worked_hours`（影響薪資）。
比照規則 26／27 的寫法新增，內文精簡並指向 §8。

### `platform-behaviors.md` §11 併入 §4.3

§11 與 §4.3「`validate_picking` 的實測行為（含冪等陷阱）」內容重複。真正新增的一項
（沒有 `stock_moves` 明細的單呼叫 validate 不會產生任何庫存異動、也不報錯，
而明細是 seed 表 App 寫不了，UI 應直接停用按鈕）併入 §4.3 並補上判斷範例，§11 刪除。
`troubleshooting.md` 原指向 §11 的兩列改指 §4.3。

### 其他

- §8 補上 `toTime()` 的**適用範圍**：對 DATE-only 值補 `T00:00:00Z` 只在非負偏移時區安全，
  負偏移時區會整批退一天；DATE-only 欄位建議一律以字串比對／顯示。
  本檔開頭的驗證環境補記時區為 UTC+8。
- §10.3 的 `currentIdentity()` 補**安全警語**：解出的 `sub` 由前端可竄改，
  寫入身分欄位（如 `import_jobs.user_id`）時必須在 Server Action 用 `ctx.user_id` 覆蓋
  （與「前端隱藏只是 UX 不是安全邊界」、核心規則 23 同一脈絡），附 Python 範例。
  同時把 Annex B 廢棄函式 `escape()` 改成 `TextDecoder` 寫法。
- `troubleshooting.md` 新增 4 條徵狀速查（`import "../user"` 編譯失敗、
  `__IS_AUTHENTICATED__` 誤用、身分欄位被竄改、負偏移時區的 DATE 欄位），
  並改寫 `__CURRENT_USER__` 那一列。


## 1.6.0

### `platform-behaviors.md` 新增四節：時區、NOT NULL、登入身分、扣帳判定

承 1.4.0，這批來自 26 支 Custom App 的逐頁實機測試（含每個寫入動作比對資料庫實際內容），
補的是「只有真的按下按鈕才會浮現、看文件與型別都看不出來」的行為。

- **§8 原生 TIMESTAMP／DATE 是 offset-naive 的 UTC**（★ 靜默出錯）：平台混用 timestamptz
  （`created_at`，帶 `+00:00`）與原生 TIMESTAMP／DATE（`check_in`／`date_from`／`work_date`）。
  後者存的是 UTC，但 ECMAScript 規定不帶時區的字串視為本地時間，在 UTC+8 直接差 8 小時——
  實測相隔 6 分鐘的上下班打卡被算成 **8.1 小時**工時並寫進 `hr_attendances.worked_hours`。
  附可直接沿用的 `toTime()`；顯示與日期推導同樣不可切字串。
- **§9 NOT NULL 欄位只有在真的送出時才會浮現**：`GET /refs/tables/{table}/columns` 不回
  nullable 資訊，列出實測到的 8 張表必填欄位，以及 TIME 欄位不收純時間字串（要送完整 ISO datetime）。
- **§10 internal runtime 不注入 `__CURRENT_USER__`**：改解 `__APP_TOKEN__` 的 JWT payload
  取 `sub`／`email`／`tenant_id`，不需呼叫本 skill 禁止的 `/api/v1/auth/me`。
  這不只是顯示用途——`import_jobs.user_id` 是 NOT NULL，取不到就無法新增。
- **§11 `validate_picking` 之後 `state` 不會變**：補上 §4.3 未涵蓋的一項——沒有 `stock_moves`
  明細的單據呼叫 validate 不會產生任何庫存異動，而明細是 seed 表、App 寫不了，UI 應直接擋掉。
  （1.7.0 已併入 §4.3，§11 移除。）

`troubleshooting.md` 同步補 8 條徵狀速查。

> §10 關於 `__CURRENT_USER__` 與 `user.ts` 的記載在 1.7.0 有更正與補充，以 1.7.0 為準。

## 1.5.0

### 憑證改以 `~/.aigo/.env` 為預設位置（★ 避免更新 Skill 洗掉憑證）

`npx skills update` 的實作是重跑 `add`，而 installer 對目標資料夾先做
`rm(path, { recursive: true, force: true })` 再整包複製——**整個 skill 目錄會被刪掉重建**。
先前文件卻引導使用者在 skill 目錄下執行 `aigo_auth.py setup`（`cd scripts` 跑 E2E 亦同），
憑證因此會落在 `<skill>/.aigo/.env`，一次更新就全數消失；又因被 `.gitignore` 忽略、
不在任何 commit 內，無從還原。（git clone 安裝走 `git pull --ff-only` 不受影響——
pull 不會刪除 ignored 檔案。）

- `aigo_auth.load_env_file()` 改為依序讀 `<專案>/.aigo/.env` → `~/.aigo/.env`，
  **先讀到的優先**（環境變數仍最優先）。專案級只需寫要覆寫的鍵，其餘沿用機器級。
- `aigo_auth.py setup` 不帶參數時改寫 `~/.aigo/.env`；要寫進特定專案改用
  `setup <專案路徑>`。新增 `credentials_path()` 供其他腳本取得位置。
- `status` 同時列出機器級與專案級憑證檔及其存在狀態。
- 找不到憑證時的 `RuntimeError` 訊息改指向 `~/.aigo/.env`。
- `README.md`／`SKILL.md` 補上「憑證不得放進 Skill 安裝目錄」的警告與查找順序表；
  README 的 E2E 範例改用 `AIGO_PROJECT_ROOT` 指向使用者的 app 專案。

> 既有把憑證放在專案 `.aigo/.env` 的使用者不受影響，行為完全相容。
> 若你的憑證目前在 skill 目錄裡，請儘快搬到 `~/.aigo/.env`。

## 1.4.0

### 新增 `references/platform-behaviors.md`：實測平台行為補遺

以正式站單一租戶實跑 API 取得，補上規格文件沒寫、但一踩就卡住的行為。
全部條目都附驗證方式與實測數字。

- **DB Proxy 查詢**：單次硬上限 500 筆、回傳是裸陣列（無 `total` 信封）；
  `offset` 分頁**必須指定唯一鍵排序**，否則預設的 `created_at` 有重複值時會
  跨頁重複又漏抓（實測某表 1866 筆只取回 1860 筆，且不會拋任何錯）。
- **`custom_data` 不能在伺服器端過濾**：四種 JSONB path 語法全部回 400。
  衍生的設計規則是「要被篩選／排序／分頁的維度一律放原生欄位」。
- **補上 `queryAdvanced` 的完整簽名**（`src/db.ts` 有，但文件未載）。
- **寫入 TIMESTAMP 欄位不可帶時區**：`toISOString()` 結尾的 `Z` 會讓 asyncpg 回 500，
  附可接受／不可接受的格式對照表。另記一個 UTC+8 下 `toISOString().slice(0,10)`
  會退回前一天的日期陷阱。
- **平台 seed 表只能宣告 read**：新增錯誤碼 `seed_table_readonly` 的說明與
  已知表清單（`stock_moves`／`stock_quants`／`mrp_workorders`），
  以及「寫來源單據 + `ctx.erp.*` 觸發」的正確做法。
- **`ctx` 實際有 20 個命名空間**（平台規格文件列 8 個），並補上 `ctx.erp` 的六個白名單方法
  與回傳型別。釐清 `/internal/ctx/invoke` 的 **403 代表「方法不在白名單」**，
  不是「能力不存在」——`dir()` 對遠端代理物件取不到方法名，只能實際呼叫判斷。
- **`ctx.erp.validate_picking` 的冪等陷阱**：實測成功後 `stock_pickings.state`
  **不會**轉為 `done`（只寫 `date_done`），真正反映完成的是 `stock_moves.state`。
  以單據 state 做冪等判定會導致守門永遠不生效。
- **Builder API 兩個必填／衝突**：`DELETE /source/files` 需 `expected_version`；
  發布若會移除既有 action 會回 409 `ACTION_REMOVAL`。
- **Internal App 執行期網址**為 `{tenant}.ai-go.app/runtime/{slug}`，
  並註明 App 渲染在 Shadow DOM 內（自動化測試會踩到）。
- **Server Action 必須 publish 後才可呼叫**，只 sync 會回 404。

`troubleshooting.md` 同步新增 8 條錯誤速查，皆指向本檔對應章節。

### `db.json` 不再是 Data Reference 的判定依據（★ 修正既有指引）

實測 `src/db.json` 在 VFS 內恆為 `{}`，即使 Data Reference 全部註冊成功——
它是執行期注入檔。原先 SKILL.md Phase 0 有一條 ★ 重要步驟要「解析 db.json 列出
SaaS 表、欄位、權限、`app_domain` 分布」，照做只會拿到空清單。

- `SKILL.md` Phase 0 步驟 5、Phase 1.5 盤點步驟改走
  `GET /api/v1/refs/apps/{app_id}`，並明說 db.json 不可作為判定依據。
- `custom-app-dev-guide.md` §19 兩軌差異表、§19 決策流程、§22.x 加入引用流程、
  `CONTEXT.md` 同步改口徑。

### 靜默出錯的兩條升為核心規則

`platform-behaviors.md` 是按需讀取的，但 `offset` 分頁與 `validate_picking` 冪等
這兩條**不拋例外、不報警告**，agent 不會因為看到錯誤而去翻文件。故規則本體
放進常駐的 `SKILL.md`（核心規則 26、27）。

### 其他

- `custom-app-dev-guide.md` §7 ctx 清單補 `ctx.erp` 並指向 `platform-behaviors.md` §4.2。
- §18 app_domain 補上「前端過濾 + 500 筆上限」的複合風險警語。

## 1.3.0

### 租戶邊界：補上「表沒有 `tenant_id` 不等於沒保護」

- **起因**：開發者實測回報「`announcement_reads` / `import_mappings` / `ir_sequences` /
  `msg_messages` / `account_accounts` 沒有 `tenant_id`，是 bug 嗎？」——查證結論是
  **五張全部刻意設計、租戶隔離正常**，但本 Skill 先前完全沒有描述租戶邊界形態，
  §20.2 的回應範例又剛好拿了自帶 `tenant_id` 的 `customers` 當例子，等於默認
  「每張表都有 `tenant_id`」。Agent 依此推論會走上兩條錯路：誤判該表不安全而改用別的表，
  或自己補 `WHERE tenant_id = ...`（那些表根本沒這欄位，直接失敗）。
- **新增 `custom-app-dev-guide.md` §20.3「租戶邊界：不要用『有沒有 `tenant_id`』判斷」**：
  列出 DB Proxy 的四種邊界形態（自帶 `tenant_id` ／ 欄位別名 `company_id` ／ 父表歸屬
  `EXISTS` 子查詢 ／ 全域表刻意不過濾）與各自的代表表，並給兩條實作守則
  （不自補 `WHERE tenant_id`、不因缺欄位就改用別的表）。原 §20.3 典型使用流程順延為 §20.4。
- **`SKILL.md` 新增核心規則 25「表沒有 `tenant_id` 不等於沒保護」**（★ 強制）：
  reference 是按需讀取的，但真正會誤判的時點是 Phase 1.5 查欄位結構的當下，
  agent 未必開過指南——故規則本體放進常駐的 SKILL.md，並在 Phase 1.5「資料架構設計」
  盤點步驟就地補一句警語。
- **§20.2 補註**：明示回應範例是「自帶 `tenant_id`」形態，不是每張表都有。
- **§17 常見問題速查**：新增一列，讓 agent 不必讀完 §20 就能命中答案。
- 平台側同步：AI GO repo `docs/integrations/custom-app-agent.md` §7.2 補上第四種形態
  （全域表）與同一條警語。

## 1.2.0

### 對外 API 呼叫改回 `ctx.http.call` 閘道（反轉 1.1.0 的指引）

- **1.1.0「直接 `import httpx`」的指引已被實測推翻**：AI GO runner pod 是
  **default-deny egress**（`httpx`/`requests`/`urllib.request` 在沙箱 denylist，
  出口網路只放行平台閘道與 DNS），raw httpx 直連**必定 timeout**。
  實測（2026-07-28，Developer 平台沙箱）：raw `httpx.get(...)` 20 秒 timeout；
  `ctx.http.call` 3/3 成功。raw httpx 寫法的 action 測不過沙箱，
  而送審門檻要求每支 enabled action 至少一次 success——等於卡死。
- 對外呼叫一律 **`ctx.http.call("<egress-slug>", "<path>", method=..., body=...)`**：
  base_url 與憑證來自租戶在後台 `/dashboard/settings/integrations` 以**同名 slug**
  註冊的 **EgressService**。回傳 dict（`status` + `data`），要自己檢查 status。
- **憑證不可自帶 `Authorization` header**：閘道會剝掉自帶的授權標頭
  （AI GO `connector_proxy._sanitize_headers` 與 Developer 平台 `dev_ctx._STRIPPED`
  兩邊都剝），實測回 **401**。金鑰歸 EgressService，action 不碰，
  也不需要為它開 `ctx.secrets` key（`ctx.secrets.get()` 留給 webhook 驗簽等
  非對外憑證用途）。
- 同步改寫：
  - `SKILL.md`：Phase 0 步驟 8（盤點 egress slug、raw httpx 標記必改）、
    Phase 1.5 項目 4.6（盤點表改 `slug + base_url`、金鑰不開 secret key）、
    Phase 3「呼叫外部 API」範例、ctx API 清單補 `ctx.http.call`、
    「錯誤處理：Action 對外呼叫失敗」（timeout／401 對症分流）
  - `custom-app-dev-guide.md` §25：全面改寫（呼叫寫法、EgressService 註冊、
    症狀對照表、規劃階段盤點）；§7 ctx API 清單補回 `ctx.http.call`；§17 速查列同步
  - `troubleshooting.md`：「Action 打第三方 API 連不出去」「Action 超時」兩列
- 寫法對齊 aigo-template-transfer-skill v0.4.0（鐵律 6、pollution-signals、
  `raw_http_outbound` 掃描規則）。

## 1.1.1

- 後台頁面一律改用**相對路徑**指引（`/dashboard/settings/integrations`、`/dashboard`），
  不再寫死主機名稱——子網域日後可能變動。
  與 `event-triggers.md` 既有的 `/dashboard/settings/app-crons` 寫法一致。
- §25.2 補上這條慣例，避免後續文件又寫回完整 URL。

## 1.1.0

### 對外 API 呼叫與 Egress 白名單

- **移除 `ctx.http.call` 的所有記述**（SKILL.md、`custom-app-dev-guide.md` §7）。
  原本把它列為呼叫外部 API 的方式，會把 agent 帶往錯誤路徑。
- Server-Side Action 呼叫第三方 API 一律**直接 `import httpx`**，
  金鑰走 `ctx.secrets.get()`，並強制設 `timeout=`。
- 新增 `custom-app-dev-guide.md` **§25 對外 API 呼叫與 Egress 白名單**：
  呼叫寫法、白名單設定位置（後台 → Settings → Integrations）、
  權限不足時的處置、被擋掉時的診斷準則。
- Egress 白名單納入流程各階段：
  - Phase 0 新增步驟 8「盤點對外呼叫與 Egress」
  - Phase 1.5 新增計畫項目 4.6「對外 API 呼叫盤點」——規劃階段就要列出網域並提醒申請
  - SKILL.md「錯誤處理」新增「Action 對外呼叫失敗」小節
  - `troubleshooting.md` 新增對應速查列
- 核心準則：對外呼叫失敗時**先讀 API 回傳的 error message**；
  指向 Egress 或權限就停止改 code，引導用戶設定白名單
  （看不到設定頁 = 權限不足，請租戶管理員代設）。

### 憑證與 Token

- 新增 `aigo_auth.get_token()` 作為所有 API 呼叫的統一入口：
  依序嘗試「未過期 Token 快取 → `refresh_token` 換發 → `.aigo/.env` 帳密登入」。
- Token 快取於 `.aigo/token.json`，剩餘不足 5 分鐘提前換新
  （平台 Token 效期 1 小時，避免長流程中途 401）。
- 憑證改放 `.aigo/.env`（`.gitignore` 已涵蓋 `.aigo/`），**每台機器設定一次**即可，
  不必每次開發前設環境變數；環境變數仍為合法來源。
- `aigo_auth.py` 新增 CLI：`setup` / `login` / `status` / `logout`
  （`status` 不顯示秘密值）。
- Phase 0 明訂 agent **不得向用戶索取、代為輸入或寫入密碼**；
  憑證檔一律由使用者本人填寫。
- `run_e2e_tests.py`、`retest_verification.py` 改讀 `.aigo/.env`。

## 1.0.0

- 首次標記版本號。
- 新增 Skill 自我更新檢查機制：`VERSION`、`scripts/check_update.py`、
  SKILL.md「Phase -1：Skill 自我更新檢查」、Claude Code / Codex SessionStart hook 範本。

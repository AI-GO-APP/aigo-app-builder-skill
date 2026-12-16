# 錯誤速查

> 任何一步失敗、或收到非預期狀態碼時查這裡。**先查表再動手**——
> 下面多數症狀有明確成因，自行推測修法通常會改錯地方。
> 查完表仍無解、開始懷疑平台 → 先走 `pre-report-self-grill.md` 六輪自審：
> **預設平台必定正確、失敗是自己操作有誤**，排除完才能回報。

---

## 目錄

- 錯誤速查表
- 查不到怎麼辦

---

## 錯誤速查表

| 錯誤 | 解法 |
|------|------|
| 白屏 | 確認 `src/main.tsx` 正確掛載 React；**先開 console**——有 `ReferenceError` 看下一列 |
| **白畫面＋console `Uncaught ReferenceError: Cannot access 'Ee' before initialization`，堆疊首幀在 `esm.sh/scheduler…`** | **app 自己的 use-before-declaration（TDZ）**，不是平台或 esm.sh 壞了。compile 走 esbuild**只轉譯不驗型別**，`compile_errors: []` 照樣過；`'Ee'` 是自家 bundle 的 minified 變數名（每次編譯會變）。定位（兩種，都不必手動比對 bundle offset）：① **bundle 內含 inline source map（含 sourcesContent，2026-09-03 實測）**——devtools 開著 JS source maps，把 console 那則錯誤的堆疊展開，esm.sh 那幾幀下面就是 `src/App.tsx:行號` 的原始位置；② 本機跑 `aigo_typecheck.py`，TS2448 直接指到原始檔行號。修法：把宣告移到使用之前。**發布前跑 typecheck 就不會發生**（SKILL.md Phase 4 步驟 1.5） |
| 路由不動 | 使用 `HashRouter`，不可用 `BrowserRouter` |
| 頁面無法捲動 | Layout 需 `height: 100vh; overflow-y: auto` |
| CSS 不生效 | 確認 `main.tsx` 中 `import "./App.css"` |
| CSS 變數遺失 | `:root` 改為 `:host, :root` |
| `db.update()` 400 | 用 `{"data": {...}}` 包裝 payload |
| `db.ts` 500 | 確認 Data Reference 已建立並發布 |
| `hasPermission()` 全 false／`getRoles()` 空陣列 | 權限快照（`__USER_ROLES__`／`__USER_PERMISSIONS__`）**只注入 Internal App 且非匿名渲染**，External／匿名恆為空——不是 bug，UI 要有降級路徑；也別改用 `/api/v1/auth/me` 硬撈 → `custom-app-dev-guide.md` §6 |
| `import ... from "../user"` 編譯失敗／找不到模組 | `src/user.ts`（連同 `db.ts`／`approval.ts`）**要在 Builder 後台開過「開發」分頁才會進 VFS**，純 API 建立的 App 沒有。請用戶開一次分頁，或改直接讀注入的全域 → `platform-behaviors.md` §10.2 |
| 角色改名後條件顯示失效 | 判斷寫死了角色名稱；改用 permission 標籤（`模組.動作`），`system.admin` 自動通過 |
| 回傳帶 `approval_status: "pending"` | 命中租戶簽核流程，**既非成功也非失敗**。記錄已寫入但未生效，**不可重試 insert**（會重複建單）→ `custom-app-dev-guide.md` §24 |
| Action 拋「需要簽核審批」 | `ctx.db.update/remove` 或 `ctx.erp.*` 的 pre-guard，操作**未執行**、payload 已暫存，核准後平台自動執行 → **不重試、不換路徑繞過**（§24） |
| 寫入「成功」但預設表資料沒變 | 十之八九是簽核攔截：先看回傳有無 `approval_status` / 例外訊息，不要往 Data Reference 權限或 500 方向誤診 |
| **腳本印出「⛔ 這個租戶已經在 AI GO v2 上」** | 不是故障：這個租戶已升級到 AI GO v2，本 skill 不適用，腳本在送出請求前就停下了。不重試、不換方式登入、不清紀錄；讀 `references/v2-handoff.md` 照交接流程做。使用者說沒有升級時照該檔 §1 重探 |
| **登入回 401「帳號或密碼錯誤」** | 兩種成因**平台刻意讓它同形**：① 密碼錯 ② `base_url` 指到**別的租戶**——同一組帳密在其他租戶等同不存在。先確認網址是 `https://[tenant].ai-go.app`（tenant = 用戶登入時網址列第一段），**別一路往密碼方向查**。`aigo_auth.py status` 會印出實際生效的租戶空間 → `platform-behaviors.md` §6.1 |
| 打 `https://ai-go.app/...` 沒反應／導去找工作區的頁面 | apex 已不是租戶入口，`/login` 被收斂成 workspace finder。全平台規則是 `https://[tenant].ai-go.app/*` → `platform-behaviors.md` §6.1 |
| **`aigo login` 開的頁面輸入正確帳密仍回「帳號或密碼錯誤」** | 依序查：① `python3 scripts/aigo_cli_check.py`——CLI < 0.5.0 的瀏覽器登入打 apex，平台一律 401 且與密碼錯同形（回非零就請用戶重裝，別查密碼）② 頁面網址第一段是不是正確的租戶（0.5.0 起要 `aigo login --workspace <租戶名>`；開到 `ai-go.app` 就是沒帶）③ 都對才查該帳號是否為該工作區成員、密碼是否正確。API 呼叫端可看回應 header `X-Auth-Error-Code`（`workspace_required`＝沒帶工作區；`workspace_not_found`＝工作區名稱不存在或被保留，多半是租戶名打錯；沒這個 header＝工作區對了，是帳密或成員資格）→ `hosted-apps.md` §3.3 |
| `aigo update` 回 `gh: Not Found (HTTP 404)`／`install script failed (exit 127)` | 到 0.6.0 為止所有版本的 `aigo update` 都抓私有 repo，一般使用者必失敗，不是權限沒設好。改重跑公開 installer：`curl -fsSL https://raw.githubusercontent.com/AI-GO-APP/aigo-cli-releases/main/install.sh \| bash`，再 `aigo --version` 確認 → `hosted-apps.md` §3.3 |
| 401（API 呼叫，非登入） | 先分兩種：**有 token 且之前打得通**＝token 過期，重新登入；**登入本身 401** → 「登入回 401『帳號或密碼錯誤』」與「`aigo login` 開的頁面…」兩列 |
| 409 Conflict | VFS 版本衝突，重新 GET 後重試 |
| **本機刪掉的 action 發布後還能呼叫（回 200、跑的是舊程式碼）；或 sync 中止並列出 `actions/` 路徑（`RemoteOnlyFilesError`）** | 兩件事疊在一起：① `sync_to_cloud()` 走 PATCH，**只新增或覆寫、不刪遠端檔** ② 平台判斷 action 能不能跑**只看 VFS 有沒有 `actions/<name>.py`**——`actions/manifest.json` 拿掉登記不會下架（沒登記時 `is_enabled` 預設 true），`confirm_removal=true` 也只是放行 409、本身不刪檔（原始碼 `action.py`／`custom_app.py`，2026-10-05 核實）。1.68.0 起遠端有本機沒有的 `actions/` 檔時，sync 會在寫入前中止並列出來。**處理**：把清單給用戶確認 → 要下架就 `full_deploy(..., on_remote_only="delete", delete_paths=[用戶確認過的路徑])`，或 `delete_remote_files()` 帶例外的 `paths` 後重新同步（`sync_to_cloud()` 自己不刪：它收到的 `files` 可能只是部分檔案）；發布時平台回 409 `ACTION_REMOVAL` 是預期的二次確認——**先對 `removed_actions` 與用戶確認過的清單一致，再帶 `confirm_removal=True` 重發，不要第一次就帶**；要保留（本機只同步部分檔案、別人在 Builder 剛加的 action）就 `on_remote_only="keep"`。暫時不想刪檔又要立刻停用 → manifest 該筆寫 `"is_enabled": false`（呼叫回 403），但檔案仍在，下次有人用沒有這筆的 manifest 覆寫就會復活。對帳：`GET /api/v1/actions/apps/{app_id}` 列的是**草稿 VFS 裡的檔案**，不是 manifest |
| 409 `ACTION_REMOVAL` | 本次發布會移除既有 action（回應的 `removed_actions` 列出是哪些）。用戶確認真的要移除（綁在它上面的 webhook／排程會斷）→ 帶 `?confirm_removal=true` 重發（2026-09-09 prod 實打）；不是要移除 → 把該檔放回。閘門順序：400 `INVALID_ACTION_CODE` → 409 `ACTION_REMOVAL` → 409 `EGRESS_NOT_READY`，前一道過了才會看到下一道 → `platform-behaviors.md` §5.2 |
| **409 `EGRESS_NOT_READY`（新建 App 什麼都沒改就發不出去；或清了示範 action 還是擋）** | 閘門讀的是「`actions/*.py` 字面 `ctx.http.call` slug **∪** `_template.json` 的 `required_egress` 宣告」聯集（prod 實打＋原始碼 `publish_guard.py`）。`starter-internal`／`starter-external` 起手式自帶 `_template.json` 宣告 `openrouter`（2026-09-09 實打時是 `openai`；2026-11-24 prod 實打 409 的 `gaps[]` 是 `slug: openrouter`、`kind: unauthorized`，來源指向這兩個檔），示範 action `actions/summarize_leads.py` 也呼叫它——**兩個檔都要刪**（只刪 action 仍擋；README 與 `actions/manifest.json` 殘留不影響閘門）。刪法：`DELETE /builder/apps/{id}/source/files {"paths":[…],"expected_version":<vfs_version>}`（`aigo_sync.py delete_remote_files()`；`sync_to_cloud()` 只 PATCH 不會刪，`full_deploy(on_remote_only="delete", delete_paths=[用戶確認過的路徑])` 只管 `actions/` 底下、不含 `_template.json`）。真的要用該服務 → `gaps[]` 缺項是設定缺口（不是 bug）：向用戶說明目的地與會送出的資料、同意後由 AI 建立／授權（dev-guide §25.2 確認流程）；確定用不到又暫時不清 → `?confirm_egress_gaps=true`（發布後呼叫該 slug 必失敗）。發布前 `aigo_publish.py` 的 `egress_preflight()` 會先列出來 → `platform-behaviors.md` §5.3 |
| 423 Locked | 有待審核的發布，等待或取消 |
| 寫入日期時間欄位回 500 `offset-naive and offset-aware` | 送了帶 `Z` 的 `toISOString()`。TIMESTAMP 欄位吃 offset-naive，改用 `toISOString().slice(0, 19)` → `platform-behaviors.md` §2 |
| 宣告 create/update 權限回 403 `seed_table_readonly` | 該表是平台衍生表（`stock_moves`／`stock_quants`／`mrp_workorders` 等），只能 read。改寫來源單據再用 `ctx.erp.*` 觸發 → `platform-behaviors.md` §3 |
| `filters` 指到 `custom_data` 回 400 `不合法的欄位名稱` | JSONB 不支援伺服器端過濾。要篩選的維度請放原生欄位 → `platform-behaviors.md` §1.3 |
| 分頁取回的筆數比實際少 | `offset` 分頁沒指定唯一鍵排序，預設 `created_at` 有重複值時會跨頁重複又漏抓。加 `order_by: [{column:"id",direction:"asc"}]` → `platform-behaviors.md` §1.2 |
| 刪除 VFS 檔案回 400 缺 `expected_version` | `DELETE /source/files` 的樂觀鎖必填，body 為 `{paths, expected_version}` → `platform-behaviors.md` §5.1 |
| VFS 寫入回 400 `無效的檔案路徑` | 路徑含 `\`、以 `/` 開頭、或含 `..` 段。用 POSIX 相對路徑（`actions/foo.py`）；`Actions/`→`actions/` 等大小寫會被自動折疊 → `custom-app-dev-guide.md` §10 |
| 使用者回報看到「App 已載入但沒有顯示任何內容」 | 平台空渲染偵測（相依載完後 8 秒 root 全空）。真啟動失敗 → 查 runtime-errors；app 其實沒壞 → 是「長 API 擋住首次渲染」的誤報，改成先渲染 skeleton → `platform-behaviors.md` §11 |
| 使用者回報的 banner 寫「**共用元件下載失敗**」或「載入比平常久，請重新整理」 | 不是空渲染、不是 app 啟動失敗——是 esm.sh 相依下載失敗／卡住（15 秒）。每次都失敗 → 查 app 有沒有 import `react/`、`react-dom/` 下不存在的子路徑；偶發 → 網路或 CDN，請用戶重新整理 → `platform-behaviors.md` §11 |
| 試跑回「draft runner not ready」 | 有 requirements.txt pin 時試跑走專屬 draft runner，冷啟最長約 60 秒——稍候重試，不是壞了 → `custom-app-dev-guide.md` §16.2 |
| 發布／試跑回 422 `WHEELHOUSE_*` | `actions/requirements.txt` 出界：格式限 `name==version`、≤20 行、wheel 合計 ≤80 MiB；`WHEELHOUSE_RESOLVE_FAILED` 常見成因是套件沒有 aarch64 預編譯 wheel → `custom-app-dev-guide.md` §16.2 |
| Builder 引用頁籤 jsonb 欄顯示 `[object Object]`／存檔炸 invalid JSON | 舊版顯示 bug 已修（2026-08）：現在顯示與輸入都是 JSON 字面值——字串要帶引號（`"pro"`），物件寫 `{"k":"v"}` |
| Action 全面逾時、且最近改過 requirements.txt | 依賴安裝失敗會讓 runner 起不來（不帶病上線）。先回頭檢查 requirements.txt 的 pin，不要改 action 邏輯 → `custom-app-dev-guide.md` §16.2 |
| **只要 VFS 有 `actions/requirements.txt`，每支 action 就回 500 `An error occurred (403) when calling the HeadObject operation: Forbidden`** | 症狀（2026-09-09 單一租戶觀察）：第一發建 wheelhouse 會成功（wall 約 29 秒），之後每一發約 0.2 秒就 500；刪掉 `requirements.txt` 立刻恢復 200、放回又 500，退避重打 12 次／9 分鐘全數 500，`validate` 仍回 `valid: true`。★ **同日在另一個租戶做過對照組實驗，這個症狀「不會」重現**：同一支 app、同一支不 import 任何東西的探針 action，跑「無 reqs → 有 reqs → 拿掉（不 publish）→ 拿掉並 publish → 放回」五個相位共 16 發，再加一發 `import requests` 的驗證，**22 發全部沒有出現 `HeadObject`**，且 `requests.__version__` 正確回 `2.32.3`——證明 wheelhouse 真的有從 `requirements.txt` 建起來並掛上，帶著 `requirements.txt` 照樣回 200。所以**這不是「有 requirements.txt 就會壞」的普遍行為**，別照這條去猜平台故障。改依賴後發布會有一段約 **75 秒的 redeploy 空窗**（實測連三發 503「app runner 暫時不可用」，每發卡滿 25 秒後才轉 200），那是冷啟不是故障——**分辨法**：503「app runner 暫時不可用」是空窗，500 帶 `HeadObject` 才是本列的症狀（且本列只在一個租戶看過、對照組不重現，成因未明）。與 pin 寫錯無關（那是 422 `WHEELHOUSE_RESOLVE_FAILED` 並附 uv 的解析原文，見上兩列） → `custom-app-dev-guide.md` §16.2 |
| `ctx.erp.xxx` 回 403（來自 `/internal/ctx/invoke`） | 該方法不在閘道白名單。可用的十個見 `platform-behaviors.md` §4.2（含 `create_invoice`／`create_bill`／`reconcile_payment`／`cancel_payroll_run`，後兩者不套簽核 pre-guard）；403 是「方法未開通」不是「能力不存在」 |
| Action 超時 | 先看 manifest `timeout_ms`（1000～120000，prod v1.13.0 起真的生效；**v1.13.0 前發布的 app 要 republish 一次**才換上新 ceiling，否則仍 30 秒被切）；超過 120 秒的工作切批次；**這支 action 有走 `ctx.http.call` 就先看下一列**——那是另一道牆，跟 manifest 無關；若 timeout 出在對外呼叫，也要確認不是 raw httpx 直連（見下方「打第三方 API 連不出去」）→ `custom-app-dev-guide.md` §7 |
| **action 逾時之後，同一個 app 的其他呼叫短暫回 503** | 逾時的那支 action 停不下來（單次長 `time.sleep`、不帶 timeout 的 I/O、`except BaseException` 吞掉中止訊號），runner 自行重啟。依 `retry_after` 等待後會恢復；要根治就改寫法 → `custom-app-dev-guide.md` §7「逾時後停不下來的寫法」。平台 v1.16.2 前這條路徑會長時間 503（AI-GO #1839，已修） |
| **action 沒回 `timeout`，同一個 app 好幾分鐘都沒回應；webhook 一再重投、最後進 DLQ** | 多半是 action 卡在不釋放直譯器鎖的單一 C 呼叫，最常見的是正規表示式在大的或異常的輸入上回溯（例：每則 webhook 都去解析一個大 PDF）。runner 的逾時與自行結束都不會執行，要等 liveness 探針重啟（約 2 分 20 秒到 5 分鐘），當次呼叫失敗。改法：正規表示式的分支改成互斥，解析外部輸入前先檢查大小 → `custom-app-dev-guide.md` §7 第 5、6 條 |
| **走 `ctx.http.call` 的 action 提早被切（10 或 30 秒），manifest 明明寫 120000** | 這是 **egress 閘道**的 `timeout_ms`，設定在**那支外部服務**上：**預設 10000、硬上限 30000**（`PATCH` 60000／120000 回 422）。到期時平台砍掉**整支** action，`status: "timeout"`／`result: null`／`error: "Action 執行超時(<該服務的 timeout_ms>ms)"`——原文與 runner ceiling 那道**同形**，括號裡的毫秒數是閘道的值不是 manifest 的。**分辨法**：把對外呼叫換成純 `time.sleep(n)` 再試跑一次；同一支已發布 app 的 `sleep(100)` 回 `success`／`duration_ms 100002`＝ceiling 正常、牆在閘道（實測 `ctx.http.call` 那幾發全落在 30394～30405 ms）。想拿滿 30 秒就把該服務的 `timeout_ms` 調到 30000（`PATCH /builder/apps/{id}/egress-services/{service_id}`，先過 dev-guide §25.2 確認——租戶共用池，其他 App 一起變；沒設就是 10 秒）。`ctx.http.call` 沒有 per-call timeout 參數（傳 `timeout=` 回 `TypeError`），串流也不繞過（砍的是單次呼叫的總時間不是 idle） → `custom-app-dev-guide.md` §25.4 |
| 對外呼叫回 **413**「請求本體超過閘道的大小上限（8388608 位元組）」 | egress 閘道對**送出**的 body 上限 8 MiB。與另外兩道分開算：回應上限 `max_response_bytes` 5 MiB、呼叫 action 的 API 入口實測 12 MiB 可送 → `custom-app-dev-guide.md` §25.4 |
| 對外呼叫回 **429**「呼叫外部服務「x」的頻率超過每分鐘 120 次上限」 | egress 閘道的限流，key 是**單一 App × 單一 slug**（不是整個租戶）。在迴圈裡逐筆呼叫最容易撞到——改批次、加快取，或分攤到多次執行。這是平台保護不是上游拒絕 → `custom-app-dev-guide.md` §25.4 |
| **發布回 409 `EGRESS_NOT_READY`，但外部服務明明建好也授權了** | 第三種成因：服務**被停用**——409 的 `code` 一律是 `EGRESS_NOT_READY`，要看 `gaps[].kind` 才知道，這格是 `service_inactive`（`message` 寫「存在，但目前是停用狀態」）。授權當下會擋停用中的服務，但**之後停用不會回收授權清單**，所以「已授權 ∧ 已停用」是可達狀態。經用戶確認後重新啟用（`PATCH …/egress-services/{service_id}` `{"is_active": true}`，dev-guide §25.2；停用可能是別的 App 擁有者刻意做的，先問），**不要再建一個同名的**（slug 唯一）。`scripts/aigo_publish.py` 的預檢會把這格單獨標成「服務存在但已停用」 → `platform-behaviors.md` §13.5 |
| **Action 打第三方 API 連不出去** | 先看症狀對症：**timeout（約 20 秒）** = raw `import httpx/requests` 直連——runner 是 default-deny egress，必改 `ctx.http.call(<egress-slug>, <path>)`；**`ctx.http.call` 仍失敗** = slug 沒有同名「外部服務」或服務未授權給本 App → 經用戶確認後由 AI 建立（base_url 域名白名單，預設授權本 App）或補授權（dev-guide §25.2）；**401** = 外部 API 拒絕憑證——閘道不注入也不剝除 `Authorization`（域名驗證 only，ADR 0010），檢查 action 自組的 header 與 `ctx.secrets` 金鑰（app 側問題，別改外部服務設定）。前兩種設定問題**停止改 code**；建立需 `builder.access`＋本 App 擁有者或 `system.admin`，403 請租戶管理員操作 → `custom-app-dev-guide.md` §25 |
| pub/ API 403 | 確認 `allow_anonymous_access=true`；且**只有 `external` / `self_built` 能啟用匿名**，`internal` app 開不了——「內部工具想給訪客看一頁」拆成 Hosted public，不是把 app 改 external |
| **特定使用者開 app 拿 404「App 不存在」，別人正常** | 他的角色不在 app 的 `access_role_ids` 白名單內（fail-closed，刻意與查無此 app 同形、不用 403）。Custom：`PATCH /builder/apps/{id}/settings`；Hosted：`PUT /hosted-apps/{id}/access-settings`。先查白名單再查發布狀態；外部人員（經銷商／客戶）同樣是租戶成員，把他們的角色加進名單即可 → `member-admin.md` §3 |
| **`POST /invitations`／建角色／指派角色回 403，帳號明明有 `hr.member_manage`** | 後端子集規則：目標角色的 permissions 不是呼叫者權限的子集（例如想派「系統管理員」）、或建角色時要求的權限字串超出自己所有。印出差集給用戶，請更高權限者操作；不要換角色硬塞 → `member-admin.md` §2／§8 |
| **建排程回 403，帳號有 `builder.access`** | 寫排程要 `builder.app_cron_manage` 或 `settings.write`（`builder.access` 只能讀）。印平台原文、請管理員把 `builder.app_cron_manage` 加進開發者角色；**不要**導去 `/dashboard/settings/app-crons`（只有 admin／`settings.write` 看得到）、更不要要 `system.admin` → `event-triggers.md` §2.1 |
| **Hosted App 打 `/api/v1/open/*` 回 429** | 每分鐘 600 次、桶鍵＝該 app 的 API Key（整支 app 共用）。看 `X-RateLimit-Limit`，分批放慢；遷入逐列寫入先用 600/min 估時程 → `hosted-apps.md` §5 |
| **Hosted App 的 WebSocket／SSE 每 5 分鐘斷一次；>300 秒的請求 504** | ksvc 單請求 300 秒上限（平台常數）。client 做自動重連＋斷點續傳；長任務**切段、DB 存游標、每次 tick 接著做**——**不要**改成「先回應、背景跑」，縮到零的實例沒有在途請求就可能被終止。即時更新改用 SSE 並自己補漏掉的事件 → `hosted-apps.md` §2、§2.1、§7.4 |
| **Hosted App 在很多人同時在線時卡住：所有請求都很慢或沒有回應，沒有錯誤訊息** | 每個實例同時最多 80 個請求、最多 2 個實例。SSE 長連線一直占著名額（WebSocket 也一樣，沒有實測），用滿後新請求全部排隊。開 `always_on` 不會提高上限。先在 App 裡記錄每個實例開著幾條 SSE；每個分頁只留一條 SSE，接近 160 的改成定時重抓或問平台 → `hosted-apps.md` §2、§7.4 |
| **同租戶的 App 打 `http://<slug>` 連線被拒或逾時** | 私有別名連到被呼叫端容器的 18080，不是 8080（平台 2026-12-11 起，prod 隨平台下一版）。連線被拒：被呼叫端沒聽 `0.0.0.0:18080`，或沒有執行中的實例（別名不會叫醒 App）。逾時：別名還指 8080，把被呼叫端目前的設定原樣 `PUT /{id}/runtime-settings` 一次就會改寫。18080 上不認 `X-Aigo-*` → `hosted-apps.md` §6.1 |
| **Hosted App 搬進來後排程完全不跑／偶爾少跑一次，沒有錯誤** | 不跑：排程器寫在容器裡（`setInterval`／node-cron），縮到零就停——改成平台排程 → 轉發 action → Hosted 端點；少跑：工作在「先回 202、背景跑」或佔用列沒有到期時間，實例被終止後那格永遠不重跑；冷啟動吃掉 egress 的 `timeout_ms`（預設 10 秒），action 回 `timeout`（排程分頁顯示 `timeout`（錯誤色），但不計入連續錯誤、不會暫停，下一發成功就蓋掉）；排程漏跑只補一次、不逐格補（`event-triggers.md` §2.9）。另核 DB 裡的排程總開關 → `hosted-apps.md` §2.1 |
| **平台排程顯示成功，但工作其實沒做成** | 平台的成功只代表轉發 action 有回應；看 Hosted 端的執行結果表／健康檢查。轉發 action 是否吞錯誤要刻意決定 → `hosted-apps.md` §2.1 |
| **Hosted App 使用者「登入後一半請求變未登入」、in-process 佇列處理一半消失** | max-scale 2、無 sticky session，行程內狀態不跨實例。session／佇列／快取落平台的表或 `/data` → `hosted-apps.md` §2 |
| **Hosted App 自訂網域一直停在 `pending_dns`** | 依序查：① 記錄加在**名稱伺服器**那邊，不是註冊商（`nslookup -type=NS <網域> 8.8.8.8`）② Cloudflare 每筆都要灰雲（DNS only），橘雲會解析成 Cloudflare IP ③ `nslookup -type=CNAME <網域> 1.1.1.1` 要回 CNAME 不是 IP ④ 根網域看 `error_message` 是否缺所有權 TXT（僅 UAT）。轉 `active` 後 1–2 分鐘內報憑證名稱不符是正常的。**不要解除重綁試錯**——解除後列先轉 `releasing`，ALB 還沒卸憑證時第一輪 ACM 刪除回 InUse、列留到下一輪清掃才刪（摘要記 `release_pending`），這段期間重綁同一網域回 409 `DOMAIN_HOSTNAME_TAKEN`，是預期不是卡死（2026-11-03 起） → `hosted-apps.md` §9 |
| **Hosted App 沒人用卻一直有實例在跑** | `always_on` 被開了。照 `hosted-apps.md` §3.0 決策閘問一次業務問題，皆否就 `PUT runtime-settings` 關掉（五欄一起送） |
| **匯入 job `completed` 但 `imported_count: 0`，`sources[].status: "parked"`、無錯誤訊息** | 目標是自建表（`self_built_table`／`new_table`）——prod 的 import-worker 沒有 tier-3 旗標，靜默 park（API 回的 `tier3_write_enabled: true` 是另一顆 pod 的值）。改走本地腳本逐筆寫自建表；**已回報平台（2026-09-08）**，不必重複開單 → `data-operations.md` §5 |
| **匯入 job `failed`、每列「寫入失敗：必填欄位缺值（非空約束）」** | 目標預設表的必填欄沒對到來源欄——定稿前看 mapping 回應的 `table_required_columns`；已定稿改不了（PUT／retarget 409），補欄後重新上傳。CHECK 值域用 `aigo_data.py meta table` 查 → `data-operations.md` §5 |
| **`PUT /imports/{job}/mapping` 或 `retarget` 回 409「job 狀態 'x' 不可覆核定稿／不可切表重跑」** | 只有 `awaiting_mapping_review` 能改；PUT 一送出就派送 worker 寫入，不是「存草稿」。要改對應只能重新上傳 → `data-operations.md` §5 |
| **匯入 job 停在 `ready` 一分多鐘** | worker 是 scale-to-zero，冷啟動 40 秒～1.5 分鐘是正常；超過 3 分鐘才 `POST /{job}/execute` 重派 → `data-operations.md` §5 |
| **外部人員（無員工列的帳號）在 app 內全部 403 `policy_denied`** | 租戶資料存取規則的 `restrict` 用到 `$user.employee_id`／`department_id`／`manager_id`，對非員工帳號解不出→整列 deny。app 端無解；請管理員對外部角色改用 `$user.id`／`$user.role_ids`，或把用到員工欄位的規則只對員工角色下（`subject_role_ids`；規則沒有 allow，「設規則放行」做不到） → `custom-app-dev-guide.md` §27、`member-admin.md` §1 |
| **一般使用者用 internal app 時資料載不出來／操作沒反應，network 見 `/data-center/...` 403** | **builder.access 破口**：前端直呼了自建表 SDK（`queryTable` 等），以登入者身分過 `builder.access` 閘，無開發權限的員工會 403（租戶已切擋下模式且 app 已登記該表引用時例外，不會出現此症狀，但仍照下述改）。修法**只有一條**：包成 Server Action（`ctx.db.*`）＋前端 `runAction`，並在 action 內補授權分流；**不要**發 `builder.access` 給全員、也**不能**改成 external（`access_mode` 不可改）。開發帳號測不出此問題（必有 `builder.access`）→ `data-center.md` §7.5、`dev-rules.md` 規則 31 |
| **上線後資料「回到舊數字」／隔一陣子歸零；試跑時明明都對** | action 把狀態寫在 runner 本機檔（`open()` 寫 `.json`／sqlite）或程序全域變數：runner **不擋寫檔**，但 `/tmp` 是隨 pod 消失的 emptyDir，已發布 runner 縮到零或 publish 換 revision 就清空；試跑跑在**租戶共用 dev-runner**，檔案一直在所以測不出來。不是平台丟資料——改落自建表／`custom_data` → `custom-app-dev-guide.md` §19「禁止項」 |
| **呼叫 action 回 403** | 依序查：① **有 publish 嗎**——sync 與 compile 都不會讓 action 上線，觸發看的是**發布快照**（最常見成因）② action 在 `actions/manifest.json` 裡嗎、`is_enabled` 是不是 false、名字與 `runAction()` 傳的字串是否完全一致 ③ `use_dev=true`（開發預覽）才要求 `builder.access`——**已發布 action 只需登入＋app 可見度**；一般使用者連已發布 action 都 403 時查 app 的存取角色設定，不是叫他要開發權限（403 是權限，401 才是 token 過期）④ 403 是否其實來自 action **內部**——看執行紀錄的 `error`，不要只看外層狀態碼 |
| Compile 產物驗證失敗 | 檢查 main.tsx 入口和 App.css import |
| CRUD 驗證失敗 | 確認自建表已建立且欄位實體名正確 |
| Action 驗證失敗 | 檢查 execute(ctx) 函式、依賴模組是否可用 |
| Publish 一致性失敗 | 重新 sync → compile → publish 完整循環 |
| **`ctx.db` 讀寫自建表拋「自建表不存在：<實體名>」，但 `GET /data-center/tables` 看得到這張表** | 這支 app **沒有登記這張表的資料引用**——平台對沒引用的表回 404，刻意不透露表存在。`GET /api/v1/refs/apps/{app_id}` 確認後補登記：`POST /api/v1/refs/apps/{app_id}` `{table_name, columns[], permissions[]}`（`builder.access` ＋ 須為這支 app 的管理者：建立者／協作者／`system.admin`，否則 404「App 不存在」；只收登入 session），或 Builder「資料與 API 權限」分頁→「待允許的資料表」按「允許」（需 `builder.manage_access`）。**登記後不必重新發布**。REST 與資料中心 UI 建表都不會自動登記（Builder AI 建表、套用模板才會）。這是設計行為，**不是平台 bug、不回報** → `data-center.md` §7 |
| **有 `builder.publish`／`builder.access`，PATCH VFS、publish、AI 寫回、還原、升級模板、refs、secrets 卻回 404「App 不存在」（egress 授權同一判準，但回 403「僅 App 擁有者或管理員可管理外部服務」）** | 不是權限字串問題——呼叫者**不是這支 app 的管理者**（建立者／協作者／`system.admin`），`ensure_custom_app_manageable` 回與查無 app 同形的 404，後端記 `custom_app_save_denied` 事件（2026-10-29 起）。確認：`GET /builder/apps/{id}` 的 `is_manager` 為 `false`。解法：請擁有者 `POST /builder/apps/{id}/collaborators {user_id}` 把你加成協作者 → `member-admin.md` §3.7 |
| **有 `builder.manage_access`，`PATCH /builder/apps/{id}/settings`／`DELETE /apps/{id}`／`transfer-ownership`／新增協作者仍 404** | 這四條是**擁有者層**（只有建立者與 `system.admin`），協作者也回 404。看 `is_owner`；要改白名單請建立者操作或 `transfer-ownership` → `member-admin.md` §3.7 |
| Builder 開起來是唯讀、沒有設定／協作者／轉移入口 | 前端依 `GET /builder/apps/{id}` 的 `is_manager`／`is_owner` 切換：`is_manager:false` ＝非管理者唯讀；`is_owner:false` ＝協作者（能改碼，沒有擁有者入口）→ `platform-behaviors.md` §6.2 |
| 建表 403 | 帳號缺 `datacenter.schema_write`（也非 `system.admin`），改輸出建表規格引導用戶到資料中心 UI 自建；**刪表／刪欄另限 `system.admin`**（建改與刪除是兩段權限）→ `data-center.md` §2 |
| **建出來的表名是 `tbl` / `tbl_2`，欄位是 `col`、`col_2`** | `display_name` 填了純中文。實體名是 NFKD 折疊後丟掉非 ASCII 生成的，中文折疊後是空字串→落到 `tbl`/`col` 保底名。**還沒資料就當場刪掉重建**（上游用兩步命名法）；已有資料要走重建式遷移 → `dev-rules.md` 規則 18.5、`data-center.md` §1、§11 |
| **想把已建好的表／欄位實體名改掉** | 沒有這條路——`PATCH /tables/{key}` 只收顯示名等五項，改欄 payload 是 `extra="forbid"`，帶 `physical_name` 直接 422。唯一做法是重建式改名（建新表→搬資料→改引用→驗收→刪舊表），**要先出計畫書給用戶同意**；只有部分欄位不合規則加新欄→搬值→刪舊欄，不用動表 → `data-center.md` §11 |
| **重建式改名後圖片全壞了（404／403）** | image 欄位的 storage key 內嵌**舊表實體名**，取 URL 端點會驗「key 裡的表是本租戶現存的表」——舊表一刪就取不到。key 不可直接複製：舊表還在時逐張下載→重傳到新表→寫新 key → `data-center.md` §11.5 第 4 步 |
| 建表／加欄 409 | 撞配額（`table_quota_exceeded` / `field_quota_exceeded`，數值見 `data-center.md` §4）或實體名撞名；「**與平台保留表名衝突**」= 撞到平台地板表名（users/tenants/api_keys…），沒有補救管道，換個實體名（⚠️ 2026-09-01 實測此檢查 prod 尚未生效——沒被擋≠可以用，一律自律避開）→ `data-center.md` §1 |
| 文件宣稱的端點回 404／回應缺欄位 | 先懷疑**部署落差**——prod 跑**最新的 `v*` tag**（2026-09-30 核：v1.15.4）、main 先上 UAT，prod 可能落後 main 數天到一週，文件依 main 寫的端點 prod 可能還沒有。判準是**直接打那條路徑**：FastAPI 預設 404 `{"detail":"Not Found"}`＝這個環境沒有這個 method＋path；405 或 401／403＝路由在，問題在別處（422、業務 404 可能來自相鄰的 `/{id}` 路由，不能當證據）。平台已不供應 `openapi.json`，別再拿它判斷。歷史紀錄見 `hosted-apps.md` 檔頭與 `data-center.md` §9 |
| 刪表／刪欄被擋 | 兩段式刪除：先取 `/impact`，確認值必須是**實體名**不是顯示名 |
| **Hosted App rollout 卡「ksvc ready 逾時」，runtime-logs 卻顯示已 Ready** | 框架綁到 pod 名稱、不綁 loopback（`HOSTNAME` 被 k8s 設成 pod 名）。看 runtime-logs 的 `Local:` 是否印 pod 名稱；Dockerfile 加 `ENV HOSTNAME=0.0.0.0`。平台訊息「未聽 PORT」是錯方向；症狀時好時壞 → `hosted-apps.md` §2 |
| **Hosted App 建置 failed、日誌全空、「builder 未留下 termination message」** | 先**原樣重送一次**（偶發型）；再失敗往建置記憶體查：限制建置 worker 數、`--max-old-space-size` 設包絡 60–65%（設太高反而無日誌 OOM）→ `hosted-apps.md` §8 |
| Hosted App 剛部署的改動「沒生效」／新端點 404 | 先確認上一次 rollout 有沒有成功——失敗時對外仍是舊 revision，平台不顯示服務中的版本。回應加 version marker 再判斷 → `hosted-apps.md` §3.2 |
| Hosted App 改了 env 容器讀不到 | 傳播需數分鐘（實測 1–6 分鐘），`apply_state` 不反映容器狀態。等，不要重建；用「移除變數」測最乾淨 → `hosted-apps.md` §4 |
| Hosted App 登入後每個操作都 401／OAuth 導去 `https://0.0.0.0:8080` | 原系統 env 沒帶過來（session 密鑰、對外網址、第三方 key）。逐顆補進 runtime-settings → `hosted-apps.md` §4 遷入 env 清單 |
| Hosted App 容器內打 `/api/v1/data-center/...` 回 401 `Invalid authentication token` | 少了 `/open` 前綴，不是憑證問題 → `hosted-apps.md` §5 |
| **internal Hosted App 讀不到「現在是誰在用」／不知道登入者的角色** | 身分在**伺服端 request header**：proxy 注入 `X-Aigo-User-Id`／`-Tenant-Id`／`-App-Id`／`-Population`（prod v1.15.4 起；client 自帶的同名 header 會被剝）。角色／權限用 `AIGO_API_TOKEN` 打 `GET /api/v1/open/members/{user_id}/context`（404「成員不存在」＝不在 app 受眾內）。**不要**打 `/auth/me`／`/members*`（app 身分一律 401）或 `/open/proxy` 的 `users`／`roles`（403）。仍收不到 header → 確認 app 是 `internal`、請求經平台 proxy、是在伺服端讀（瀏覽器 JS 看不到）；Hosted `public` 沒有注入身分 → `hosted-apps.md` §6、`member-admin.md` §6 |
| `/open/proxy/{table}` 403「App 未被授權存取表」 | 「App」指隨附整合。`POST /api/v1/refs/apps/{整合 id}` 加引用（登入 session），立即生效 → `hosted-apps.md` §5 |
| `/open/*` 403 且 body 帶 `reason`／`rule_id`，引用明明加了 | 租戶「資料存取規則」擋的：app 身分沒有 user，`restrict` 規則一用 `$user.*` 就整列判 deny。App 身分沒有角色，指定角色的規則對它不生效——請租戶把用 `$user.*` 的規則改成只對特定角色下（`subject_role_ids` 不留空）；app 端無解 → `hosted-apps.md` §5、dev-guide §27 |
| 預設表 proxy query 帶了 `where` 卻回整表 | `where`／`filter`／`conditions` 被**靜默忽略**，只有 `filters:[{column,op,value}]` 生效 → `platform-behaviors.md` §1.5 |
| 自建表 records `filters` 回 422「不支援的運算子」 | 運算子依欄位型別：json 以外共通 `eq/ne/in/not_in/is_null`；text 另有 `contains`；number／date／datetime 另有 `gt/gte/lt/lte`；json 只有 `is_null`（prod v1.15.4）。沒有 OR、沒有 `is_not_null`；`in`／`not_in` 的 value 要陣列 → `platform-behaviors.md` §1.5 |
| 自建表 records POST 回 422 `not_null_violation` 但欄位明明有給 | body 沒包 `{"data": {...}}`，整包被忽略後報第一個必填欄位 → `data-center.md` §7 |
| 建自建表 relation 回 422「無法解析 target_erp_key」 | 預設表目標只有部分可解析，無法事先查。改 `text` 存 UUID，唯一性用 `legacy_id`(unique) 承載 → `data-center.md` §3 |
| 自建表 `select` 欄位建欄 422 `Input should be a valid string` | `options` 必須是**純字串陣列**，不收 `{label,value}` → `data-center.md` §3 |
| **模組 REST 分頁抓不齊／筆數與 `total` 對不上**（資料操作線） | 分頁參數**分兩派**：`client`／`sale`／`hr`／`stock`／`purchase` 用 `skip`＋`limit`，`crm` 用 `page`＋`page_size`；單頁上限多為 500（`client` 未設上限、預設 100）。不要手刻翻頁，用 `aigo_data.py call --all` 依回應自動判形狀（判錯加 `--paging`） → `data-operations.md` §4 |
| 匯出 `/download` 回 409「匯出尚未完成」 | 匯出是**非同步任務**（`queued` → `completed`，實測數十秒）。先輪詢任務狀態再下載，不是壞了 → `data-operations.md` §5 |
| 匯出送自建表回 failed（`custom object not in tenant`／`badly formed hexadecimal UUID string`） | `source_type: custom_table` 指的是**舊 CustomObject**，**資料中心自建表不在匯出範圍**（白名單只有 6 張預設表）。整表取出改用 `call GET /api/v1/data-center/tables/{key}/records --all` → `data-operations.md` §5 |
| `aigo_data.py perm-check` 回 ✅ 卻仍 403 | perm-check 是**推估不是權威**，少數端點另有細權限（`hr.leave_manage`、`accounting.post`）。403 就停、請管理員授權，**不要換路徑繞** → `data-operations.md` §6、`pre-report-self-grill.md` Q3.7 |
| Git Bash 下路徑參數變成 `C:/Program Files/Git/api/v1/...` | MSYS 路徑轉換，不是腳本壞了。`aigo_data.py` 會自動剝除，也接受省略前綴（`call GET client`）；根治在指令前加 `MSYS_NO_PATHCONV=1` 或改用 PowerShell → `data-operations.md` §4 |
| 預設表寫入回 500 `CheckViolationError` | 欄位值不在 CHECK 值域內，columns 端點不回值域。查 `custom-app-dev-guide.md` §20.2 的值域表或 Meta API |
| webhook 端點 404 | manifest 缺 `"webhook": true`，或**改完沒 republish** |
| webhook 驗簽失敗 | 用了重新序列化的 body；必須用 `ctx.params["body"]` 原字串 |
| 同一事件處理兩次 | 第三方登記了新舊兩條 URL，或 action 沒做冪等 |
| 建排程 400 | 撞 tier 限制 → 數值見 `event-triggers.md` §2.4；或 app 還是草稿 |
| 排程建了不跑 | `nextcall` 計算中（正常，稍候）／app 未發布／已被自動暫停 |
| 排程突然停了 | 看 `paused_reason`：403×2、error×10、或降檔 tier 違規 |
| 排程 action 逾時 | 超過上限要切批次；**webhook 的上限比 cron 短**，見 `event-triggers.md` §1.6／§2.6 |
| 工時／天數算出來多 8 小時 | 原生 TIMESTAMP 是 offset-naive 的 UTC，JS 會當成本地時間 → 解析前補 `Z`，見 `platform-behaviors.md` §8 |
| 顯示的時間比牆上時間早 8 小時 | 直接切字串顯示了 UTC 值 → 一律走本地時區的格式化函式 |
| 日期比對整批對不上／少一天 | 用了 `toISOString().slice(0,10)`（UTC 日期）→ 改用本地日期 |
| 負偏移時區下 DATE 欄位顯示早一天 | `toTime()` 對 DATE-only 值補 `T00:00:00Z`，只在 UTC+0 以東安全。DATE-only 欄位改用字串比對／顯示，別轉時間戳 → `platform-behaviors.md` §8 |
| 新增回 500 `NotNullViolationError` | columns API 不回 nullable，必填欄位清單見 `platform-behaviors.md` §9 |
| `'str' object has no attribute 'hour'` | TIME 欄位不收純時間字串，要送完整 ISO datetime |
| `window.__CURRENT_USER__` 是 undefined | 這個全域**任何模式都不存在**（不是 internal 才沒有）。要身分改解 `__APP_TOKEN__` 的 JWT payload；要權限用 `__USER_PERMISSIONS__` → `platform-behaviors.md` §10 |
| `__IS_AUTHENTICATED__` 讀到 undefined／恆為 false | 它只在**匿名渲染**注入且恆為 `false`，不能拿來判斷「是否已登入」→ `platform-behaviors.md` §10.1 |
| 扣帳成功但單據還是「未扣帳」 | `stock_pickings.state` 不會變，只有 `date_done` 會寫；冪等要看 `stock_moves.state` → `platform-behaviors.md` §4.3 |
| validate 後庫存沒動、也不報錯 | 該單沒有 `stock_moves` 明細；明細是 seed 表 App 寫不了，要先在平台模組介面補。UI 應在明細為空時停用按鈕 → `platform-behaviors.md` §4.3 |
| 身分欄位被填成別人的 id | 前端從 token 解出的 `sub` 可被竄改。Server Action 一律用 `ctx.user_id` 覆蓋前端送來的值 → `platform-behaviors.md` §10.3 |
| **前端 `db.update()` 回 405** | 舊版注入的 `src/db.ts` 送 `PUT`，資料代理只收 `PATCH`（2026-09-01 修 SDK 模板）。換成最新模板或直接 fetch 用 `PATCH`；不是權限問題 → SKILL.md 規則 12 |
| **呼叫 action 回 409 `error: "App 尚未發布"`（`retryable: false`）** | app 從未發布過（`status: draft`、`published_at` 空、無 `published_vfs`），runner 連不到時後端直接分流成 409（2026-09-10 #1581 起）。sync／compile 都不會讓 action 上線，**重試一萬次都不會好，先 publish**（自審 Q4.1 那一問前移到這裡） |
| **呼叫 action 回 409 `error: "App 部署中"`（`retry_after: 15`，header `Retry-After: 15`）** | **首次發布**後 90 秒內 runner 還在冷啟動（只有發布歷史確認是第一次 publish 才降級成 409；之後的 publish 不重開這個窗口）。等 15 秒再試一兩次；實測約兩分鐘內同一 action 會跑通 |
| **呼叫 action 回 503「app runner 暫時不可用」（body 帶 `retry_after: 30`）** | 上面兩個 409 分支都不成立時才是 503＝per-app runner 真的連不到。**依序排除，重試放最後**：① **body 帶 `quota_hint`**——租戶運算配額吃緊、pod 建不出來（2026-09-03 起 backend 會把配額說明接在 `detail` 後並帶頂層 `quota_hint`），**不是 code 問題**：轉告用戶、引導到「運算資源」頁或找管理員 ② 非首次 publish 後立刻打也可能撞到冷啟動（不會降級成 409）；等 `Retry-After` 再試一兩次 ③ 前兩項都排除才是平台不穩，依 `Retry-After` 退避重試；連續十分鐘以上再走回報。另：`error: "App runner 拒絕此次呼叫"`＋`retryable: false` 是 runner 回 401／403（驗簽失敗），不會自己好，直接回報 |
| **資料層 403、body 帶 `reason`（`policy_denied`／`hidden_column_write`／`policy_invalid`／`runner_unavailable`／`app_data_access_suspended`）＋`rule_id`** | 租戶「資料存取規則」（Auth gate）擋的，**app 端改 code 無解**——把 `rule_id` 轉給租戶管理員到 Builder「資料存取規則」分頁看；`hidden_column_write`＝payload 碰到被遮蔽欄位；prod 自 v1.16.0 起已在執法 → `custom-app-dev-guide.md` §27 |
| 使用者開 app 看到整頁「資料存取暫停」 | 管理員對這支 app 按了「封鎖資料存取」（萬用 deny 規則），平台 host 直接接管畫面。找租戶管理員解除，app 沒壞 → dev-guide §27.2 |
| 清單少了欄位／少了列，API 回 200 | 命中 `restrict` 規則：`where` 併進查詢、`hide` 欄位從回應消失——**預期行為**。hide 欄位寫進 `filters`／search 回 400「未授權的篩選欄位」（與欄位不存在同形）、寫進 `order_by` 被靜默略過——都不是 403，別往權限查 → dev-guide §27.2 |
| **已發布 app 閒置一陣子後第一次呼叫 action 很慢／逾時，之後就正常** | runner scale-to-zero 冷啟動，不是 action 壞，**也不是開常駐的理由**——照 dev-guide §28.1 決策閘：先確認有沒有真的場景在等（現場櫃檯／掃碼／來電查詢／客戶在線上），沒有就維持關；有才問 owner 實際容忍秒數，容忍不了且為付費租戶才 `PATCH /api/v1/builder/apps/{id}/runtime-settings {"always_on": true}`（`builder.publish`）或在 Builder App 設定「執行模式」切常駐，並寫下理由與退場條件；免費 403 `ALWAYS_ON_REQUIRES_PAID_PLAN`、未發布 422、綁通訊渠道的 app 本來就常駐（`locked_reason: messaging_trigger`）→ `custom-app-dev-guide.md` §28／§28.1 |
| 排程 action 在 120 秒被切、回 `status: "timeout"` | runner 內層 ceiling 最高 120000（2026-09-07 起），cron 的 280 秒只是 dispatcher 外層；切批次到 120 秒內 → `event-triggers.md` §2.6。**30 秒**就被切且 manifest 設更大＝該 app 在 v1.13.0 前發布、還沒 republish（#1518） |
| **pub/ API 或 external app 終端使用者拿 404「App 不存在」，開發者自己預覽正常** | 匿名對外服務**未經平台核可**（開旗標≠核可；核可前刻意與不存在同形，app 使用者 token 也擋）。查 app 的 `anonymous_access_requested_at`／`approved_at`，未申請就 `POST /apps/{id}/anonymous-access-request`，已申請請用戶找平台 → `custom-app-dev-guide.md` §15.1 |
| 分享的 `/runtime/{slug}?…#/page` 深連結登入後落回首頁 | 已修（`?next=` 承載 search+hash，prod v1.13.0 起）；不要在 app 內自己補 localStorage 復原；仍發生就回報平台 → `platform-behaviors.md` §6.2 |
| 用戶回報「找不到此應用」 | 訊息依身分分三層：匿名／token 失效＝通用訊息（刻意不區分未發布與不存在）；已登入同租戶＝「尚未發布」；已登入查不到＝網址錯或跨租戶。先問**登入了沒、同租戶嗎**再定方向 → `platform-behaviors.md` §6.2 |
| **同一段 SDK 程式碼在 internal 通、搬到 external app 就 401／403** | 端點前綴硬編了：external 執行期走 `/api/v1/ext/*`（憑證是 `custom-app-auth` 發的使用者 token），internal 走 `/data-center`／`/proxy/{app_id}`／`/actions/apps/{app_id}`（app-scoped JWT）。平台 JWT／app-scoped token 打 `/ext/*` 回 401「無效或已過期的 Token」、external token 打 internal 端點回 401「Invalid authentication token」（實打）。用 SDK 的 `__IS_EXTERNAL__` 自動分流，不要自己拼 → `custom-app-dev-guide.md` §6.0／§29 |
| **給用戶的 app 連結打開是 404／空殼** | 先對照 `platform-behaviors.md` §6.2 的形狀表：① external 用了 `url_name` 或使用者輸入的 `subdomain`（落庫值是 `{租戶前綴}-{輸入}`）② internal 漏了 `/runtime/`③ 開了 `version-test` 卻沒登入（internal）／沒帶 `?preview_token=`（external）④ external 的 action 只讀已發布版，草稿測不到 action。不是「app 沒發布」就別往發布查 → `platform-behaviors.md` §6.2 |
| 前端 toast「輸入內容格式不正確，請檢查後重試」 | 平台前端把 422 的 pydantic 陣列收斂成通用提示（2026-09 起；只有 backend validator 自寫的 `value_error` 訊息原樣顯示）。**API 回應的 `detail` 仍是完整的**——開 network 看 response，別叫用戶重填 |
| Storage `413`／`403「無權存取此路徑」`／`list` 對不到剛傳的檔 | 413 有兩個來源（單檔 100 MB；整包依入口：`POST /api/v1/storage/upload` 103 MiB、`/ext/storage/upload` 與 `/open/storage/upload` 109 MiB）；403 是路徑逃出 app 前綴（含 `..`，2026-09-02 起）；`list` 非遞迴且 `folder` 要與上傳時同一個 → `custom-app-dev-guide.md` §12 坑表 |
| Hosted App `PUT /runtime-settings` 回 422 `RESOURCE_LIMIT_EXCEEDS_MACHINE`／403 `RESOURCES_REQUIRE_DEDICATED_NODES` | per-app 執行上限超過租戶機型單台可用量（body `hint_instance_type` 是最小裝得下的規格）／共用池租戶不能設 `resources`。租戶到「運算資源」頁換規格或開專屬機器，app 端無解 → `hosted-apps.md` §4.1 |
| Hosted App rollout 失敗 `exec /usr/bin/caddy: operation not permitted` | 執行檔帶 file capability、容器 `drop ALL`。只需 `NET_BIND_SERVICE` 的（caddy／nginx-unprivileged）平台已恆補（UAT 09-05、prod v1.13.0）；仍撞到＝該二進位要別的 cap，換掉它 → `hosted-apps.md` §2 |
| 平台 AI（`AI_SDK`／`ctx.ai`／`/open/ai-hub`）回 403 `dedicated_compute_required`／503 `tenant_compute_not_ready`／503 `ai_not_provisioned`／429 `quota_exceeded`／429 `request_exceeds_remaining_quota`／502 `ai_inference_indeterminate` | 依序是：租戶不是付費專屬池（重送無效，改自帶金鑰）／executor 還沒就緒（照 `Retry-After` 重送）／租戶沒有 AI 金鑰（找平台）／本期 AI Credit 用完／這次預估超過剩餘額度（調小 `max_tokens` 或縮短輸入）／推論可能已跑完且已扣錢（**不要自動重送**）。`/models` 列得出模型不代表能呼叫 → `ai-hub.md` §2、§10 |
| 平台 AI 回 422 `ai_upstream_rejected_request`／502 `ai_upstream_unavailable`／200 但內容空／串流整段最後才出現／Action 檔案工作 `ai_job_not_started` | 依序是：上游拒收（`upstream_status` 404＝模型已下架，換模型；400 看訊息：`models` 超過 3 個、輸入超過 context、PDF 超過約 5 MiB 等）／上游限流或逾時（有上限地退避重送）／推理型模型把 `max_tokens` 全用在推理（加大）／預設模型與部分推理模型不逐字串流（換模型）／平台端 job 沒開跑（2026-11-24／25 在測試租戶上三支 app 共 11 次都失敗、原因在平台端；讀檔先改走前端 `AI_SDK` 或 Hosted `/open`）→ `ai-hub.md` §6、§8、§9、§10 |
| Hosted App 建 app 回 429 `hosted_app_quota_exceeded` 說 app 數超額 | 租戶 app 數配額已於 v1.13.0 移除（只剩建置時限那條 429）；仍看到 app 數超額訊息就回報平台 → `hosted-apps.md` §10 |
| Hosted App 記錄頁「先前啟動」標「閒置停止」但用戶說 app 當掉 | `idle` 是**推定**（排除法），節點汰換也會被標成閒置；只有 `crash`（`container_restarted[:oom_killed]`）是有證據的異常。看 `reason_evidence`，別拿 idle 當「沒問題」 → `hosted-apps.md` §8 |

---

## 查不到怎麼辦

1. 對照 `references/data-center.md` §7 / `references/event-triggers.md` §3 的分項速查；
   不開發 app、直接讀寫資料的情境 → `references/data-operations.md`（§3.5 寫入閘門、§7 出口）
2. 狀態碼語義：**403**＝權限（看是結構操作的 `datacenter.schema_write`／`system.admin`，還是記錄的 `builder.access`）；
   **409**＝配額或衝突；**422**＝輸入不合法（欄位／型別／查詢契約）；
   **400**＝業務規則拒絕（tier 超限、草稿 app 建排程、暫停排程 run-now）
3. 仍無解 → **自動**啟動 `pre-report-self-grill.md` 六輪自審（不必用戶要求、不先問要不要查），
   確認是平台問題後**主動給摘要、問用戶要不要提交回報**，同意才送（SKILL.md「問題回報」五步）；
   判定不是平台問題就跟用戶說結論。**不要反覆重試**
4. **懷疑「平台全域故障」之前，先做乾淨對照**：同一個瀏覽器 profile 連開多支 app 交叉比對時，
   快取分區污染會讓「沒動過的 app」也呈現同樣的白畫面，強化全平台壞掉的錯覺。
   可信的對照只有兩種——無痕視窗／新 profile 開同一支 app，或新建一支 hello-world app。
   對照結果乾淨才可能是平台問題；否則回頭查自己的 bundle（上表白畫面列）。
   2026-09-03 曾因此誤發兩張平台事故單

# 開發硬規則（Phase 3 規則 18–38 的完整版）

> `SKILL.md` Phase 3「核心規則」的規則 18 起在此展開。規則 1–17 是一行講完的，留在 SKILL.md。
> **規則 18–34 每條都是 ★ 強制或會靜默出錯的**——動手前逐條核，不要憑印象。
> 規則 35、36 是介面設計的**預設原則**：沒有其他指示時照做，用戶另有要求時照用戶。
> 規則 37 分兩段：(a) 共用的資料與定義是 ★ 強制，(b) 功能相近的 app 要不要對齊是預設原則。
> 規則 38 是前端寫入後更新畫面的**預設原則**：沒有其他指示時照做，用戶另有要求時照用戶。

## 目錄

- 規則 18：資料承載體：雙軌分流
- 規則 18.5：自建表命名規範：實體名一律英文
- 規則 19：app_domain 標籤規範
- 規則 20：Webhook / 排程 action 必須冪等
- 規則 21：Webhook 宣告只在發布後生效
- 規則 22：排程的四個硬限制
- 規則 23：角色／權限沿用平台，不要自建一套
- 規則 24：預設表寫入可能被簽核攔截
- 規則 25：表沒有 `tenant_id` 不等於沒保護
- 規則 26：`offset` 分頁一律帶唯一鍵排序
- 規則 27：`ctx.erp.validate_picking` 的冪等要看明細，不能看單據 state
- 規則 28：原生 TIMESTAMP／DATE 是 offset-naive 的 UTC，解析前必須補 `Z`
- 規則 29：所有 API 一律走租戶空間 `https://[tenant].ai-go.app/*`
- 規則 30：資料畫面要做完四態（載入中／有資料／空資料／錯誤），送出中要鎖按鈕；啟動先渲染 skeleton
- 規則 31：Internal app 前端禁止直呼自建表 SDK
- 規則 32：資料庫只放平台表或租戶的專屬資料庫；不得以 Hosted App 承載資料庫或 storage
- 規則 33：每支要上正式的 app 都要有一個「UAT 結論」
- 規則 34：沿用 AI GO 登入、同時保留自家認證後端的 app，必須做「即時撤權」
- 規則 35：介面文字預設從簡：不加多餘的副標與說明文字，讓介面自己說話
- 規則 36：介面預設不用 emoji：圖示用圖示元件，狀態用文字加顏色
- 規則 37：改一個 app 的行為，要檢查同租戶的其他 app：共用的資料與定義不能只改一半；功能相近的 app 問一次要不要對齊
- 規則 38：寫入一筆之後不要整頁重抓：就地更新那一筆，或只重抓會變的表；真的要整份重抓也在背景做，不切回整頁「載入中」

---

18. **資料承載體：雙軌分流**（★ 強制）

    資料存在哪裡，依**資料的性質**決定，不是依「哪個比較方便」：

    | 資料性質 | 走哪一軌 | 理由 |
    |---------|---------|------|
    | **平台有同語意的實體**（案件追蹤、往來對象、專案、交付物、待辦…——先用業務語言查 `references/default-table-lookup.md` §2） | **Data Reference**（原生欄位優先） | 與平台功能共用同一份資料；舉證責任在「為什麼不用預設表」 |
    | 預設表缺欄位，且 **app 執行期要讀寫它** | 預設表的 `custom_data` JSONB，或整個實體改走**自建表** | ★ **延伸欄位在 app 內取不到值**（action 打 EAV 端點 401、前端要 `builder.access`）——`data-center.md` §10 通道表 |
    | 預設表缺「租戶級正式欄位」，且**只在資料中心 UI 維護、app 不讀** | Data Reference 的**延伸欄位**（EAV） | 有型別、全租戶可見；讀寫走獨立端點（`data-center.md` §10） |
    | 平台**沒有**同語意實體（查過查表與 Meta API 仍無：領域專屬紀錄、公開爬蟲資料…） | **自建表** | 租戶級真實資料表，跨 app 共用 |
    | app 私有標記（`app_domain`）、臨時、鬆散、不值得定義欄位 | 預設表的 `custom_data` JSONB | 免定義成本 |

    回答「這個欄位／這份資料放哪」時，各軌的適用條件都講一句，並說本案為什麼不選其他軌——只講選中的那軌，用戶下次遇到別的欄位又不會判。各軌條件：原生欄位語意對得上就用原生欄位；app 執行期要讀寫 → `custom_data`，或整個實體改走自建表；延伸欄位只給 app 不讀、管理者在資料中心維護的欄位；平台沒有同語意實體才自建表。

    完整決策樹（表級 → 欄位級，直接開發與遷入同一棵）見
    `references/custom-app-dev-guide.md` **§19（SSOT）**——與本表出入時以 §19 為準。

    - ★ **不是資料層的東西（強制）**：runner 本機檔案（action 用 `open()` 寫 `.json`／sqlite／
      pickle 當輕量 db）、程序內全域變數、前端 `localStorage`／IndexedDB
      **都不能承載業務資料或 app 狀態**，一律落上表的三軌之一。
      runner **不擋** `open()`——語言級沙箱已整個拆掉，`/tmp` 可寫、連續呼叫讀得回前一次的檔
      （2026-09-13 測試租戶實打）——但檔案只活在 pod 的 `emptyDir`：已發布 runner 縮到零即清空，
      每次 publish 換新 revision 也清空。**試跑跑在租戶共用的 dev-runner，開發期永遠測不出來**，
      上線後才「打開是舊數字」。要「不能消失」＝自建表；要「跨請求快取」＝不做、每次重算。
      機制、實測與症狀對照見 `references/custom-app-dev-guide.md` §19「禁止項」。
    - **自建表不是「最後手段」，也不是遷入的預設答案**——它是租戶級的真實 Postgres 表（200 張配額，付費檔），
      該用就用；但遷入的表語意落在 CRM、專案、銷售採購、HR、會計時**預設引用預設表**，
      只有平台真的沒有對應實體才自建。每張自建表都要附「已對照 <預設表>／不採用理由」
      （Phase 1.5 第 3 項的資料承載表；issue #53：跳過對照的計畫把 13 張表做成 40 張）
    - **既有表欄位不夠 ≠ 換軌或塞 json**：自建表可直接**加實體欄位**
      （`data-center.md` §7）；預設表本體不可改，擴充點有兩個——
      **app 要讀寫的欄位一律 `custom_data`（或整個實體改走自建表）**，
      **延伸欄位**（EAV，`data-center.md` §10）只給「app 不讀、管理者在資料中心 UI 維護」的
      租戶級正式欄位。選型第一問是「app 要不要讀它」，不是「要不要型別」（issue #71）。
    - **判「平台有沒有這個欄位」只認引用面 `GET /refs/tables/{t}/columns`**——
      Meta 面的 `fields` 是 Workspace 用的策展白名單，比實體表少欄是常態
      （`hr_employees`：20 vs 42）；依 Meta 面判會誤以為欄位不存在（issue #70、查表 §0）。
    - **建表前必須先 `GET /api/v1/data-center/tables` 盤點**（Phase 0 步驟 6）。
      語意相同的表已存在就重用，不要新建——自建表跨 app 共用，重複建表 = 資料分裂。
    - 建表需 `datacenter.schema_write`（`system.admin` 直通）。收到 **403 不重試、不繞路**：輸出可照抄的建表規格，
      引導用戶到資料中心 UI 自建，建完 `GET` 驗收再繼續。
    - **建好或重用的自建表，app 要讀寫前先登記資料引用**（`POST /api/v1/refs/apps/{app_id}`）；
      REST 與資料中心 UI 建表都不會自動登記（Builder AI 建表、套用模板才會），沒登記 `ctx.db` 回「自建表不存在」（`data-center.md` §7）。
      **`dc_` 開頭的表（資料中心目錄表）一律不登記**——平台收，但登記後 app 使用者能繞過權限改刪延伸欄位定義（`data-center.md` §10）。
      （`aigo_data_center.py` 會把 403 拋成 `PermissionDenied`；`needs == "system.admin"`
      才走建表降級，用 `format_create_spec()` 產出規格表。`needs == "builder.access"`
      是帳號沒有資料中心存取權，該請用戶開權限，不是叫他去建表）
    - `data.json` / `POST /api/v1/data/objects/batch` 是**已退場的 CustomObject**，
      不是自建表。結構端點 2026-09-11 起已 **410 Gone**，記錄端點暫留（轉接資料中心）；
      存量 app 可留，新需求一律不用。
    - 詳見 `references/data-center.md`

18.5. **自建表命名規範：實體名一律英文**（★ 強制；新建與接手都適用）

    實體名（physical name）**建立後永不可變、平台沒有改名 API**，而它是系統從顯示名生成的：
    NFKD 折疊 → 丟掉非 ASCII。**純中文顯示名折疊後是空字串**，實體名於是變成
    `tbl`／`tbl_2`／`col`／`col_2`／`ext_2` 這種保底名，往後所有 code 都得寫
    `queryTable('tbl_3', { filters: [{ field: 'col_7', … }] })`，而且**永遠改不回來**。

    | 對象 | 規範 |
    |---|---|
    | 表實體名 | `biz_<英文實體複數>`，snake_case（`biz_customers`、`biz_patent_cases`） |
    | 欄位實體名 | 英文 snake_case，不加前綴；關聯欄用 `<單數實體>_id` |
    | 延伸欄位實體名 | 同欄位規範 |
    | 顯示名 | 中文照舊，隨時可 `PATCH` 改 |

    - **`biz_` 前綴的三個作用**：與預設表的功能區前綴（`crm_`／`sale_`／`hr_`／`account_`…）
      一眼分得開；**完全避開保留名 409**（保留母體 = SQL 保留字 ∪ 預設表名 ∪ 平台地板表名 76 張，
      沒有一個以 `biz_` 開頭）；不佔用平台自己在用的 `dc_`／`app_`。
    - **兩步命名法（唯一做法）**：`POST /tables` 的 `display_name` 先填**英文實體名**
      → 拿到正確 `physical_name` → 再 `PATCH` 把表與各欄的 `display_name` 改成中文。
      **兩步要在同一次交付內做完**，不要只做第一步就收工。
    - **建完必驗**：`GET /tables` 看 `physical_name` 是不是預期值。拿到 `tbl` / `col_N`
      = 填錯了，**當場刪掉重建**——此時沒資料，成本最低；有資料之後就得走
      `data-center.md` §11 的重建式遷移（建新表→搬資料→改引用→刪舊表，五步不可逆）。
    - **403 降級、引導用戶到資料中心 UI 自建時**，規格表要附一句
      「表名欄請照填 `<英文實體名>`，建好後由我把顯示名改成中文」——
      UI 建表框的 placeholder 就寫「例如：客訴紀錄」，不講清楚用戶一定填中文。
    - **用戶堅持「表名要中文」時**：說明顯示名確實是中文、實體名是資料庫識別字，
      只有開發者在 code 與 API 看得到。不要因此退回中文顯示名建表。
    - **接手既有租戶**：Phase 0 步驟 6 掃 `physical_name`，不合規的**分級**處置
      （`data-center.md` §11.1）——P0 保底名出計畫書、用戶同意後走重建式改名；
      **P2（只是少 `biz_` 前綴但名字可讀）預設不動**，重建一張有資料的表，
      風險遠大於命名一致的收益。**未經用戶書面同意不得動既有表**。
    - 詳見 `references/data-center.md` §1（命名規範與生成規則）、§11（重建式改名）

19. **app_domain 標籤規範**（★ 強制，但**只限 Data Reference 那一軌**）
    - **適用範圍**：只有寫入預設表（Data Reference）的資料需要 `app_domain`。
      **自建表不需要也不應該帶 `app_domain`**——自建表沒有 `custom_data` 欄位，
      而且「跨 app 共用」正是它的設計目的，用標籤隔離是反模式。
    - 所有寫入預設表的資料，都必須在 `custom_data` JSONB 中包含 `app_domain` 欄位
    - `app_domain` 值記錄在 `.aigo/config.json` 中，在 Phase 1.5 決定
    - 格式：snake_case，如 `patent_os`、`crm_leads`、`inventory_mgr`
    - 寫入範例：
      ```typescript
      const newRecord = {
        name: "案件名稱",
        custom_data: {
          app_domain: "patent_os",  // ★ 必須標記
          case_no: "IP-001",
          status: "進行中"
        }
      };
      ```
    - 讀取時應過濾本 App 的資料：
      ```typescript
      const records = allRecords.filter(
        r => r.custom_data?.app_domain === "patent_os"
      );
      ```
20. **Webhook / 排程 action 必須冪等**（★ 強制）
    - 平台保證 **at-least-once**：事件至少執行一次，**可能重複執行**
      （dispatcher 硬死、invoke 超時、DLQ redrive、滾動更新窗口都會產生重複）
    - 有寫入副作用的 action（建單、扣款、發信）**沒有去重就是重複扣款等級的 bug**
    - 去重 key 優先用事件本身的業務 id，其次用 `ctx.params["delivery_id"]`
    - 詳見 `references/event-triggers.md` §0
21. **Webhook 宣告只在發布後生效**
    - `actions/manifest.json` 加 `"webhook": true` 後**必須 republish**，草稿不影響線上端點
    - `ctx.params["body"]` 是**原始字串**要自己 `json.loads`；驗簽必須用這個原字串，
      不可用重新序列化的結果
    - **`headers` 不可信**——webhook 是無認證公開入口，授權只能靠簽章驗證
    - 同一事件源**不可同時登記新舊兩條 URL**（會執行兩次）
22. **排程的四個硬限制**
    - **有執行時間上限**，超過必逾時 → 長任務要自己切批次。
      ⚠️ **webhook 與 cron 的上限不同**，別互相套用（`event-triggers.md` §1.6／§2.6）
    - **最小間隔與條數依付費檔分層**，超限回 400（`event-triggers.md` §2.4）
    - **重疊會被跳過**（`skipped` 是預期常態不是錯誤）
    - **自動暫停後不會自動恢復**——⚠️ republish 之後要提醒用戶檢查
      Builder 該 App「排程」分頁的排程狀態（`GET /builder/apps/{app_id}/crons`；`event-triggers.md` §2.8）。
      排程的建立與權限走 App 開發面（`builder.app_cron_manage`），不要把開發者導去 `/dashboard/settings/app-crons`
      （那個入口只有 `system.admin`／`settings.write` 看得到；`event-triggers.md` §2.1）
23. **角色／權限沿用平台，不要自建一套**（★ 強制）
    - Internal app 前端用 `src/user.ts`（`hasPermission` / `hasAnyPermission` /
      `isAdmin` / `getRoles`），資料是 Runtime 注入的登入者權限快照，
      **禁止自己打 `/api/v1/auth/me`**，也不要在 app 內另建角色表
    - ⚠️ **`src/user.ts` 要在 Builder 後台開過「開發」分頁才會進 VFS**，
      純走 API 建立的 app 直接 import 會編譯失敗——改直接讀 `__USER_PERMISSIONS__` 全域
      （`platform-behaviors.md` §10.2）。快照只給「能做什麼」，
      「是誰」要解 `__APP_TOKEN__` 的 JWT（§10.3）；`__CURRENT_USER__` 不存在
    - **前端解出的身分不可信**：寫入 `user_id` 這類身分欄位時，
      一律在 action 內用 `ctx.user_id` 覆蓋前端送來的值
    - **判斷授權用 permission 標籤（`模組.動作`）不要用角色名稱**——角色可被租戶改名；
      `system.admin` 自動通過所有檢查
    - **前端隱藏只是 UX**：機敏資料差異必須在 action 用 `ctx.user_permissions` 分流
    - ★ **action 內分流也只是這支 App 的門**：別的開發者可以在自己的 App 引用同一張表，持 `builder.access`
      的人也能直接打 `/api/v1/data-center/tables/{key}/records`，兩條路都不經過你的 action。
      **敏感表要配租戶級資料存取規則**，在規劃時就擬草案交租戶確認（計畫第 1.7 項第四問；
      `custom-app-dev-guide.md` §27.4）——action 分流管業務邏輯，資料層保護交給規則
    - 匿名渲染下（以及少數判進 external 的 app）roles 與 permissions **恆為空陣列**，
      UI 要有合理的降級路徑（不要因為空陣列就整頁空白）
    - **外部人員也是租戶成員**：經銷商／客戶登入後同樣走這套快照，他們的角色由計畫第 1.7 項定；
      app 內不要另做「外部使用者」的登入或身分判斷
    - ★ **禁止把成員管理面當成 app 的身分來源**：`GET /api/v1/members`、`/members/roles`、
      `/invitations` 都是管理面。`GET /api/v1/members` 掛 `hr.member_manage`——**開發者帳號
      多半有、一般員工沒有**，拿它做 ACL 會做出「自己測全綠、使用者全 403」的 app。
      要 email／部門這類員工主檔欄位走預設表 `hr_employees`；要角色／權限走上面的快照
    - ★ **「我打過回 200」不是能力證明**：app-scoped token 今天打得到平台管理面，是因為
      `APP_SCOPED_TOKEN_MODE=audit`（未登記路由記 log 後放行），切 `enforce` 就整批 403。
      判端點能不能用看兩件事：**在不在 app 的 route catalog**、**一般使用者有沒有那個 permission**
    - 詳見 `references/custom-app-dev-guide.md` §6「User Context」與 §7、
      `references/member-admin.md` §3.6（身分與 ACL 的來源對照表）
24. **預設表寫入可能被簽核攔截**（★ 強制，只限 Data Reference 那一軌）
    - 租戶對該表設了簽核流程時：**insert 照樣寫入但回傳帶 `approval_status: "pending"`**；
      **update / remove 與 `ctx.erp.*` 完全不執行**，payload 暫存、Server Action 收到例外
    - `pending` **既不是成功也不是失敗**：UI 要顯示「已送簽核」，
      ⚠️ **不可重試**（重試 insert = 重複建單 + 重複開簽核單）
    - **沒有旁路**——`db.ts` / `ctx.db` / `ctx.erp` 同一套守衛，不要換路徑硬寫
    - 要免寫後端就讓核准自動改狀態欄位；要做簽核 UI 用 `src/approval.ts` / `ctx.approval`
    - 詳見 `references/custom-app-dev-guide.md` §24
25. **表沒有 `tenant_id` 不等於沒保護**（★ 強制）
    - 查欄位時看到某張預設表**沒有** `tenant_id`（如 `msg_messages`、`announcement_reads`、
      `ir_sequences`、`account_accounts`）**不是 bug**，租戶隔離也沒失效——
      邊界另有欄位別名（`company_id`）、父表歸屬（`EXISTS` 繞父表）、全域表（刻意不過濾）三種形態
    - **不要自己補 `WHERE tenant_id = ...`**：邊界由 DB Proxy 注入，
      手動補在沒有該欄位的表上只會直接失敗
    - **不要因為缺欄位就改用別的表或自己加一層過濾**——判定依據是後端的顯式登記表，不是欄位偵測
    - 詳見 `references/custom-app-dev-guide.md` §20.3
26. **`offset` 分頁一律帶唯一鍵排序**（★ 強制，**不加會靜默漏資料**）
    - DB Proxy 單次上限 **1000 筆**（`PROXY_MAX_LIMIT`，預設 100）、回傳是裸陣列（無 `total` 信封），
      要取完整資料必須自己 `offset` 迴圈，以「回傳數 < 自己帶的 `limit`」作結束條件
    - 伺服器預設 `ORDER BY created_at DESC NULLS LAST`，時間戳重複時排序不穩定，
      分頁會**跨頁重複又漏抓**——實測某表 1866 筆只取回 1860 筆，
      **不拋例外、不報警告**，只有統計數字會悄悄少一截
    - 每次分頁查詢都要帶 `order_by: [{ column: "id", direction: "asc" }]`
    - 詳見 `references/platform-behaviors.md` §1
27. **`ctx.erp.validate_picking` 的冪等要看明細，不能看單據 state**（★ 強制）
    - 實測成功扣帳後 `stock_pickings.state` **不會**轉成 `done`（只寫 `date_done`），
      真正反映完成的是 `stock_moves.state`
    - 拿 `picking["state"] == "done"` 當冪等守門，條件永遠是 False、守門永遠不生效；
      要改判 `all(m["state"] in {"done","cancel"} for m in moves)`
    - 詳見 `references/platform-behaviors.md` §4.3
28. **原生 TIMESTAMP／DATE 是 offset-naive 的 UTC，解析前必須補 `Z`**（★ 強制，**不補會靜默算錯**）
    - 平台混用兩種時間欄位：`created_at`／`updated_at` 是 timestamptz（帶 `+00:00`，可直接用）；
      `check_in`／`date_from`／`date_done`／`work_date` 是原生 TIMESTAMP／DATE，
      回傳長這樣 `2026-08-01T04:37:03`——**存的是 UTC，但 JS 會當成本地時間**
    - **不拋例外、不報警告**：實測相隔 6 分鐘的上下班打卡被算成 **8.1 小時**工時，
      直接寫進 `hr_attendances.worked_hours`（影響薪資）
    - 解析前補 `Z`；顯示不可切字串（`slice(0,16)` 顯示的是 UTC）；
      推導日期不可用 `toISOString().slice(0,10)`（那是 UTC 日期，UTC+8 凌晨會退回前一天）
    - DATE-only 欄位建議直接以**字串比對／顯示**，不要轉時間戳
    - 可直接沿用的 `toTime()` 與適用範圍見 `references/platform-behaviors.md` §8
29. **所有 API 一律走租戶空間 `https://[tenant].ai-go.app/*`**（★ 強制，**打錯的錯誤訊息會誤導你**）
    - 平台以 **Host header** 解租戶：base_url 打哪個 host = 宣告要登入哪個租戶。
      主站 apex `https://ai-go.app` 推不出租戶，實測登入已回 401
    - **不可硬編任何 base_url**——一律經 `aigo_auth.resolve_base_url()`
      （shell 環境變數 → 專案 `config.json` → `.env` 的 `AIGO_TENANT`／`AIGO_BASE_URL`）
    - ⚠️ **打錯租戶與密碼打錯回完全相同的 401「帳號或密碼錯誤」**（平台反帳號列舉，
      連是否跑滿一次 bcrypt 都一樣）。看到 401 **先跑 `aigo_auth.py status` 確認租戶空間**，
      不要往密碼、Token、權限方向深掘
    - 租戶前綴 = 用戶登入時網址列的第一段；不確定就直接問用戶，別猜
    - **外部 API 金鑰**：action 使用前須攔下空值、空白與 `PENDING_PASTE_VALUE`，不得帶佔位值外呼。
      預設先建 key 再請用戶貼值；既有 action 先部署防護才建佔位值。名稱存在或發布成功不代表已設定。
      未設定的互動操作顯示「尚未設定」；排程可明確跳過，但不可記為完成或推進游標。
      Webhook 需保留事件／重試，不能吞掉事件。完整流程與範例見 `custom-app-dev-guide.md` §25.1–25.2。
    - 細節見 `references/platform-behaviors.md` §6.1
    - **例外：app 的執行期網址不受本條管**——external Custom App 本來就在 `*.apps.ai-go.app`
      （有 `subdomain` 走 `{subdomain}.apps.ai-go.app/ext-runtime`，沒有走 `runtime.apps.ai-go.app/ext-runtime/{slug}`），
      internal 在 `{tenant}.ai-go.app/runtime/{識別碼}`；測試版各多一段 `version-test`。
      要給用戶連結時照 `platform-behaviors.md` §6.2 那張表，不要自己拼、不要拿本條判它錯
30. **資料畫面要做完四態（載入中／有資料／空資料／錯誤），送出中要鎖按鈕；啟動先渲染 skeleton**（★ 強制）
    - **啟動**：平台會監看掛載後 **8 秒**：Shadow root 全空就自動回報 runtime error，
      並對使用者顯示「App 已載入但沒有顯示任何內容」banner。
      「先跑長 API、成功後才第一次渲染」的寫法會被誤報——
      一律先渲染 loading／skeleton 佔位，資料到了再替換（`platform-behaviors.md` §11）
    - **每一個會抓資料的畫面**（不只啟動：換頁、切篩選、翻頁、重新整理、開明細都算）都要明確處理四態：
      - 載入中：顯示 skeleton 或「載入中」，**不要沿用上一頁或上一個篩選的舊資料**冒充新結果
      - 有資料：正常渲染
      - 空資料：說明「沒有資料」並給下一步（新增、清除篩選）；**不要和載入中共用同一個畫面**——
        `[]` 一開始就渲染成「沒有資料」，使用者會以為資料不見了
      - 錯誤：顯示看得懂的訊息＋「重試」；**不要只 `console.error`**——使用者只會看到永遠停在載入中
    - **送出中（新增／修改／刪除／執行 action）**：按鈕停用並顯示處理中，回應回來才解鎖。
      在 AI GO 這不只是 UX：命中簽核時連點兩下＝建兩筆記錄＋開兩張簽核單（規則 24 的 pending 不可重試）
    - 狀態用 React state 自己管，訊息用 react-hot-toast 或頁內提示（`alert()`／`confirm()` 不可用，規則 11）
    - 寫法、共用元件與檢查表見 `references/custom-app-dev-guide.md` §30；
      新專案腳手架已帶 `src/components/DataState.tsx` 與示範頁，照著用即可
31. **Internal app 前端禁止直呼自建表 SDK**（★ 強制，**開發時測不出來、上線就爆**）
    - 前端 `src/api.ts` 的 `listTables`／`queryTable`／`insertRow`／`updateRow`／
      `deleteRow` 是以**登入者身分**打 `/api/v1/data-center/*`，記錄 CRUD 一律要求
      `builder.access`——internal app 的一般員工受眾沒有這個權限，**執行期會 403**
      （例外：租戶已切擋下模式且 app 已登記該表引用時免檢——不改變本規則，理由見 `data-center.md` §7.5）
    - 開發與驗證帳號必有 `builder.access`，所以 Phase 4/5 怎麼測都是通的；
      2026-08-31 prod 盤點有 44 支 internal app 現行中招——照直覺寫就會踩
    - internal app 的自建表存取一律包成 Server Action（`ctx.db.*` 走 app 憑證，
      不過此閘），前端 `runAction`；並在 action 內用 `ctx.user_permissions`
      分流授權（規則 23）——**跳過補閘會把 403 破口修成資料過度開放，更糟**
    - 前端 SDK 只有一種常態情境可直呼：受眾全員持有 `builder.access` 的開發工具型 app
      （判進 external 的例外 app 自動分流 `/ext/data-center`，不在此閘）
    - **不要用「發 `builder.access` 給全員」解 403**：它不只是開發權限，還能讀寫全租戶所有自建表
      （包括別的 App 的表），連敏感表一起敞開
    - 機制、存量修復流程、假修法排除清單見 `references/data-center.md` §7.5
32. **資料庫只放平台表或租戶的專屬資料庫；不得以 Hosted App 承載資料庫或 storage**（★ 強制，遷入情景最容易踩）
    - **平台表**＝平台的**預設表／自建表**（規則 18 雙軌分流、§19 SSOT），Hosted App 經 Open Proxy 讀寫。檔案一律 **Storage API**
      ——Custom App 走 `/ext/storage`（`custom-app-dev-guide.md` §12），**Hosted App 走 `/open/storage/*`**
      （資料列存 `file_id`；`hosted-apps.md` §5.2）。「Hosted 沒有 storage 所以自帶 S3／MinIO」不成立。
    - **Hosted App 自己的資料庫放哪，看租戶有沒有專屬資料庫**（`aigo db status` 查；只需 `builder.access`）：

      | 情況 | 落點 |
      |---|---|
      | 租戶有專屬資料庫 | Hosted App 自己的資料放專屬資料庫：綁定後平台注入 `DATABASE_URL` 與 `DIRECT_URL`，不要自己設這兩個變數（app env 裡已有時綁定會被拒；`hosted-apps.md` §7.2） |
      | 租戶沒有專屬資料庫 | 照舊：業務資料進平台表（`hosted-apps.md` §7.1） |
      | 不論有沒有：Custom App、ERP 模組、Open Proxy 的其他使用者或其他平台功能要讀的資料 | 留在平台表。專屬資料庫連不回平台表，Custom App 也讀不到它 |

      專屬資料庫是一租戶一顆的 PostgreSQL 17，只有專屬節點租戶能開；正式環境由平台開通，租戶不能自己開。
      租戶符不符合資格、什麼時候開通，問平台團隊。裡面的 GRANT、RLS 與使用者授權由租戶自己負責，平台不代管，
      直接下的 SQL 也不在平台稽核範圍內（`hosted-apps.md` §7.2）。
      用專屬資料庫的計畫要寫明：哪些資料放專屬資料庫、哪些留平台表與理由、UAT 怎麼分開（規則 33）。
      落點方案要逐個資料實體寫，不只寫通則：先問用戶「哪些資料別的 app 或平台功能也要讀」，有別的讀者的實體兩個分支都留平台表。原系統在 Supabase 時，有專屬資料庫的分支要把搬遷步驟指向 `supabase-to-dedicated-db.md`。
    - builder 不得自行建立、選用或注入外部 PostgreSQL／Supabase／MySQL／Redis，
      也**不得**把 DB 本身或「包了 REST 的 DB 服務」（PostgREST、Hasura、自架 API-over-DB）
      部署成 Hosted App 供其他 App 存取——同租戶 app 間網路互通讓這在技術上做得出來，但它是
      明文禁止的反模式：資料進不了平台功能、繞過簽核與權限閘（規則 23／24）、平台不備援它
    - **外部 Supabase／PostgreSQL 是遷移來源，不是落點**：有專屬資料庫的租戶照 `supabase-to-dedicated-db.md`
      搬進專屬資料庫；沒有的租戶把資料遷入平台表（`hosted-apps.md` §7.1）。平台表的能力不夠
      （交易、FK、唯一約束、列鎖、RLS）又改不掉設計時，問平台團隊租戶能不能開通專屬資料庫，不要自己開外部庫
    - **既有的「租戶級外接 PostgreSQL」例外**（過去由具名平台工程師核准、在平台側建立）：租戶有專屬資料庫後，
      由專屬資料庫取代，照 `supabase-to-dedicated-db.md` 搬過去。租戶還沒有專屬資料庫時，已核准的外接庫在搬走前
      照原核准紀錄的條件使用（營運注意見 `hosted-apps.md` §7.3）；要搬時，目標是專屬資料庫（租戶符合資格時）或平台表
    - 原系統本來就在用、維持原樣的登入不受本規則限制：登入服務留在原系統自己的專案，
      不搬進專屬資料庫（`auth.users` 之類也不搬），見規則 34、`member-admin.md` §7.1
    - **原系統是 Supabase 的，目標是 Supabase 整個退場**（2026-12-11 定案）：每個 Supabase 功能都換成 AI GO 的功能。
      使用者都能成為租戶成員的，改用 AI GO 登入；有不能成為成員的使用者時，App 自己跑 GoTrue 範本。
      Storage 只能當過渡。做法見 `supabase-to-dedicated-db.md` §2 第 12、13 項
    - ⚠️ 2026-09-17 起（平台 v1.15.2）Hosted App 出站已**不再只放 443**，公網 **IPv4** 任何 TCP 埠都通（IPv6 目的地仍不通）
      （`hosted-apps.md` §7.1）。**這只是網路可達，不是架構授權**——「連得到」不改變本條
    - 另兩個既有過渡例外（短期暫連原 DB 的 HTTPS 介面、`/data` 放非業務資料）
      見 `hosted-apps.md` §7.1，用了必須在計畫中明寫遷移終點
33. **每支要上正式的 app 都要有一個「UAT 結論」**（★ 強制，2026-09-21 立；做法見 `uat-environment.md`）
    - 計畫階段寫一句：`UAT＝有；拓撲 X` 或 `UAT＝無；理由 Y；風險 Z`——判準是**有沒有正式資料會被測試污染、
      有沒有對外副作用**；兩者都沒有的 app 可以寫「無」。沒寫＝沒過閘（落點：需求盤點表 §四.2、Phase 5 里程碑、`hosted-apps.md` §3.4）
    - 有 UAT 時：鏡像該系統**實際拓撲**（Custom-only／Hosted＋入口／多服務各不同），不是一律「clone 一顆 Hosted」；
      所有適用資源用 `-uat` 命名（Custom App `url_name`、Hosted slug、egress slug）；
      用專屬資料庫的，UAT 不得共用正式那顆；UAT 要有自己的專屬資料庫，就要另一個 `-uat` 租戶，問平台團隊（`uat-environment.md` §2）
    - **資料庫、憑證、Open Proxy 引用、外部副作用目的地全部獨立**；UAT app 不得讀寫正式表或正式庫。
      **租戶只有一個**（上一條的 `-uat` 租戶除外）——UAT 入口掛 UAT 專用角色，只發給測試者，不沿用正式白名單、不為 UAT 邀整批人
    - 排程、常駐 worker、通知、webhook **預設停用**，完成資料隔離、權限、secret、403 對照、
      自檢與回滾驗證後才逐項啟用
    - Custom App 的 `version-test` 草稿版**不是** UAT（同一個資料落點）；「在正式 app 灌 demo 資料」「換個租戶測」
      也不算；遷入案的計畫階段就要有「同一份程式、換旗標指不同庫」的設計，否則搭不出 UAT
34. **沿用 AI GO 登入、同時保留自家認證後端的 app，必須做「即時撤權」**（★ 強制，2026-10-01 立）
    - **適用範圍**：只在**選擇**讓使用者用 AI GO 帳號登入、又保留自家認證後端時才適用。維持原系統自己的登入時，本規則不適用。
      App 直接讀 `X-Aigo-User-Id`、不另外發自己的 session／token 的（`supabase-to-dedicated-db.md` §2 第 12 項），不算保留自家認證後端
    - 觸發：Hosted App 掛在 AI GO 登入後面（internal），並把 AI GO 身分**橋接**成自家認證後端的 session／token
      （例：Supabase GoTrue session＋RLS，或任何自己發 token、瀏覽器直接拿去打資料的系統）。
      **為什麼**：平台沒有「成員被移除」的 webhook，app token 也無法列舉受眾，而 proxy session 可長達 24 小時；
      app 端不做事，被移除的人手上已發出的後端 token 在到期前照用不誤
    - (1) **持續複查成員資格**：以短週期呼叫 `GET /api/v1/open/members/{X-Aigo-User-Id}/context`，**404 ⇒ 拒絕**；
      不能只信橋接當下查的那一次
    - (2) **每個後端 session 綁一筆伺服器端租約（lease）**：欄位至少 session id → AI GO user id、到期時間、`revoked_at`；
      由**走平台 proxy 的心跳**續期（心跳走 proxy 才帶得到身分，也才會在 session 失效時被擋）
    - (3) **在資料層強制，不是只擋頁面**：後端 token 是瀏覽器直接拿去打資料的，檢查必須落在**每一個資料請求**上。
      PostgREST／Supabase：用 `db_pre_request` 函式涵蓋所有表（含 RLS 關閉的表）與 RPC；Storage、Realtime 另加 RESTRICTIVE policy。
      只在某個 helper function 內檢查**不夠**——policy 大量不看身分時（例如 `USING (true)`），helper 根本不會被呼叫
    - (4) **app 端停用要在下一個請求就生效**：app 內的「停用」動作要同步寫入租約的 `revoked_at`（或讓檢查讀得到停用旗標），不等 token 到期
    - (5) **關掉或加閘後端自己的密碼登入**：否則被撤權的人直接用密碼登入後端，上面全部白做
    - (6) **預設惰性（inert-by-default）並附模式開關**（例如 off／log／enforce）：平行運行期間，
      同一顆 DB 上仍在跑的舊站不能受影響；先 log 觀察、驗過再切 enforce
    - (7) **交接文件逐路徑寫明撤權延遲**：例如 app 端停用＝立即；AI GO 端移除成員 ≤ 租約 TTL＋context 快取時間。
      沒寫＝沒過閘（落點：遷入計畫、Phase 5 交接）
    - **平台實測（2026-10-02，某遷入案的 UAT app）**：
        - 拿掉一般成員的放行角色後，**proxy 在下一個請求就擋**（平台頁「App 不存在或你沒有存取權」），
          請求進不了 app ⇒ app 端「心跳時 context 回 404 → 立即撤銷」在平台上走不到；**資料層實際靠租約到期**斷
          （實測拿掉角色到 DB 開始拒絕約 2.5 分鐘，TTL 180 秒）。所以 (2) 的租約 TTL 就是 AI GO 端移除的撤權上限，要設短
        - **工作區擁有者不受 `access_role_ids` 限制**：拿掉 app 角色後仍進得去、context 照回 200。
          擁有者要撤只能拿掉擁有者身分；給客戶一般使用者開帳號**不要給擁有者**，交接文件要寫明
    - 附帶：pg_net／webhook 之類的呼叫端打 internal app 時**沒有 AI GO session**，會被 proxy 擋下——
      這類入口要另規劃路徑，不能指望穿過 proxy
    - 相關：`member-admin.md` §7.1（兩道門）、`migration-workflow.md` §2.0 BaaS 註記與 §2.4.5、`hosted-apps.md` §6（session 24 小時）
35. **介面文字預設從簡：不加多餘的副標與說明文字，讓介面自己說話**（預設原則；Custom App 與 Hosted App 的前端都適用）
    - **預設不寫**這些字——AI 做介面時最容易順手加上，畫面因此變吵、重點被稀釋：
      - 標題底下重述標題的副標（「訂單管理」下面再一行「在這裡查看與管理您的所有訂單」）
      - 解釋這一頁、這個區塊、這張卡片用途的導言或功能介紹，以及歡迎詞
      - 欄位旁把 label 換句話再講一次的提示（「姓名」旁邊寫「請輸入您的姓名」）
      - 按鈕旁說明按下去會發生什麼事的字
    - **改由介面本身表達**：標題與 label 用使用者自己的業務名詞；按鈕用「動詞＋對象」（「新增訂單」，
      不是「送出」再配一行說明）；用分組、順序、留白與圖示（圖示元件，不是 emoji——規則 36）表達層級與關係；格式用 placeholder 給範例、
      能給預設值就給預設值
    - **判準**：拿掉這段字，使用者會不會做錯或卡住？不會就刪
    - **這些不算多餘，照寫**：
      - 規則 30 的狀態文字：空資料的下一步、錯誤原因與重試、處理中、要等多久（`custom-app-dev-guide.md` §30.3）
      - 規則 24 的「已送簽核」
      - 不可逆動作的後果確認、欄位驗證錯誤
      - 從 label 看不出來的格式、單位與限制（「單張 8MB 以內」「金額未稅」）
      - 無障礙文字（`aria-label`、`.sr-only`）——它不佔畫面
    - **用戶另有要求時照用戶**：明講要副標、說明或操作引導，或提供的設計稿、既有畫面本來就有這些字
      （遷入既有系統時以原畫面為準），就照做；本條只管「沒人要求時不要自己加」
    - Hosted App 的前端不在 `shared-rules` 區塊的技術限制內（框架、CSS 方案自選），但本條同樣適用（`hosted-apps.md` §1）
36. **介面預設不用 emoji：圖示用圖示元件，狀態用文字加顏色**（預設原則；Custom App 與 Hosted App 的前端都適用）
    - **預設不出現 emoji 的地方**——AI 做介面時最容易順手加上，畫面因此顯得隨便，而且同一個 emoji 在
      Windows、macOS、Android 上長得不一樣，大小與基線也對不齊文字：
      - 標題、導覽列、分頁籤、卡片標頭前面的裝飾（「📦 訂單管理」「⚙️ 設定」）
      - 按鈕與選單項目（「➕ 新增」「🗑️ 刪除」）
      - 狀態標示（用 ✅ ❌ ⚠️ 🟢 🔴 代表成功、失敗、警告、啟用、停用）
      - toast、空資料、錯誤與確認對話框的文字（「🎉 儲存成功！」）
      - 由 action 產生、會顯示在畫面上的訊息，以及 app 寄出的通知與信件標題
    - **改用**：
      - 圖示用圖示元件——Custom App 用 Runtime 內建的 `lucide-react`（`custom-app-dev-guide.md` §16.1；
        不必也不能另裝圖示套件）；Hosted App 用所選框架的 SVG 圖示庫或 inline SVG。同一個 app 只用一套
      - 狀態用「文字＋顏色」的標籤（badge），需要圖形時配圖示元件；不要只靠顏色或只靠圖形分辨狀態
      - 只有圖示、沒有文字的按鈕要加 `aria-label`
    - **不必每個地方都補一個圖示**：拿掉 emoji 之後，多數標題與按鈕只留文字就夠了；
      圖示只放在能幫使用者更快辨認的地方（導覽、常用動作、狀態）
    - **這些不算，照原樣顯示**：
      - 使用者自己輸入或資料裡本來就有的 emoji（留言、備註、商品名稱、暱稱）——那是資料，不是介面，
        不要過濾也不要替換
      - 功能本身就是 emoji 的地方（表情回應、emoji 選擇器）
    - **用戶另有要求時照用戶**：明講要用 emoji，或提供的設計稿、既有畫面本來就有
      （遷入既有系統時以原畫面為準），就照做；本條只管「沒人要求時不要自己加」
    - 範圍只到 app 的使用者介面與 app 發出的訊息；開發腳本的終端輸出、commit 訊息、文件不在此列
37. **改一個 app 的行為，要檢查同租戶的其他 app：共用的資料與定義不能只改一半；功能相近的 app 問一次要不要對齊**（(a) ★ 強制、⚠️ 靜默出錯；(b) 預設原則）

    同租戶的 app 不是各自獨立的：預設表與自建表是租戶級資源，一張表常被好幾個 app 讀寫；同一類工作也常拆成好幾個 app。
    只改眼前這一個，別的地方會照舊的定義算，沒有任何錯誤訊息。
    本條不指定哪個 app 對哪個 app，照下面的方法找；租戶另有文件或補充 skill 寫明對照關係的，以它為準。

    - **什麼時候適用**：改了既有 app 的行為——算法、狀態怎麼判斷、流程、通知的條件與金額、action、欄位。
      只改版面、不改意思的用字、重構、文件的不適用
    - **(a) 共用的資料與定義（★ 強制）**
      - **什麼算改到定義**：同一個問題在好幾個地方被各自回答的都算——一筆紀錄現在是哪個狀態；
        什麼算已結束、已開通、逾期；一筆金額怎麼算（含稅、取整、起算日、到期日）；一個欄位的意思、單位或可填的值改了
      - **動手前找出所有回答這個問題的地方**，用搜尋，不要憑印象：
        1. 本 app：欄位名、函式名、畫面上的字三種都搜；前端、共用函式、Server Action、排程都搜
           ——前端與排程常各有一份同樣的規則
        2. 其他 app，先查引用：`aigo_review.py` 的 `fetch_table_consumers(base_url, token, tables, exclude_app_id)`
           列出還有哪些 app 登記引用了同一張表（`GET /api/v1/builder/apps` 列表，再逐一 `GET /api/v1/refs/apps/{app_id}`）。
           表名用本 app 引用裡的 `table_name`（它不一定等於 Meta key，`data-operations.md` §4）
        3. 其他 app，再掃程式：有命中的 app 用 `aigo_sync.get_remote_vfs()` 取 VFS，
           `scan_table_references()` 找出用到的地方。**自建表不能只看引用清單**——租戶還沒切到擋下模式時，
           沒登記引用也讀得到（`data-center.md` §7、§7.5），零命中不是結論：照 `data-center.md` §11.4 逐 app 掃；
           沒掃完的 app 在回報裡列出來，不要寫成沒有
        4. 清單列不到的另外問用戶：Hosted App（引用掛在隨附整合上，`hosted-apps.md` §5，不在這份清單裡）、
           本帳號看不到的 app、接 API 或匯出檔的外部系統，以及經私有別名直接呼叫本 app 的同租戶 app
           （Hosted App 是 `http://<slug>`，進容器的 18080，prod 隨平台下一版，`hosted-apps.md` §6.1；Custom App 是 `http://ca-<slug>`）。
           本 app 改了這些端點回的內容，呼叫端可能出錯，本 app 這邊看不到。任何表引用清單都列不到它們：
           只有讀呼叫端的程式與環境變數（搜本 app 的 slug）或問用戶才找得到
      - **沒查到不等於沒有**：函式回 `None`、或結果的 `unreadable` 列出的 app，都照實回報「沒查到」，
        不要寫成「沒有其他 app 受影響」。Builder 入口不跑腳本，查不到其他 app 時同樣回報沒查到，並問用戶
      - **每一處歸成三類**：
        - 要跟著新定義：顯示給人看、分組、計數、決定要不要提醒
        - 本來就該看原始值：定義本身的實作、存檔與還原的流程、排程判斷要不要產生資料。這類不改，但寫出原因
        - 要用戶決定：改了會影響行為、而用戶沒講到的
      - **能收就收成一個函式**，其他地方改成呼叫它，不要每個地方各寫一次條件；
        前端（TypeScript）與 action（Python）各有一份時，互相註明「改要一起改」
      - **別的 app 不順手改**：列出受影響的檔案與行數，請用戶通知那個 app 的維護者；讀不到程式的只回報「可能受影響」。
        `is_manager=true` 只代表技術上改得動，不代表本帳號是維護者（`system.admin` 對全租戶的 app 都是）。
        用戶明講要一起改才動，而且照那個 app 自己的規矩（專案內的說明文件、發布流程、維護者）：
        先取最新 VFS；它有別人還沒發布的改動時停下來問；只同步與編譯，不代為發布
      - **改完掃一次線上資料**：找出新舊定義結果不一樣的紀錄，回報幾筆；零筆也要講——這一步常會發現定義本身有漏洞。
        這是讀業務資料，先問用戶，照 `data-operations.md` §3 的流程走
      - **回報用一張表列出每一處**，不能只報改好的那一頁；「沒改」「不改」的每一列都要有原因，沒改的寫誰接手：

        | 地方 | 處理 | 說明 |
        |---|---|---|
        | 訂單頁的逾期標示 | 已改 | |
        | 每日產生對帳單的排程 | 不改 | 排程照原始到期日產生資料，不看逾期與否 |
        | 另一個 app 的統計頁（`src/pages/Stats.tsx` 第 88 行） | 沒改（別的 app） | 請通知該 app 的維護者 |
        | 其餘 3 個 app | 沒查到 | 引用清單沒有它們，程式還沒掃 |

    - **(b) 功能相近的 app（預設原則）**
      - **怎麼找**，依序看：租戶的文件或補充 skill 寫明的對照關係；(a) 查到引用同一批表的 app；
        同一個模板建出來、頁面與資料結構相近的 app（列表上的名稱只能當線索）。
        後兩種是推測——第一次遇到時問用戶一次「這兩個 app 要不要保持一致」，用戶說不用的，同一段對話不再問
      - **`-uat` 鏡像不算**：正式與 UAT 是同一個 app 的兩個環境，照規則 33 與 `uat-environment.md`，不走本段
      - **先把手上這個 app 做完**（同步、編譯、驗證），不中途去改別的
      - **讀過另一個 app 對應的程式再評估**，不憑印象。每個 app 各自歸成三類（結論常常不一樣）：
        - 可以直接比照：那邊有同一個功能，資料形狀也對得上
        - 要改寫才能比照：概念一樣，但資料放的地方或流程不同
        - 不適用：改的是這個 app 才有的東西，或那邊還沒有這個功能
      - **回報成果時一起講，只問一次**，內容要夠用戶直接決定：每個 app 屬於哪一類與原因、會改到哪些畫面與檔案、
        要不要新欄位或新表（自建表是租戶級，要先講）、做完還剩哪些不一樣。有好幾個 app 就一次問完
      - **「不適用」講一句就好**，不另外發問；那邊還沒有這個功能時，不要提議把整個功能搬過去
      - **用戶說要才動，只動他說要的那個**；沒回這一題就當略過，不再追問。
        動的時候同 (a) 的「別的 app 不順手改」那幾條；「要一致」就是照來源的行為做，做不到一樣的地方講出來
      - **用戶另有指示時照用戶**：一開始就說「兩邊都要」的不用再問；說過「這個 app 不用對齊」的不再提
    - Hosted App 同樣適用，但引用清單不含 Hosted App（見 (a) 第 4 點）：Hosted App 之間靠讀程式與問用戶
38. **寫入一筆之後不要整頁重抓：就地更新那一筆，或只重抓會變的表；真的要整份重抓也在背景做，不切回整頁「載入中」**（預設原則；Custom App 與 Hosted App 的前端都適用）

    常見寫法是每個存檔、刪除、狀態切換之後都呼叫同一個 `load()`：把這一頁用到的每張表全部重抓，
    還把畫面換成「載入中」。資料一多就慢（實例：改一筆請款就重抓約 425 KB 的請款紀錄），而且整頁閃一次、
    捲動位置與展開狀態跑掉，使用者會以為存檔失敗。編譯與測試都不會報錯，只有用的人覺得卡。

    - **由好到可接受，依序選**：
      1. **就地更新**：寫入成功後，用回應或剛送出的值換掉畫面上那一筆（`setRows(prev => prev.map(...))`）；
         刪除就把那幾筆從 state 拿掉。不重抓
      2. **只重抓會變的**：寫入會連動別的資料（例如存合約會連動這位客戶的帳款）時，只重抓那張表，
         或只抓這一筆相關的（帶條件查這位客戶的帳款），再併回 state；沒被改到的表（人員、階段、選單選項）不跟著重抓。
         後端有增量查詢（只回某個時間之後有變動的列）的，操作後也走增量
      3. **背景重抓**：真的要整份重抓時，用 `load({ quiet: true })` 這類參數：不設 loading、失敗只跳 toast，
         畫面、捲動位置、展開與篩選狀態都留著
    - **整頁「載入中」只留給**：第一次進頁、換頁、切篩選、翻頁（這些照規則 30，不要沿用舊資料），以及使用者自己按的「重新整理／重試」。
      同一個畫面上的寫入之後，畫面上的資料本來就是對的，不屬於規則 30 說的「冒充新結果」
    - **這些情況整份重抓比較穩（仍在背景做）**：
      - 一次改了很多筆、前端不知道改了哪些（批次處理、排程或 action 一次產生多筆）
      - 寫入會改到別張表的關聯（例如新增客戶時回寫商機上的客戶欄位）
      - 多筆寫入中途失敗：前面幾筆可能已經寫進去，重抓才知道真實狀態
      - 畫面要顯示的值由後端算出（狀態、期別、金額），而回應裡沒帶回來
      - 資料量小（一兩百筆以內），就地更新卻要在前端重寫一套跟後端重複的算法——重複的算法容易算得不一樣（規則 37 (a)）
      - 命中簽核（規則 24）時，資料還沒真的改，不要先在畫面上改掉；顯示「已送簽核」，等之後重抓
    - **進頁時的自動補資料**（從別的表帶入欄位、同步負責人這類開頁就跑的寫入）補完也用背景更新，
      不要每補一次就整頁閃一次
    - **常見寫錯**：`onClick={load}` 會把點擊事件當第一個參數傳進去；`load` 有 `quiet` 這類參數時，按「重試」反而變成背景重抓。
      寫成 `onClick={() => load()}`，元件的 `onSaved={load}` 也一樣要包一層
    - **改完實際操作一次**：存一筆之後畫面不閃「載入中」、捲動位置沒跳、看到的是新資料；故意讓重抓失敗時有 toast

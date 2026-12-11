# CONTEXT — AI GO Custom App 開發術語

本檔是**術語表**，不是規格書。實作細節在 `references/` 底下。

---

## 資料結構與業務資料：邊界

**資料結構**是表、欄位、資料引用、權限、外部服務、排程的定義；包含自建表定義、
預設表欄位、Data Reference 登記、角色與 app 存取設定、外部服務與金鑰名稱、排程設定。
定義與操作規格依工作需要載入 `references/data-center.md`、`references/event-triggers.md` 等章節。

**業務資料**是表內記錄與個資；包含所有預設表／自建表記錄、成員個資，以及金鑰值。
業務資料不自動讀取，任何寫入都必須先向用戶具體說明目標、內容與影響並取得確認；
操作閘門見 `references/data-operations.md`。

IDE 入口由開發者自行用腳本讀取；Builder 入口只自動取得平台 ContextSnapshot 的資料結構摘要，
且 status 不是 `ready` 的 scope 不能當成不存在。Builder 不自動讀取業務資料。

---

## 資料承載體：六個詞，別混用

> 分流決策的 SSOT 在 `references/custom-app-dev-guide.md` §19；本節只管「詞是什麼」。

**平台的表只有兩大類：預設表與自建表。** 其餘四個詞（CustomObject、Data Reference、
延伸欄位、app_domain）是機制或標籤，不是第三類表。

### 預設表（platform default tables）

AI GO **預先定義**的中小企業通用資料表（專案、客戶、銷售、會計…），兩大類之一。
表本體 schema 由平台管理，**租戶與 app 都不可改**；app 要用它，走 Data Reference 引用。

**稱謂對照（★ 只有「預設表」是對用戶的正式稱謂）**：

| 場合 | 叫法 |
|------|------|
| 對用戶溝通、本 skill 全部文件 | **預設表** |
| 平台原始碼與 API 參數 | `erp` 字樣（`erp_table_key`、`{erpKey}`、ERP 表）——內部命名，沿用即可，別拿來對用戶說 |
| Builder 引用面板 UI | 「現有模組引用」「現有資料表」 |
| 本 skill 舊版文件 | 「SaaS 表」——**已停用**，看到即為過時文件 |
| **禁用詞（任何文件與對話）** | 表命名歷史來源的外部產品名、「SaaS 表」。AI GO 表名只用「功能區前綴」解釋（`references/default-table-lookup.md` §1）；平台原始碼註解裡的外部系統名稱不得帶進文件或對話；交付前 grep 一次 |

### 自建表（custom table）

綁 **tenant** 的**真實 Postgres 表**。同一租戶下所有 custom app、以及租戶自己的資料中心 UI
共用同一批表、同一份資料——**跨 app 天然共用**；但每支 app 要碰哪幾張得先登記資料引用
（`references/data-center.md` §7）。

- 每張表與每個欄位有兩個名字：**顯示名**（可改，中文常見）與**實體名**（建立後永不可變，純 ASCII）。
  所有 API 一律用實體名指涉。**實體名由系統從顯示名生成，純中文顯示名會生出 `tbl_2`、`col_7`**
  ——命名規範（表 `biz_` 前綴、欄位英文 snake_case、兩步命名法）見 `dev-rules.md` 規則 18.5。
- 系統欄位 `id` / `created_at` / `updated_at` 自動帶，不可刪、不計配額。
- **建改結構需 `datacenter.schema_write`**（`system.admin` 直通），刪表／刪欄限 `system.admin`；
  讀結構 `builder.access` 或 `datacenter.schema_write`，記錄 CRUD `builder.access`。

因為是租戶級共用，「建表前先盤點有沒有可重用的既有表」是紀律而非建議——
同一張「客戶」表不該因為兩個 app 各建一次而分裂成兩份資料。

### CustomObject（前代，已退場）

綁 **app** 的舊模型，資料存在 JSONB 裡、**沒有真實資料表**。每個 app 各自擁有一組互不相通的表。

**它不等於自建表。** 目前狀態：builder 工具面已退場、後台「資料」tab 已隱藏；
SDK 雙軌並存所以存量 app 不會壞。2026-09-11 起**結構端點**（`POST /objects`、`/objects/batch`、
`/objects/{id}/fields`、`PATCH /fields/{id}`、`/public/objects*`）一律 **410 Gone**；
**記錄端點**（`/objects/{id}/records`、`/records/{id}`）暫留，轉接到資料中心。

**新功能一律只接自建表，不要再往 CustomObject 加東西。**

辨識方式：VFS 裡 `src/data.json` 有內容、code 用 `listRecords` / `submitRecord` /
`ctx.db.query_object` → 那是 legacy。

### Data Reference

把**既有的預設表**授權給某個 app 引用，授權後由 Runtime 在執行期注入 schema。
盤點引用狀態一律用 `GET /api/v1/refs/apps/{app_id}`——VFS 裡的 `src/db.json` 實測恆為 `{}`。

**它不是新建的表**——是對平台既有表的引用授權。
加入引用可在 Builder 後台操作，也可用 API：`POST /api/v1/refs/apps/{app_id}`
（`builder.access` ＋ 本 app 管理者（建立者／協作者／`system.admin`），且只收登入 session，
app-scoped token 403；body 為 `{table_name, columns[], permissions[]}`）。

### 延伸欄位（ERP ext field）

幫 **預設表**加的**租戶級正式欄位**（2026-08 起）。表本體 schema 不可改，
延伸欄位是 **EAV overlay**：定義與值存在獨立表，與自建表同一套 9 型別與欄數配額。

**它不是實體欄位，也不是 `custom_data`。** 三者的分工：原生欄位永遠優先；
延伸欄位給「只在資料中心 UI 維護、app 不讀」的租戶級正式欄位；
`custom_data` 給 app 私有標記、鬆散擴充，以及**任何 app 執行期要讀寫的擴充欄位**。

⚠️ 最大陷阱：**app 執行期取不到延伸欄位的值**。`ctx.db`／`db.ts` 不回傳；
action 直打 `ext-values` 端點是 401（無使用者身分）；前端手打要 `builder.access`。
值只有資料中心 UI、持 `builder.access` 的人、遷入用的本地腳本讀寫得到
（通道表與 PATCH body 形狀見 `references/data-center.md` §10）。

### app_domain

寫進預設表 `custom_data` JSONB 的**來源標籤**，讓多個 app 共用同一張預設表時能區分資料來源。

**只屬於 Data Reference 那一軌。** 自建表沒有 `custom_data` 欄位，而且「跨 app 共用」正是
自建表的設計目的——拿 `app_domain` 去標記自建表資料是反模式。

---

## 平台表與專屬資料庫

**平台表**是預設表與自建表的合稱。Custom App、ERP 模組與其他平台功能讀寫的都是平台表。

**專屬資料庫**是租戶一顆的 PostgreSQL 17，給 Hosted App 放自己的資料。它不是平台的表，也不是第三類表：
它連不回平台表，平台功能與 Custom App 都讀不到它。只有專屬節點租戶才有，正式環境由平台開通。
Hosted App 綁定後，平台注入 `DATABASE_URL` 與 `DIRECT_URL`。
資料放哪裡照 `references/dev-rules.md` 規則 32 判；用法見 `references/hosted-apps.md` §7.2。

---

## 事件觸發：兩個來源，同一條管線

### Webhook

外部系統打進來的事件。在 `actions/manifest.json` 用 `"webhook": true` 宣告，
每個宣告的 action 各得一條獨立對外端點。

### App 排程（App Cron）

平台時鐘按表觸發。排程是**後台 DB 的一列**，不在 VFS 裡，與 app 的發布生命週期脫鉤。

### 兩者的共同語義

它們走**同一個 dispatcher、同一套投遞保證**：**at-least-once**。
事件保證至少執行一次，代價是**可能重複執行**。

因此 **webhook action 與 cron action 都必須冪等**。這不是最佳實務，是硬需求。

---

## App 模式

- **access_mode**：`internal`／`external`／`self_built`（第三方自建應用，走 API Key 存取 Proxy）。
  **有登入者一律 `internal`**——AI GO 帳號體系是內外人員共用的，員工、外部經銷商、客戶都是
  租戶成員，用**角色**分「能做什麼」、用 app 的 **`access_role_ids`** 分「看得到哪支 app」
  （`member-admin.md` §0）。`external` 只對應「匿名頁必須留在 Custom App 內」這一種例外，
  不是「給外部人用」的意思。Hosted App 同理：有登入者 `visibility=internal`，`public` 給無登入者的公開站。
- **匿名存取**：功能旗標（`allow_anonymous_access` + `is_public_readable`），走 `/pub/*` 端點。
  **不是 access_mode 的一種**，而且**只有 `external` / `self_built` 可以啟用**——
  `internal` app 開匿名存取回 400。**開旗標≠可對外服務**：還要送
  `POST /apps/{id}/anonymous-access-request` 申請並由**平台核可**，核可前匿名訪客拿到與
  「App 不存在」同形的 404（三態：未申請／已送出／已核可，`custom-app-dev-guide.md` §15.1）。
- **資料存取規則（Auth gate）**：租戶自訂「角色 × 表 × 動詞 → deny／列過濾／欄遮蔽」，
  由平台在資料層執法，403 body 帶 `reason`／`rule_id`。prod 自 v1.16.0 起已在執法（2026-12-11 實打確認）。
  只有 deny／restrict、沒有 allow；擋得住直接打 API 與別支 App 的只有租戶級規則——敏感資料在規劃時就要提（dev-guide §27.4）。
  與「App API 權限閘」（app 軸、audit 模式）是兩條軸（`custom-app-dev-guide.md` §27）。
- **執行期網址與端點跟著模式走**：internal 在租戶主站 `{tenant}.ai-go.app/runtime/{識別碼}`、
  前端打 `/data-center`／`/proxy/{app_id}`／`/actions/apps/{app_id}`；external 在
  `*.apps.ai-go.app/ext-runtime…`、前端打 `/ext/*`；匿名走 `/pub/*`（唯讀）；Hosted 容器走 `/open/*`。
  測試版網址各多一段 `version-test`。權威表：網址 `platform-behaviors.md` §6.2、端點 `custom-app-dev-guide.md` §29。

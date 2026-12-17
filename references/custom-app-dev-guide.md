# AI GO Custom App 開發者指南（精簡版）

> 完整文件：https://www.ai-go.app/zh-TW/docs/custom-app-dev

## 目錄

- 1. 什麼是 Custom App
- 2. 認證與連線
- 3. VFS 標準檔案樹
- 4. 程式碼注入 API
- 5. 編譯 API
- 6. 內建 SDK
- 7. Server-Side Actions
- 8. 發布
- 9. Shadow DOM CSS 規範
- 10. VFS 注入規範
- 11. 自建表 API
- 12. Storage API
- 13. Runtime 全域變數
- 14. External Auth API
- 15. 匿名存取 API（/pub/* 端點）
- 16. 套件管理
- 17. 常見問題速查
- 18. 核心策略：app_domain 標籤
- 19. 資料承載體總決策（★ SSOT——所有分流指引以本節為準）
- 20. Data Reference 探索 API
- 21. 架構設計理念
- 22. 外部 Schema 映射指引
- 23. 資料遷移方法
- 24. 簽核工作流攔截（Approval）
- 25. 對外 API 呼叫與 Egress 閘道
- 26. 建立與刪除 App（API，不必走 UI）
- 27. 租戶資料存取規則（Auth gate）：平台側人軸執法（2026-09 起）
- 28. 執行模式：冷啟動／常駐（`always_on`，租戶自選；v1.13.0 起上 prod）
- 29. 存取通道端點總表：internal／external／匿名／Hosted（★ 四條通道，四種憑證）
- 30. 前端資料狀態：載入中／有資料／空資料／錯誤，加上送出中（★ 核心規則 30 的寫法）

---

## 1. 什麼是 Custom App

- VFS（Virtual File System）：以 JSON `{"路徑": "內容"}` 儲存原始碼
- esbuild 編譯器：React TSX → JS bundle
- Runtime 沙箱：在 Shadow DOM 隔離環境中執行
- 三種模式（access_mode）：`internal`（有登入者一律用它——內外部人員都是租戶成員，用角色分流）/ `external`（例外：匿名頁必須留在 Custom App 內時）/ `self_built`（第三方自建應用，走 API Key 存取 Proxy）
- 匿名存取：功能旗標（`allow_anonymous_access` + `is_public_readable`），走 /pub/* 端點（見 §15）。**`internal` app 不可啟用**（400），僅 `external` / `self_built` 可以
- 語言選擇：TypeScript（前端）+ Python（後端），為 AI Coding 最佳化的精選組合（詳見 §21）
- 資料架構：統一走 API 存取，不直連資料庫——避免結構混亂（詳見 §21）
- 事件觸發：Webhook（外部系統打進來）與 App 排程（平台時鐘）——見 `event-triggers.md`

## 2. 認證與連線

**網址規則：`https://[tenant].ai-go.app/*`**——登入與所有 API 都走租戶子網域，
主站 apex `https://ai-go.app` 不是租戶入口（`/login` 已是 workspace finder）。

```http
POST https://urfit.ai-go.app/api/v1/auth/login
{"email": "...", "password": "..."}
→ {"access_token": "...", "refresh_token": "...", "expires_in": 3600}
```

所有 Builder API 需帶 `Authorization: Bearer {access_token}`。Token 有效期 1 小時。

⚠️ 租戶由 **Host** 決定：同一組帳密打到別的租戶子網域，平台一律回 **401「帳號或密碼錯誤」**
——與密碼真的打錯**完全同形**（反帳號列舉）。查 401 先確認網址列的租戶前綴。

> 這條規則管的是**登入與 API 的 base_url**。app **執行期網址**是另一套形狀（internal 在租戶主站
> `/runtime/…`，external 在 `*.apps.ai-go.app/ext-runtime…`），唯一權威表在
> `platform-behaviors.md` §6.2；app 內各條通道打哪個 API 前綴見 §29。

## 3. VFS 標準檔案樹

```
package.json
src/main.tsx          ★ 入口點
src/App.tsx           路由 + Layout
src/App.css           全域樣式
src/api.ts            [SDK] 自建表 CRUD（+ legacy CustomObject 方法）
src/db.ts             [SDK★] DB Proxy
src/action.ts         [SDK] Server Action
src/approval.ts       [SDK★] 簽核操作（見 §24.4）
src/user.ts           [SDK★] 登入者角色／權限快照（見 §6）
src/data.json         [INJ] legacy CustomObject 定義（已退場，見 CONTEXT.md）
src/db.json           [INJ] Data Reference
src/actions.json      [INJ] Action 清單
src/pages/            頁面元件
src/components/       共用元件
actions/manifest.json Action 註冊
actions/*.py          Action 實作
```

> **★ 標記的 SDK 檔案不是建立 App 時就有的**——`api.ts` / `action.ts` 隨 App 建立產生（從 `starter-internal`／`starter-external` 新建的 app 也已帶 `db.ts`，2026-11-24／25 prod 實打）；
> `approval.ts` / `user.ts` 要**到 Builder 後台開一次「開發」分頁**才會補進 VFS（其他建法的 app 一開始有沒有 `db.ts` 未驗證）。
> 純走 API 的開發流程 `import "../user"` 會編譯失敗，補救見 `platform-behaviors.md` §10.2。
> SDK 檔案開頭都有 `/* @ai-go-sdk */` 標記，平台以此判斷可否覆寫——**不要動它們**。

## 4. 程式碼注入 API

| 操作 | 方法 | 端點 |
|------|------|------|
| 取得 App | GET | `/api/v1/builder/apps/{slug_or_id}` |
| 局部更新 | PATCH | `/api/v1/builder/apps/{id}/source/files` |
| 刪除檔案 | DELETE | `/api/v1/builder/apps/{id}/source/files` |
| 全量覆寫 | PUT | `/api/v1/builder/apps/{id}/source` |

樂觀鎖：帶入 `expected_version`，版本不匹配回傳 409。

接手別人的 app 先讀 `GET /builder/apps` 與 `GET /builder/apps/{id}` 回的 `is_manager`（能不能改碼：
建立者／協作者／`system.admin`）與 `is_owner`（擁有者層：建立者／`system.admin`）；`is_manager=false`
時上面三條寫入端點一律回 404。協作者由擁有者經 `POST /builder/apps/{id}/collaborators`（body `user_id`）加入。

## 5. 編譯 API

```http
POST /api/v1/compile/compile/{slug}?dev=true
→ {"success": true, "html": "...", "bundle_js": "...", "css": "..."}
→ {"success": false, "error": "..."}
```

限制：取得 App ID 後查 `GET /api/v1/builder/apps/{app_id}/limits`（平台 Bearer token、`builder.access`）。`vfs` 回檔數、UTF-8 單檔 bytes 與編譯 timeout；`action` 回執行時間範圍；`egress` 回有效全域上限，停用時為 null。個別外部服務可能另設較低值。404／503 代表目前無法取得，勿改用固定值。

編譯與發布回應的 `skipped_files` 含 path、size、reason；不論 success 與否都要讀取。空陣列代表沒有略過，null／缺欄位代表未知。node_modules 與 tsconfig 不計入檔數；其餘輸入即使略過仍計數。

單檔超限仍會被略過，檔數超限會使編譯失敗；靜態 import 被略過的檔案也可能使
整體編譯失敗。請檢查報告並向用戶說明哪些內容未納入，不能只看 success。

本節的 API 需要平台部署 #1673；尚未部署時明確回報限制未知，不採用歷史版本數字。
本文件其餘章節有日期的實測 timeout 數字只代表當時環境；當前 Action／egress 的全域
範圍與預設以 limits 為準，個別服務以該服務設定為準。

External 模組（不需安裝，Runtime IMPORT_MAP 釘精確版）：react 18.3.1、react-dom 18.3.1、
lucide-react 0.468.0、react-router-dom **7.18.4**、react-hot-toast 2.4.1（版號清單見 §16.1）。

## 6. 內建 SDK

### 6.0 同一支 SDK，internal 與 external 打的是兩組端點（★ 先看這張表）

SDK 模板在執行期讀 `!!window.__IS_EXTERNAL__` 自動分流；**程式碼不用改，但端點、憑證與權限閘
完全不同**，自己寫 fetch 或本地腳本重現時要照模式選（完整端點對照與匿名／Hosted 兩線見 §29）：

| SDK 檔 | internal（`__APP_TOKEN__`＝app-scoped JWT，代表**登入者**） | external（`__APP_TOKEN__`＝終端使用者 token，代表 **app 使用者**） |
|---|---|---|
| `api.ts` 自建表 | `/api/v1/data-center/tables/{key}/records`（掛 `builder.access`，§7.5） | `/api/v1/ext/data-center/tables/{key}/records`（無結構操作） |
| `db.ts` 預設表 proxy | `/api/v1/proxy/{app_id}/{table}…` | `/api/v1/ext/proxy/{table}…`（路徑**沒有** `app_id`，app 由 token 決定） |
| `action.ts` | `/api/v1/actions/apps/{app_id}/run/{name}`（可 `use_dev`） | `/api/v1/ext/actions/run/{name}`（走 `effective_vfs`：已發布讀 `published_vfs`，**未發布時 fallback 到草稿 `vfs_state`**；沒有 `use_dev` 開關） |
| `approval.ts` | `/api/v1/approvals/*` | **不支援**——SDK 直接拋錯（§24.4） |
| `user.ts` | 讀注入的 `__USER_ROLES__`／`__USER_PERMISSIONS__` | 快照恆空（§13） |
| Storage（無 SDK 檔） | `/api/v1/storage/upload`（`files.access`）＋ `data-center` 圖片端點 | `/api/v1/ext/storage/{upload,url,list,file}`（§12） |
| `api.ts` 的 `AI_SDK`（平台 AI；⚠️ 新建 app 的 `api.ts` 預設**沒有**它、也補不進去（開「開發」分頁也不會進草稿），要把 SDK 放進自己的非保護檔再 import，`ai-hub.md` §8） | `/api/v1/ai-hub/{complete,models,jobs/…}`（**登入者**要有 `ai.hub.invoke`） | `/api/v1/ext/ai-hub/…`（看 app scope `ai.hub.invoke`）——開放條件、扣 AI Credit 與錯誤處置見 `ai-hub.md` |
| 編譯（Builder 側） | `/api/v1/compile/compile/{slug}` | 同一支；另有 `/api/v1/ext/compile/compile/{slug}` 給 external 執行期鏈路 |

- `/ext/*` 只收 **external／self_built** app 由 `custom-app-auth` 發的使用者 token（2026-09-09 測試租戶實打）：
  平台 JWT 或 app-scoped token 打 `/ext/*` → **401「無效或已過期的 Token」**；external 使用者 token 打
  `/data-center`、`/proxy/{app_id}` → **401「Invalid authentication token」**；對 internal app 的 slug
  `register` → **404「App 不存在」**（internal app 根本發不出這種 token）。
  「SDK 在 internal 通、搬到 external 就 401」多半是自己硬編了前綴，不是平台壞。
- `legacy` 的 `listRecords`／`submitRecord`（CustomObject，`/api/v1/data/objects/*`）**沒有**分流——
  external app 沿用它會打到 internal 端點；平台另有 `/api/v1/ext/data/*` 但 SDK 模板未接。存量才會碰到，新開發不用。

### 自建表 (api.ts)

```typescript
import { listTables, queryTable, insertRow, updateRow, deleteRow } from "../api";
```

完整用法見 `data-center.md` §7。

> 同一支 `api.ts` 還有 `listRecords` / `submitRecord` / `updateRecord` / `deleteRecord`——
> 那是 **legacy CustomObject** 的雙軌保留，存量 app 可繼續用，**新開發不要用**。

### DB Proxy (db.ts)

```typescript
import { query, queryAdvanced, insert, update, remove } from "../db";
```

⚠️ **前端 `db.ts` 的** `update()` / `insert()` 需用 `{"data": {...}}` 包裝（SDK bug）。
> 這只適用前端。**Server Action 的 `ctx.db.insert(table, data)` 收扁平 dict**，
> 包成 `{"data": ...}` 會被欄位過濾濾光並回 400。兩者同名不同軌，別搞混。

### Server Action (action.ts)

```typescript
import { runAction, downloadFile } from "../action";
const { data, file } = await runAction("name", params);
```

### User Context (user.ts)

沿用**主站的角色／權限**做條件顯示，**不要自己打 `/api/v1/auth/me`**。
資料是 Runtime 載入時注入的唯讀快照（`window.__USER_ROLES__` / `__USER_PERMISSIONS__`）；
**只有 Internal App 且非匿名渲染才注入**，External／匿名一律空陣列。

```typescript
import { getCurrentUser, getRoles, getPermissions,
         hasPermission, hasAnyPermission, hasAllPermissions, isAdmin } from "../user";

if (hasPermission("sale.write")) { /* 顯示新增訂單按鈕 */ }
if (isAdmin()) { /* system.admin 全開 */ }
```

⚠️ **`src/user.ts` 不是每個 App 的 VFS 都有**——它是**在 Builder 後台開「開發」分頁時**
才注入的 SDK 檔（`api.ts` / `action.ts` 建立 App 就有，起手式新建的 app 也帶 `db.ts`（2026-11-24／25 prod 實打）；`approval.ts` / `user.ts` 沒有）。
純走 API 建立的 App 直接 `import "../user"` 會編譯失敗；
快照全域本身仍有注入，可自行讀取——兩條補救路徑見 `platform-behaviors.md` §10.2。

⚠️ **這裡只解決「能做什麼」，不解決「是誰」。** 快照裡沒有 user id／email；
要取登入者身分請解 `__APP_TOKEN__` 的 JWT payload（`platform-behaviors.md` §10.3）。
`window.__CURRENT_USER__` **在任何模式都不存在**，不要找它。

⚠️ **用 permission 標籤（`模組.動作`）判斷，不要用角色名稱**——角色可被租戶改名，
標籤才穩定；`system.admin` 自動通過所有 `hasPermission`。
⚠️ **前端隱藏只是 UX 不是安全邊界**：機敏資料差異必須在 action 用
`ctx.user_permissions` 分流（§7），或靠 Data Reference 授權把關。
同理，**寫入身分欄位的值要在 action 用 `ctx.user_id` 覆蓋**，
不要相信前端從 token 解出來後送上來的 id（`platform-behaviors.md` §10.3）。

## 7. Server-Side Actions

```python
def execute(ctx):
    ctx.params              # 前端參數（webhook / cron 事件也走這裡）
    ctx.user_id             # 觸發者 UUID（排程等無使用者上下文為 None）
    ctx.user_permissions    # 觸發者權限標籤 list[str]（★ 角色分流的後端強制點）
    ctx.user_roles          # 觸發者角色名稱 list[str]（顯示用，勿用於判斷授權）
    ctx.db.query(t)         # Data Reference 查詢
    ctx.db.insert(t, d)     # Data Reference 新增
    ctx.db.list_tables()    # 自建表清單
    ctx.db.query_table(t,o) # 自建表查詢（回傳分頁信封）
    ctx.db.insert_row(t, d) # 自建表新增
    ctx.http.call(slug, path, method=..., body=...)  # 對外 HTTP（經 egress 閘道，見 §25）
    ctx.secrets.get(k)      # 金鑰（webhook 驗簽等非對外憑證用）
    ctx.response.json(d)    # 回應
    ctx.csv.export(r)       # CSV
    ctx.erp.confirm_sale_order(id)  # 觸發平台業務流程（方法級白名單，見 §24 與下方註）
    ctx.ai.complete(messages, max_tokens=...)  # 平台 AI（AI Hub，扣租戶 AI Credit；回傳先查 status；帶檔案的 job 目前跑不起來，見 ai-hub.md §9）
```

> 上面是常用的一組，`ctx` 實測共有 20 個命名空間。`ctx.erp` 只開放白名單內的 **10 個方法**
> （`backend/app/core/scope_map.py`，清單見 §24.1），
> 呼叫白名單外的方法會由閘道回 **403**（意思是「方法未開通」，不是「能力不存在」）。
> 完整清單與回傳型別見 `platform-behaviors.md` §4。

Action 也可由 Webhook 或 App 排程觸發——**兩者都要求 action 冪等**，見 `event-triggers.md`。

**執行逾時（★ 2026-09-07 起口徑）**：`actions/manifest.json` 各 action 的 `timeout_ms`
可設 **1000～120000**；平台發布時取所有 action 的最大值（底線 30000）當 runner 的 ceiling，
實際生效＝`min(該 action 的 timeout_ms, ceiling)`。修正（#1518，prod v1.13.0 起）前 ceiling 恆為 30000，
manifest 寫 120000 也在 30 秒被切。**ceiling 是在 publish 時寫進 runner 設定的**——v1.13.0 之前發布的
app 仍帶舊的 30 秒 ceiling，**要 republish 一次**才會換上 manifest 的值；republish 後仍 30 秒被切才是平台問題。
（2026-09-08 prod 測試租戶實打：新建 app、manifest `timeout_ms: 120000`、action `time.sleep(45)` →
`status: success`、`duration_ms: 45001`；同 app 的 30000 action 第一發 503 冷啟動、20 秒後 200。）
超過 120000 的宣告會被夾回 120000；webhook（90 秒）與排程（300 秒）的 dispatcher 外層上限
另算（`event-triggers.md` §1.6／§2.6），兩道取小。逾時回 `status: "timeout"`，長工作仍要切批次。

**逾時後停不下來的寫法會讓這個 app 的 runner 重啟（AI-GO #1839，平台文件 `custom-app-agent.md` §8.5）**：
逾時當下平台對 action 送出 `SystemExit`，再等 3 秒。Python 只在兩行程式之間送達這個例外，
所以卡在**單一個**阻塞呼叫裡時收不到；3 秒後還沒結束，runner 行程會自行結束並重啟。
當次仍回 `status: "timeout"`，但重啟完成前同一個 app 的其他呼叫可能收到 503（`retry_after: 30`）。
其他 app 的呼叫不會送到這個 runner；但同租戶的 app 共用運算配額，卡住的 app 多擴出來的實例會占用配額。
平台 v1.16.2 起重啟後會自己恢復。帶 `retryable: false` 的 503 是另一回事，重試無用（見 `troubleshooting.md`）。

| 寫法 | 逾時後 |
|------|--------|
| `for …: time.sleep(0.2)`（短等待的迴圈） | 停得下來 |
| `time.sleep(6)`（單次長等待，超過逾時） | runner 重啟 |
| 迴圈內 `try: … except BaseException: pass`（裸 `except:` 相同） | runner 重啟，`SystemExit` 被吞掉 |
| 迴圈內 `try: … except Exception: pass` | 停得下來 |
| socket 設 0.5 秒 timeout 後在迴圈內等待 | 停得下來 |

（2026-11-10 以 `timeout_ms=1000`、等待 1 秒直接呼叫 runner 的執行函式實測；裸 `except:` 未單獨跑，依 Python 語意。）

比上表更糟的是卡在**不釋放直譯器鎖的單一 C 呼叫**（例：回溯的 `re.findall`）：runner 自己的逾時判定、
停不下來的偵測與自行結束都要拿到直譯器鎖才能執行，所以全部不會發生，整個 runner 沒有回應，
要等平台的 liveness 探針判定失敗後重啟 container。這段時間約 2 分 20 秒（`timeout_ms` 30000）到
5 分鐘（120000），當次呼叫拿不到結果，webhook 觸發的會被重投（2026-12-03 prod 事件：
同一則 webhook 重投 5 次後進 DLQ）。

寫 action 時照做這 6 條：

1. 每個會等待的呼叫都帶 timeout，而且比這支 action 的 `timeout_ms` 短。適用自己 `import` 的
   `requests`、`httpx`、`socket`、資料庫 driver；`requests` 不帶 `timeout` 會無限期等待。
2. 不寫單次長等待。要等就切成 1 秒以內的短等待放進迴圈。
3. 不用裸 `except:` 或 `except BaseException:` 包住迴圈；要攔錯誤寫 `except Exception:`。
4. 超過 120 秒的工作切批次：每次處理一批，進度存進資料表，由前端或排程接著呼叫下一批。
5. 不寫會回溯的正規表示式。量詞套在可以吃到相同字元的分支上，遇到異常輸入會指數回溯。
   事件中的寫法是 `re.findall(br"\(([^()]*(?:\\.[^()]*)*)\)\s*Tj", data)`：`[^()]*` 也吃得下反斜線，
   跟 `(?:\\.[^()]*)*` 重疊。改成互斥的分支：`[^()\\]*(?:\\.[^()\\]*)*`。
   一次 `re` 呼叫就是上面說的單一 C 呼叫，超過 `timeout_ms` 也不會被中止。
6. 解析外部輸入前先檢查大小。上傳檔、webhook 帶來的檔案、自己下載的檔案，先看 `Content-Length`
   或檔案大小，超過上限就略過並記錄，不要先下載、解析，之後才檢查。略過後直接回傳，在逾時前結束；
   逾時的 webhook 事件會被重投，每次重投又從頭下載、解析一次。事件中 15 MB 的 PDF 已超過該 app 自訂的 12 MB 歸檔上限，
   但每次重投都先下載再跑正規表示式，5 次都卡住。

action 還在 `timeout_ms` 內執行時不會觸發重啟，但會占住一個 runner 實例（一個實例同時只跑一支 action，
實例數預設上限 2）；同 app 其他呼叫會排隊或等新實例冷啟動。這一點寫法避免不了，長任務多的 app 請用戶
向平台管理員申請調高上限。

> ⚠️ **走 `ctx.http.call` 的 action 另有一道更早的牆，跟 manifest 無關。**
> 那道是 egress 閘道的 `timeout_ms`：**預設 10000、硬上限 30000**（設定在該外部服務上，
> 不是 manifest）。到期時平台砍掉的是**整支 action**，回 `status: "timeout"`、`result: null`、
> `error: "Action 執行超時(<該服務的 timeout_ms>ms)"`——括號裡的毫秒數是**閘道的值，
> 不是 manifest 的**，兩道牆的錯誤原文同形。所以看到 `30000ms` 甚至 `10000ms`
> 都不代表 manifest 沒生效或該 republish。四道閘道上限與分辨法見 §25.4。

依權限分流（前端隱藏不算數，這裡才是強制點）：

以下只示範模組權限檢查，不含學生／客戶逐筆資料範圍。實作時仍須依已確認規格加上伺服端的資料範圍檢查；不要把可讀某模組等同於可讀全租戶資料。

```python
def execute(ctx):
    perms = ctx.user_permissions or []
    if "system.admin" not in perms and "sale.read" not in perms:
        raise PermissionError("無銷售資料讀取權限")
    rows = ctx.db.query("sale_orders", limit=100)
    ctx.response.json({"rows": rows})
```


## 8. 發布

```http
POST /api/v1/builder/apps/{app_id}/publish
{"published_assets": {}}
```

三個 query 參數（皆選填、預設 `false`；2026-09-09 prod 實打皆生效）：

| 參數 | 作用 | 什麼時候帶 |
|---|---|---|
| `confirm_removal=true` | 略過 409 `ACTION_REMOVAL`（本次發布會移除既有 action） | 用戶確認要移除該 action，且知道綁在它上面的 webhook／排程會斷 |
| `confirm_egress_gaps=true` | 略過 409 `EGRESS_NOT_READY`（外部服務／金鑰未到位） | 確定 app 用不到那個 slug（例如只剩起手式的 `_template.json` 宣告還沒清）；發布後呼叫該 slug 必失敗 |
| `auto_rollback=true` | 發布後自動跑編譯驗證，失敗退回上一版並回 422 | 想要「壞版本不會上線」的安全網；要讓用戶知道會自動退版（只驗過成功路徑） |

發布閘門順序（前一道過了才看得到下一道）：400 `INVALID_ACTION_CODE`（結構驗證）→ 409 `ACTION_REMOVAL`
→ 409 `EGRESS_NOT_READY` → 引用完整性（新引入的幽靈欄位 409、存量只 warn）。

`EGRESS_NOT_READY` 的 `gaps[]` 每項 `{kind, slug|key, message, fix, fix_url, required_role}`，
`kind` ∈ `service_missing`（租戶沒有這個 slug 的外部服務）／`service_inactive`／`unauthorized`（有服務但沒授權給本 App）／
`secret_missing`。閘門掃的是 **`actions/*.py` 字面 `ctx.http.call` slug ∪ `_template.json.required_egress`**——
動態 slug（`ctx.http.call(ep["service"], …)`）掃不到、只記 log；README 與 `actions/manifest.json` 不在掃描範圍。
起手式殘留見 §26.2；`platform-behaviors.md` §5.2／§5.3 有回應原文。

**下架一支 action 要刪 VFS 檔，改 manifest 無效。** `confirm_removal=true` 只是放行，**本身不刪任何東西**；
平台判斷 action 能不能被呼叫只看已發布 VFS 有沒有 `actions/<name>.py`，`actions/manifest.json` 沒登記照樣可呼叫
（沒登記時 `is_enabled` 預設 true；只有公開 webhook 另外要求 manifest 寫 `"webhook": true`）。同步走 PATCH、不刪遠端檔，
所以「本機刪檔＋拿掉登記＋重新發布」之後那支 action 還在線上。做法：`full_deploy(..., on_remote_only="delete", delete_paths=[用戶確認過的路徑])`
（或直接 `delete_remote_files()`）刪掉遠端檔 → 發布回 409 `ACTION_REMOVAL` → 用戶確認後帶 `confirm_removal=true` 重發。
`scripts/aigo_sync.py` 1.68.0 起偵測到遠端有本機沒有的 `actions/` 檔會在寫入前中止（`troubleshooting.md`「刪掉的 action 還能呼叫」列）。

`scripts/aigo_publish.py publish_app()` 三個參數都可帶，並在 POST 前先跑 `egress_preflight()`
把宣告、字面 slug 與已授權清單對照列出來；409 回來會把 `code` 翻成下一步，**不會自動帶 confirm**。

## 9. Shadow DOM CSS 規範

```css
/* ✅ 正確 */
:host, :root { --primary: #2563eb; }
html, :host { line-height: 1.5; }

/* ❌ 錯誤 */
:root { --primary: #2563eb; }
```

JS API 限制：confirm()→false, alert()→不顯示, prompt()→null。
容器必須：`height: 100vh; overflow-y: auto`。

**平台標識（2026-08 改版）**：舊的右下角常駐藥丸已改為**頂部滿版橫條**
「第三方應用程式｜由 AI GO 平台代管，非官方頁面」——只在每個使用者
**首次造訪**顯示 5 秒後自動消失（per-slug 記在 localStorage），
`pointer-events: none` 不吃點擊。App 不再需要為它避讓右下角；
但**不要嘗試用 CSS/DOM 蓋掉或移除它**——平台有 MutationObserver 自癒
（移除會掛回、竄改樣式會整體重設），這是明文防護面。

## 10. VFS 注入規範

- 每次注入必須提供完整的檔案內容（raw string）
- 禁止字串拼接或模板佔位符
- 禁止 `// ... 省略` 之類的佔位

**路徑會在寫入前正規化（2026-08 起）**：

- 非法路徑直接 **400 `無效的檔案路徑`**（不再靜默寫入髒 key）：
  含 `\` 反斜線、以 `/` 開頭、含 `..` 段、normalize 後為空
- 大小寫自動折疊三處：首段 `Actions/`→`actions/`、第二段 `_Shared/`→`_shared/`、
  副檔名 `.PY`→`.py`；其餘路徑段大小寫不動
- `actions/./foo.py` 與 `actions/foo.py` 視為同一檔（last-wins 合併，不再分叉）

action 路徑約定不變：`actions/**.py` 是可呼叫 action（`action_name` = 去前綴去副檔名，
如 `sub/x` ↔ `actions/sub/x.py`）；`actions/_shared/**.py` 是共用模組——
**不是 action**，不要求 `execute(ctx)`、不可用 action_name 呼叫。

## 11. 自建表 API

自建表是**租戶級**的真實 Postgres 表，端點前綴 `/api/v1/data-center/`。
建表／改結構需 `datacenter.schema_write`（2026-08 起，`system.admin` 直通）；
**刪表／刪欄仍限 `system.admin`**；記錄 CRUD 需 `builder.access`。
app（含 Server Action 的 `ctx.db`）要讀寫某張自建表，**先替 app 登記資料引用**（`POST /api/v1/refs/apps/{app_id}`），
否則回「自建表不存在」（`data-center.md` §7）。

**完整規格見 `data-center.md`**——型別、配額、兩段式刪除、SDK 用法都在那裡。

> `POST /api/v1/data/objects/batch` 是**已退場的 CustomObject**，不是自建表。
> 見 `CONTEXT.md` 的術語區分。

## 12. Storage API

- POST `/api/v1/ext/storage/upload`（multipart/form-data）
- GET `/api/v1/ext/storage/url?path={path}`
- GET `/api/v1/ext/storage/list?folder={folder}`
- DELETE `/api/v1/ext/storage/file?path={path}`

需 Custom App Token (`window.__APP_TOKEN__`)。單檔 100MB 上限。
檔案落在 `{tenant_id}/{custom_app_id}/…` 前綴下，讀寫都被鎖在本 app 前綴內；
簽章 URL 有效 1 小時，**存 path 不存 URL**（同 `data-center.md` §6 的 key 原則）。

**光看端點不會知道的坑**（核自平台 `docs/integrations/custom-app-storage.md`，2026-09-04）：

| 現象 | 實情 |
|---|---|
| `413` | **兩個來源**：端點自己「檔案超過上限」（單檔 100 MB）；全域 body 上界「請求內容超過上限」（整包依入口：`POST /api/v1/storage/upload` **103 MiB**、`/ext/storage/upload` 與 `/open/storage/upload` **109 MiB**，非上傳端點 96 MiB，body 帶 `limit_bytes`）。都是零物件、重送同一份永遠不會過 |
| `401` 立刻回、body 沒被讀 | 2026-09-04 起（#1441）token 簽章／到期在**讀 body 之前**就驗——token 過期不必先送完 100 MB；換新 token 重送安全 |
| `403「無權存取此路徑」` | `path`／`folder` 正規化後逃出 `{tenant}/{app}/` 前綴（含 `..`、絕對路徑、NUL），四條端點一律 403（2026-09-02 起，#1371）。**自己拼過 `/../` 的呼叫端從這版起會壞**——folder 只用不含 `/`、`..` 的簡單名 |
| `list` 看不到剛傳的檔 | `list` **非遞迴**（只列一層），且 `upload` 會清洗 `folder` 而 `list` 不清洗——對帳要帶**送出時同一個** `folder` |
| `GET /url` 404 | 「這個 key 上沒有物件」——是第二條對帳路徑，不是認證擋掉；`DELETE /file` 冪等，不存在也回 200 |
| key 太長 4xx | 最終 key（前綴＋uuid＋副檔名）≤ **1024 bytes UTF-8**，中文一字 3 bytes；輸入問題，重試無用 |
| `url` 取不到 | 回的是 `""`（S3）或裸 key（本機），**不是 `null`**——判斷用 falsy |
| `400` | 不只路徑過長：multipart 解析層也回 400（`Too many files.` 門檻 1、`Too many fields.` 門檻 8）——**讀 `detail`**，不要一律當「縮短 folder」 |
| `500` | 兩個來源後置條件相反：相依層 500＝端點沒跑、**一定沒寫入**；端點自己的「上傳失敗」＝物件狀態未知、要對帳。看 `detail` 分辨 |
| `path` 給相對路徑（`e2e/x.txt`）回 403 | **`path` 一律用 upload／list 回的完整 key**（`{tenant}/{app}/…` 開頭）；相對路徑會被判成逃出前綴 → 403「無權存取此路徑」，不是 404 |
| 用 `POST /app-scoped-token/{id}` 的 token 打這組端點回 401「無效或已過期的 Token」 | 這組端點認的是 **app 使用者 token**（external app 自助註冊／登入的 `access_token`，或 bundle 注入的 `__APP_TOKEN__`），不是 app-scoped token（2026-09-08 實打） |

2026-09-08 prod 實打（external app 終端使用者 token）：upload 200 回 `{path, url}`（S3 簽章 URL）；
`list?folder=e2e` 回 `{folder, files:[{name, path}], count}`；不帶 folder 的 `list` 看不到子資料夾的檔
（非遞迴）；`url?path=../../x` 與 `list?folder=..` 皆 403；`DELETE` 回 200 `{status: deleted}` 且重刪仍 200；
刪後 `GET /url` 404「檔案不存在」。

### 12.1 遷移情景：從本地把歷史檔案搬進 Storage（★ 憑證是關鍵）

- ⚠️ **`POST /api/v1/storage/upload`（登入 session＋`files.access`）不能用來遷
  app 檔案**——它把 key 落在 `files/{tenant}/…` 命名空間，與 `/ext/storage` 的
  `{tenant}/{app}/…` 錯開，**app 執行期讀不到**（原始碼核對，結構性不互通）。
- 可行路依 access_mode 分：
  - **external app**：本地腳本先走 custom-app-auth 登入（§14）取得
    custom_app_user token，再打 `/ext/storage/upload`——全自動可行
  - **internal app**：目前**沒有全自動本地路**。
    `POST /api/v1/app-scoped-token/{app_id}`（平台 JWT 換 app 憑證）端點已部署
    但旗標未啟用（2026-09-02 prod 實測回 501「app-scoped token 未啟用」，
    啟用後即為正解）。現況替代：
    ① 在 app 內佈一頁一次性「檔案匯入」UI，由用戶在瀏覽器內批次上傳
    （runtime 有 `__APP_TOKEN__`）；
    ② 用戶從已開啟的 app 頁面取出短效 `__APP_TOKEN__` 交本地腳本一次性使用
    （token 短效、用完即棄、不落檔不進 log）
- 上傳完成後把回傳的 `path` 寫回資料列（取代原系統的檔案 URL），
  顯示面每次用 `GET /ext/storage/url` 換短效 URL
- 圖片欄位（自建表 `image` 型別）**不走本節**——它有自己的上傳端點與 10MB 限制
  （`data-center.md` §6）
- Hosted App 不走本節：它的 Storage API 是 `/open/storage/*`（容器內 `AIGO_API_TOKEN`，回 `file_id`；
  平台 v1.16.0 起，2026-10-02 prod 實打），授權、端點與坑見 `hosted-apps.md` §5.2，遷入見 §7.1。
  檔案只對上傳它的那支 app 可見，所以 Custom 與 Hosted 混合方案（`hosted-apps.md` §5.1）**不能共用同一批檔案**——
  由一邊負責上傳／讀取，另一邊經它轉手

## 13. Runtime 全域變數

**注入條件依模式而異**，不是每個變數在每種模式都有值：

| 變數 | 說明 | internal | external | 匿名 |
|------|------|:-:|:-:|:-:|
| `window.__APP_TOKEN__` | JWT Token | ✅ | ✅ | ✅ |
| `window.__APP_SLUG__` | App slug | ✅ | ✅ | ✅ |
| `window.__APP_ID__` | App UUID | ✅ | ✅ | ✅ |
| `window.__API_BASE__` | API 基底 URL | ✅ | ✅ | ✅ |
| `window.__CUSTOM_APP_ROOT__` | Shadow DOM 掛載點（`main.tsx` 用） | ✅ | ✅ | ✅ |
| `window.__USER_ROLES__` / `__USER_PERMISSIONS__` | 權限快照 JSON 字串（`user.ts` 用，見 §6） | ✅ | ✗ | ✗ |
| `window.__IS_EXTERNAL__` / `__AUTH_TYPE__` | 是否為 External 模式 | ✗ | ✅ | — |
| `window.__IS_AUTHENTICATED__` / `__PUB_API_BASE__` | 匿名渲染標記（恆為 `false`）與 /pub 基底 | ✗ | ✗ | ✅ |

> ✗ 代表**該變數根本沒被注入**（讀到 `undefined`），不是 `false`。所以判斷一律寫
> `!!(window as any).__IS_EXTERNAL__`；也**不能**拿 `__IS_AUTHENTICATED__` 當「是否已登入」，
> 它只在匿名渲染出現且恆為 `false`。
> `window.__CURRENT_USER__` **不存在於任何模式**——取登入者身分請解 `__APP_TOKEN__`
> 的 JWT payload。逐項實測與程式碼核對見 `platform-behaviors.md` §10.1。

## 14. External Auth API

> **只對判進 `starter-external` 的例外 app 有意義**（進入條件：匿名頁必須留在 Custom App 內，
> `product-line-decision.md` §3 問題一）。要讓外部經銷商／客戶登入**不是**走這裡——
> 他們是租戶成員，用角色與 `access_role_ids` 分流（`member-admin.md` §0）。
> 本節只有終端使用者自助註冊／登入，**沒有邀請、預建、角色**。

端點前綴：`/api/v1/custom-app-auth/{slug}/`

- POST `.../register` → 註冊（body `{email, password, display_name}`——**`display_name` 必填**，
  少了回 422 `Field required`；成功 201 直接回 `access_token`。2026-09-09 測試租戶實打）
- POST `.../login` → 登入
- GET `.../me` → 當前用戶
- **PATCH `.../me`** → 使用者改自己的顯示名稱（2026-08 起）。
  payload 只收 `{"display_name": "..."}`（strip 後非空、≤100 字，違反 422）；
  身分由 token 決定，天然只能改自己；不撤 session
- POST `.../refresh` → 刷新 Token
- POST `.../logout` → 登出
- **POST `.../me/password`** → 使用者自助改密碼（憑 token 改自己的）
- 管理面（Builder 側，平台身分＋`builder.access`，**不是** app 使用者 token）：
  `GET /api/v1/custom-app-auth/manage/{app_id}/users` 列出、`PATCH .../users/{user_id}`
  改 `is_active`／`display_name`／`email`／重設 `password`（重設不驗舊密碼、撤銷該人全部 session）、
  `DELETE .../users/{user_id}`。這是「停用／清理自助註冊帳號」的入口，仍**不是**邀請或角色

Auth SDK：`window.__auth__.login()`, `.register()`, `.logout()`, `.getToken()`

**終端使用者的入口連結**就是 app 的執行期網址（`platform-behaviors.md` §6.2 external 那兩列）——
他們不是租戶成員，沒有 `/app-login/{slug}`、也不走邀請；登入頁由 app 自己用 `__auth__` 做。
給客戶的連結一律是**正式版**（`/ext-runtime`），`version-test` 那條要 `?preview_token=` 且只給開發者。

### 14.1 邀請平台使用者直達 App（internal app 的成員邀請）

> 批次邀請、角色 CRUD、`access_role_ids`、四個邊界與 403 解讀的完整 playbook 在 `member-admin.md`；
> 本節只留 app 內「邀請按鈕」要知道的契約。

邀請成員時**指定落點**，受邀者完成註冊後直接進 App（不指定會落到 dashboard）：

```http
POST /api/v1/members
{"name": "...", "email": "...", "role_ids": [roleId],
 "redirect_url": "/app-login/{slug}",
 "send_email": true}
```

- 需 **`hr.member_manage`** 權限——只有 `builder.access` 會 403，UI 要顯式處理，
  不要讓邀請按鈕靜默失敗
- `redirect_url` 是 fail-closed 白名單（422）：站內路徑、前綴限
  `/app-login/`、`/runtime/`、`/customApp/`、`/builder/`、`/dashboard/` 等；
  **純 ASCII `[A-Za-z0-9/._~-]`**——slug 含中文或空白的路徑組不出合法落點；
  不可含 `?`／`#`、≤256 字
- `POST /members/{id}/resend-invite` 同樣支援；重寄時省略 `redirect_url`
  會沿用該成員上一張邀請的落點（重寄是冪等修復動作）
- `send_email=false` 時平台不寄信，呼叫端要自己轉交回應裡的 `chat_invite_link`，
  且受邀者註冊多一道信箱驗證；此時回應的 `id`／`user_id` 是 **`null`**（2026-09-08 實打）——
  受邀者註冊前沒有成員列，UI 不要拿回應的 `id` 去做後續操作

## 15. 匿名存取 API（/pub/* 端點）

> **定位**：`/pub` 適合 external app 的**少數公開頁**（對外表單、查詢頁、
> 分享檢視），**不適合承載整個公開站**——官網、電商 storefront 這類
> 「公開 web 資產」需要自有網域與 SEO，該走 Hosted App
> （`migration-workflow.md` §2.1 問題二的面向分流）。

啟用條件：`allow_anonymous_access=true` + `is_public_readable=true` **＋ 平台核可**（見下）

- GET `/api/v1/pub/data/{slug}/objects`
- GET `/api/v1/pub/data/{slug}/objects/{table}/records`
- POST `/api/v1/pub/proxy/{slug}/{table}/query`

Rate Limit：120 次/分鐘 per IP。

### 15.1 ★ 開旗標不等於能對匿名服務：還要平台核可（2026-09 起）

匿名對外服務資格由**平台**核可（濫用防治），租戶端只能**申請**。三態在 Builder 的
App 設定「存取」區塊看得到，也對應 app 物件的兩個唯讀欄位：

| 狀態 | `anonymous_access_requested_at` | `anonymous_access_approved_at` | 匿名訪客看到 |
|---|---|---|---|
| 未申請 | null | null | 與「App 不存在或尚未發布」**逐字相同的 404**（刻意同形，不洩漏存在性；發終端使用者憑證的 auth 入口回的字串是「App 不存在」——同 404、字串不同，判斷用狀態碼不要比字串） |
| 已送出申請 | 有值 | null | 同上 404 |
| 已核可 | 有值 | 有值 | `/pub/*` 正常服務 |

- 申請端點：`POST /api/v1/apps/{app_id}/anonymous-access-request`（需 `builder.manage_access`，
  且屬**擁有者層**：只有建立者或 `system.admin` 能送；協作者呼叫回 404，與查無 app 同形）。
  **先把 `allow_anonymous_access=true` 存檔、再送申請**（UI 也是這個順序，旗標沒存按鈕不亮）。
  冪等：重送不覆寫首次時間，回 `{requested: true, requested_at}`；核可欄與核可人**不回給租戶**
- 核可由平台營運在 ops console 操作，**沒有 SLA、也不會自動通過**；申請後把狀態告訴用戶，
  請他們聯絡平台，**不要**拿「/pub 回 404」去查 slug 或重建 app
- 同形 404 不只擋無 token 的匿名請求：**app 使用者 token（外部自助註冊帳號）同樣被擋**——
  核可前 external app 的終端使用者登入後也載不出資料。開發者用租戶身分預覽自己未核可的 app
  **不受影響**（那是正當流程），所以「我測都正常、用戶說 404」正是這個狀態
- 核可後撤銷也是平台側動作；被撤銷回到同形 404
- `internal` 開不了匿名（400「Internal App 不支援匿名存取」），本節只對 `external`／`self_built`
- 2026-09-08 prod 實打（測試租戶）：external app 發布＋開旗標後，`GET /builder/apps/public/{slug}`
  與 `GET /pub/data/{slug}/objects` 都回 404 `{"detail": "App 不存在或尚未發布"}`，與不存在的 slug
  **逐位元組相同**；申請兩次 `requested_at` 相同；app 物件回 `requested_at` 有值、`approved_at` null、
  **沒有** `requested_by` 欄位；申請後公開端點仍 404

## 16. 套件管理

### 16.1 前端（bundle）

Runtime 內建（`frontend/src/lib/appRuntime.ts` 的 IMPORT_MAP，一律釘精確版，不是浮動範圍）：
react 18.3.1、react-dom 18.3.1、react-router-dom **7.18.4**、lucide-react 0.468.0、react-hot-toast 2.4.1。
react-router-dom 是 **v7**，照 v7 文件寫路由碼：`HashRouter`／`Routes`／`Route`／`useNavigate`／`Link`
照用；v6 的 `json()`／`defer()` 已移除，型別名稱也與 v6 不同。
不支援：CSS Modules, Tailwind, styled-components, @mui/material, 動態 import, Node.js 原生模組

### 16.2 Python action 依賴：`actions/requirements.txt`（per-app wheelhouse）

Action 可以用第三方 Python 套件了。宣告檔是 VFS 內的 **`actions/requirements.txt`**，
Builder UI 對應「套件」面板（用面板儲存會清掉檔案裡的註解）。

**格式（違反 → 422，code 為 `WHEELHOUSE_*`）**：

- 只收 **`name==version`** 精確 pin，可帶 extras（`requests[socks]==2.32.3`）
- 空行與整行 `#` 註解忽略；**拒絕** option 行（`-r`／`--index-url`）、URL、`git+`、
  範圍運算子（`>=`、`~=`、`*`）
- 最多 **20 行**；解出的 wheel 合計 ≤ **80 MiB**；解析逾時 **90 秒**

**硬限制：目標平台固定 aarch64 / manylinux / cp312、`--only-binary :all:`**——
沒有預編譯 aarch64 wheel 的套件（要現場編譯的）用不了，解析階段就會失敗
（`WHEELHOUSE_RESOLVE_FAILED`），不是部署後才炸。

**時機與行為**：

- 存檔只寫 VFS；**解析只在試跑（try-run）與發布時發生**。發布解析失敗回 422，
  不會發出缺套件的版本
- 有 pin 時試跑改走**專屬 draft runner**（不再是共享 dev-runner），
  冷啟最長約 **60 秒**——第一次試跑看到 `draft runner not ready` 是在等冷啟，不是壞了
- **執行期仍禁止 `pip`**：runtime 內不能動態安裝，一切依賴都要進 requirements.txt
- 安裝失敗的版本不會帶病上線（runner 直接起不來），症狀是 action 全面逾時
  ——先檢查 requirements.txt，而不是改 action 邏輯

## 17. 常見問題速查

| 問題 | 解法 |
|------|------|
| 白屏 | 檢查 main.tsx 掛載和 App.css import；console 有 `Cannot access 'X' before initialization` → 自家碼的 TDZ，compile 不驗型別，發布前跑 `aigo_typecheck.py` → `troubleshooting.md` |
| 路由不動 | HashRouter，非 BrowserRouter |
| 無法捲動 | Layout height:100vh + overflow-y:auto |
| CSS 變數無效 | :host, :root 雙選擇器 |
| db.update 400 | {"data": {...}} 包裝 |
| 401 | Token 過期，重新登入 |
| 404（VFS 寫入、還原、升級模板） | 可能是「不是這支 app 的管理者」：持 `builder.publish` 但非管理者的存檔被拒仍回 404，只留 log 事件 `custom_app_save_denied` → 先看 `GET /builder/apps/{id}` 的 `is_manager`（§4） |
| 409 | VFS 版本衝突，重新 GET |
| 423 | 有待審核發布，等待/取消 |
| Action 連不到第三方 API | 讀回傳 status/error：raw httpx 直連必 timeout → 改 `ctx.http.call`；多為 slug 未註冊 EgressService → §25 |
| 使用者看到「App 已載入但沒有顯示任何內容」banner | 平台的空渲染偵測：掛載後 8 秒 Shadow root 全空就回報 runtime error。啟動先渲染 skeleton，別讓長 API 擋住首次渲染 → `platform-behaviors.md` §11 |
| 畫面停在載入中不動、或一進頁面就顯示「沒有資料」 | 沒有分出四態：`catch` 只 `console.error`、或拿 `[]` 當初始值兼當載入中 → §30 |
| 按一次建出兩筆、或開了兩張簽核單 | 送出中沒鎖按鈕 → §30.3；命中簽核的 pending 不可重試 → §24.2 |
| 想用第三方 Python 套件 | `actions/requirements.txt` 精確 pin → §16.2 |
| 某張表沒有 `tenant_id`，是 bug 嗎？ | **不是**，租戶隔離也沒失效。除了自帶 `tenant_id`，還有欄位別名 / 父表歸屬 / 全域表三種形態 → §20.3。不要自己補 `WHERE tenant_id` |

## 18. 核心策略：app_domain 標籤

### 概念

每個 Custom App 在寫入預設表（Data Reference）時，必須在 `custom_data` JSONB 中標記 `app_domain`，
用於標識該筆資料由哪個 App 建立，實現多 App 共用同一張表但資料隔離。

### 格式

- snake_case，如 `patent_os`、`crm_leads`、`inventory_mgr`
- 記錄在 `.aigo/config.json` 的 `app_domain` 欄位

### 寫入規範

所有 `db.insert()` 和 `db.update()` 呼叫，payload 的 `custom_data` 中必須包含：

```json
{
  "custom_data": {
    "app_domain": "<config 中的值>",
    "...其他欄位": "..."
  }
}
```

### 讀取規範

讀取預設表資料時，應用 `app_domain` 過濾，僅處理本 App 建立的資料。**在伺服器端過濾**：
`POST …/proxy/{app_id}/{table}/query` 的 `filters` 支援 JSONB 運算子 `jsonb_eq`／`jsonb_ne`
（value 為 `{key, value}`）與 `jsonb_contains`（value 為 JSON 物件），四條 proxy 面
（internal／ext／open／pub）共用同一支 `_build_filter_clause`：

```json
{
  "filters": [
    {"column": "custom_data", "op": "jsonb_eq", "value": {"key": "app_domain", "value": "<APP_DOMAIN>"}}
  ],
  "limit": 1000,
  "offset": 0
}
```

前提：`custom_data` 必須在該表引用（`/refs`）的 `columns` 內，否則回 400「未授權的篩選欄位」；
鍵名只收 `[A-Za-z_][A-Za-z0-9_]*`，value 一律以字串比對（`->>`）。

兩個 SDK 限制（2026-11 核對）：
- `db.ts` `queryAdvanced` 的 `FilterCondition.op` 型別**未列**三個 jsonb 運算子
  （`frontend/src/constants/sdkTemplates.ts` 的 `interface FilterCondition`）——
  要自己 `fetch` proxy 端點，或在 app 內把 `op` 斷言成寬型別再傳。
- Server Action 的 `ctx.db.query(table, **filters)` 只會把 kwargs 轉成 `eq`
  （`action_context.py`），下不了 jsonb 篩選；action 內要照 `app_domain` 篩時，
  取回後在 Python 過濾，或改由前端打 proxy 端點。

取回後過濾只當備案：

```typescript
const myRecords = allRecords.filter(
  r => r.custom_data?.app_domain === APP_DOMAIN
);
```

> ⚠️ 不論哪一種，DB Proxy 單次最多 **1000 筆**（`PROXY_MAX_LIMIT`，GET `le=1000`、POST
> `min(limit, 1000)`，四個入口統一）。表裡資料可能超過 1000 筆時，
> **必須用帶唯一鍵排序的 `offset` 迴圈取完**——見 `platform-behaviors.md` §1.2、§1.3。
> 這也是為什麼要被排序／分頁的維度應該放**原生欄位**，不要只存在 `custom_data` 裡。

### 實例

```json
{
  "name": "AI溢流防護裝置",
  "custom_data": {
    "app_domain": "patent_os",
    "case_no": "IP-E2E-FULL-001",
    "status": "待檢索",
    "country": "TW",
    "patent_type": "發明",
    "inventor": "王大明、李小華"
  }
}
```

## 19. 資料承載體總決策（★ SSOT——所有分流指引以本節為準）

平台可用的資料承載體有**四種**＋一種已退場：**預設表原生欄位／預設表延伸欄位（EAV）／
預設表 `custom_data` JSONB／自建表（重用加欄或新建）**；CustomObject 已退場僅存量維護。
`dev-rules.md` 規則 18、§22 遷移映射、`migration-workflow.md` §2.4 的分流都是本節這棵樹的投影
——彼此如有出入，以本節為準。

**直接開發與現有應用遷入用同一棵樹**，只是輸入不同：直接開發的輸入是需求分析的
資料表清單；遷入的輸入是外部 schema 的映射表——判定邏輯完全一致，不因「這是搬進來的」
就放寬。

### 決策樹（表級 → 欄位級）

```
一個資料需求（新功能的表／欄位，或遷入映射中的外部表／欄位）
│
├─ 表級：平台有沒有同語意的實體？（案件追蹤→商機、往來機關→客戶、交付物→里程碑、待辦→活動…
│        先用業務語言查 default-table-lookup.md §2 ＋ Meta API 標題；新建與遷入同一問，
│        舉證責任在「為什麼不用預設表」）
│   ├─ 有 → Data Reference 軌：把該預設表加入引用；每個欄位進下面「欄位級」
│   └─ 沒有（查過查表與 Meta 仍無，並把對照結果寫進資料承載表）→ 自建表軌：
│       租戶已有語意相同的自建表？
│       ├─ 有 → 重用；欄位不足 → 加實體欄位（data-center.md §7）
│       └─ 無 → 新建自建表（建表規格 → 用戶確認 → POST /data-center/tables）
│
└─ 欄位級（只有預設表需要走這段；自建表缺欄一律加實體欄位）：
    原生欄位語意對得上？ → 原生欄位（永遠優先）
    對不上 → ★ 第一問：**這個 app 執行期要讀或寫這個欄位嗎？**
    ├─ 要（前端顯示、帶進表單、action 計算…）
    │   → custom_data JSONB，或整個實體改走自建表
    │     （★ **延伸欄位在 app 執行期取不到值**——action 打 EAV 端點 401、
    │      前端要 builder.access；四條通道全斷見 data-center.md §10）
    └─ 不要（只在資料中心 UI 由管理者維護、給平台功能／報表看）
        ├─ 租戶級正式欄位（要型別驗證、資料中心 UI 可見可管理）
        │   → 延伸欄位（EAV，data-center.md §10；ctx.db／db.ts 不回傳其值）
        └─ app 私有標記（app_domain 恆在此）、暫時性、鬆散擴充
            → custom_data JSONB（標記規範見 `dev-rules.md` 規則 19）
```

回答「這個欄位／這份資料放哪」時，各軌的適用條件都講一句，並說本案為什麼不選其他軌（`dev-rules.md` 規則 18 同一句）：原生欄位語意對得上就用原生欄位；app 執行期要讀寫 → `custom_data`，或整個實體改走自建表；延伸欄位只給 app 不讀、管理者在資料中心維護的欄位；平台沒有同語意實體才自建表。

### 決策流程（動手前的盤點順序）

1. **先盤點兩邊**（★ 兩邊都不可跳過）：
   - `GET /api/v1/data-center/tables` — 租戶既有自建表
   - **預設表語意對照**：每個實體用業務語言查 `default-table-lookup.md` §2，再用 Meta API 看標題
     （`aigo_data.py meta tables --source erp --grep`）。`GET /api/v1/refs/available-tables`（§20.1）
     只是表名清單、`comment` 實務上為空，不能當語意來源。結果寫進資料承載表（SKILL.md Phase 1.5 第 3 項）
2. 既有自建表語意相同 → **直接重用**，不要新建；重用的表**欄位不足 → 加實體欄位**
   （`data-center.md` §7），不要因缺欄就另建表或把結構化欄位塞進 json 欄
3. 對候選預設表查欄位（§20.2，**欄位有無只認引用面 columns**），確認權限是否足夠；
   缺欄位時依決策樹的欄位級分流——**app 要讀寫的欄位**用 `custom_data` JSONB 或改走自建表、
   只在資料中心 UI 維護的租戶級正式欄位才用**延伸欄位**（EAV，`data-center.md` §10）
   （預設表本體不可加實體欄位）
4. 每張表／每個欄位走上面的決策樹定案
5. 走 Data Reference → 把表加入引用（引用狀態一律以 `GET /api/v1/refs/apps/{app_id}` 為準，
   **不要看 `db.json`**，見 `platform-behaviors.md` §6）。
   可用 API `POST /api/v1/refs/apps/{app_id}`（`builder.access`，
   body `{table_name, columns[], permissions[]}`），或引導用戶到 Builder 後台操作
   走自建表 → 產出建表規格交用戶確認，再 `POST /api/v1/data-center/tables`；
   **建好（或決定重用既有自建表）後，同樣要替 app 登記引用**——用同一支 `POST /api/v1/refs/apps/{app_id}`
   （Builder「待允許的資料表」只在被擋下之後才有那一列，是事後補救，不能事前登記）。
   REST 與資料中心 UI 建表都不會自動登記（Builder AI 建表、套用模板才會）；沒登記，`ctx.db` 會回「自建表不存在」（`data-center.md` §7）

### 選擇矩陣（速查——結論與決策樹一致）

| 條件 | 選擇 | 說明 |
|------|------|------|
| 平台有同語意的實體（`default-table-lookup.md` §2 或 Meta API 命中） | **Data Reference** | 與平台功能共用同一份資料；舉證責任在「為什麼不用」 |
| 租戶已有語意相同的自建表 | **重用該自建表** | 自建表跨 app 共用，重複建 = 資料分裂 |
| 重用的自建表缺欄位 | **加實體欄位** | `data-center.md` §7；不要另建表或塞 json |
| 平台沒有同語意實體（查過查表與 Meta 仍無，理由已寫進資料承載表） | **自建表** | 真實資料表、真外鍵、200 張配額 |
| 需要真正的關聯完整性（刪除被引用列要被擋） | **自建表** | relation → 自建表會建真 FK（但**沒有 cascade**，`data-center.md` §3） |
| 需要唯一約束／冪等寫入／併發防線 | **自建表 unique 欄** | 預設表**沒有**唯一約束可用；需要冪等的預設表寫入要先在自建表搶錨點（§23.9） |
| 自建表要指回預設表實體（遷入案的 `user_id` 等） | **`text` 存 UUID** | relation → 預設表只有部分表可用、無法事先查（`data-center.md` §3）；規劃時一律當不支援 |
| 預設表缺欄位，且 **app 執行期要讀寫它** | **`custom_data`**，或整個實體改走自建表 | ★ 延伸欄位在 app 內取不到值（`data-center.md` §10 通道表） |
| 預設表缺「租戶級正式欄位」，且**只在資料中心 UI 維護、app 不讀** | **延伸欄位** | EAV overlay；讀寫走獨立端點、需 `builder.access`（`data-center.md` §10） |
| app 私有標記、臨時、鬆散、不值得定義欄位 | **預設表 `custom_data`** | 免定義成本；`app_domain` 恆在此 |

### 入口情景對照（同一棵樹的三個入口）

| 情景 | 輸入 | 走法 |
|------|------|------|
| 直接開發新功能 | Phase 1.5 需求分析的資料表清單 | 每張表／欄位直接走決策樹 |
| 現有應用遷入（Custom App） | `migration-workflow.md` §2.4 的映射表 | 外部每張表／欄位經映射走**同一棵樹**；映射未經用戶確認不得匯入（§2.5 閘門） |
| 現有應用遷入（Hosted App） | 同上 | 其他平台功能要讀的資料**分流結果相同**，存取改走 Open Proxy；只有 Hosted 自己用的資料，租戶有專屬資料庫時放專屬資料庫（`hosted-apps.md` §7.1、§7.2）。原 DB 切換後不再使用 |

### 禁止項（不進決策樹的選項）

- **CustomObject**（`data.json`／`listRecords`／`ctx.db.query_object`）——已退場，
  存量維護、新需求禁用（`CONTEXT.md`、`data-center.md` §8）
- **app 內自建使用者／角色表**——身分與權限沿用平台（`dev-rules.md` 規則 23）；
  遷入專案的 users 表走 `project_deconstruction_template.md` 的認證映射
- ★ **不是資料層的東西**（強制；「寫得進去」不等於「可以放」）：

  | 東西 | 為什麼不行 | 改放哪 |
  |---|---|---|
  | **runner 本機檔案**：action 用 `open()` 寫 `.json`／sqlite／pickle 當輕量 db | runner **不擋寫檔**——語言級沙箱已整個拆掉（`infra/runner/runner/sandbox.py` 檔頭：白名單 import／builtins 限制／黑名單全移除，隔離只剩 pod＋NetworkPolicy）；`/tmp` 是 1 GiB `emptyDir`、`/var/tmp` 也可寫，只有 `/app` 因 uid 65532 寫不進。但 emptyDir 隨 pod 消失：已發布 runner 預設縮到零（§28）、每次 publish 換新 revision，檔案都清空 | 自建表（決策樹）。一次請求內的暫存檔可以用 `/tmp`，請求結束就當它不存在 |
  | **程序內全域變數／module-level cache** 當狀態 | 同一顆 pod 連續呼叫看得到（實測 pid 不變、計數累加），縮零與重部署就歸零 | 自建表；跨請求快取一律不做、每次重算（§23.9 的 Loader 只限一個請求範圍） |
  | **前端 `localStorage`／IndexedDB** 存業務資料 | 只在該瀏覽器、該裝置；換機或清站台資料就沒了，其他人也看不到 | 自建表／`custom_data`；localStorage 只放 UI 偏好（§9 首訪提示那種 per-slug 記憶） |

  **為什麼開發期測不出來**：`use_dev=true` 的試跑跑在**租戶共用的 dev-runner**（一顆 pod、
  同租戶所有 app 共用；實測連續跑兩天多沒換過 pid），檔案會一直在——A app 寫的 B app 還讀得到。
  上線後走 per-app runner 才開始消失，症狀是「打開是舊數字」「資料隔一陣子回到初始值」
  「count 從頭數」，與規則 31 同一類「開發時測不出來、上線就爆」。
  （2026-09-13 測試租戶實打：探針 action `open()` 寫 `/tmp` 連跑三次 count 1→2→3、
  sqlite rows 累加到 3、`httpx`／`requests`／`subprocess` 全部 importable；已發布 runner
  縮零後 `/tmp` 消失這一點是從 operator `resources.go` 的 emptyDir 掛載推出，未實打）

### 兩軌的關鍵差異

| | Data Reference | 自建表 |
|---|---|---|
| 歸屬 | 引用平台既有表 | 租戶自有的新表 |
| 跨 app | 共用，靠 `app_domain` 區分來源 | 共用，**不需要也不該用** `app_domain` |
| 外鍵 | 無原生 FK | relation → 自建表**有真 FK** |
| 建立方式 | Builder 後台加入引用 | `POST /data-center/tables`（需 `datacenter.schema_write`）＋**登記引用**（Builder AI 建表、套用模板才自動登記） |
| 怎麼盤點 | `GET /refs/apps/{app_id}`（**不是** `db.json`，那個恆為 `{}`） | 租戶有哪些：`GET /data-center/tables`（租戶級，不在 VFS）；這支 app 引用了哪些：`GET /refs/apps/{app_id}` |

### 預設表常見結構

預設表通常包含以下標準欄位：

| 欄位 | 型別 | 說明 |
|------|------|------|
| `id` | UUID | 主鍵 |
| `name` | VARCHAR | 名稱 |
| `active` | BOOLEAN | 啟用狀態 |
| `description` | TEXT | 描述 |
| `custom_data` | JSONB | **App 擴充資料**（app_domain + 自訂欄位） |
| `user_id` | UUID | 負責人 |
| `customer_id` | UUID | 客戶 |
| `stage_id` | UUID | 階段 |
| `created_at` | TIMESTAMP | 建立時間 |
| `updated_at` | TIMESTAMP | 更新時間 |

## 20. Data Reference 探索 API

用於在開發規劃階段（Phase 1.5）探索所有可用的預設表，決定哪些表適合作為 Data Reference。

### 20.1 查詢可用資料表清單

```http
GET /api/v1/refs/available-tables
Authorization: Bearer {access_token}
```

功能：列出資料庫中所有目前可以被 Custom App 引用的資料表名稱與備註。自動排除系統敏感黑名單表。

> ⚠️ **`comment` 實務上是空字串**（2026-09-09 核自原始碼：它取資料庫的表註解，平台的業務表沒有宣告；
> issue #53 實查 359 張全空）。下面回應範例裡的備註是理想樣貌，**不要拿本端點做語意判斷**——
> 表的中文標題與功能區在 Meta API（`GET /api/v1/data-center/meta/tables`，
> `aigo_data.py meta tables --source erp`），業務語言的索引在 `default-table-lookup.md` §2；
> 本端點只用來確認「引用面有沒有這張表」。

權限限制：帳號必須擁有 `builder.access` 權限。

回應範例：

```json
[
  {"name": "customers", "comment": "客戶/夥伴"},
  {"name": "sale_orders", "comment": "銷售訂單"},
  {"name": "project_projects", "comment": "專案"},
  {"name": "project_tasks", "comment": "專案任務"},
  {"name": "account_invoices", "comment": "發票"},
  {"name": "product_templates", "comment": "產品模板"}
]
```

### 20.2 查詢特定資料表欄位

```http
GET /api/v1/refs/tables/{table_name}/columns
Authorization: Bearer {access_token}
```

功能：列出指定資料表下可用的欄位資訊（含欄位名稱、資料型別、是否可為 Null、是否為系統欄位）。

權限限制：帳號必須擁有 `builder.access` 權限。

★ **這一面是欄位的唯一權威**。`GET /data-center/meta/tables/{key}` 的 `fields` 是給 Workspace
grid／表單用的**策展白名單**，實體表有、白名單未列的欄位不輸出（`hr_employees`：Meta 20 欄
vs 引用面 42 欄，缺的正是戶籍／通訊地址那批）。判「平台有沒有這個欄位」只看本端點，
Meta 面只用來讀中文標題與值域——理由與逐表落差見 `default-table-lookup.md` §0（issue #70）。

回應範例：

```json
[
  {"name": "id", "type": "UUID", "nullable": false, "is_system": true},
  {"name": "tenant_id", "type": "UUID", "nullable": false, "is_system": true},
  {"name": "name", "type": "VARCHAR(255)", "nullable": false, "is_system": false},
  {"name": "email", "type": "VARCHAR(255)", "nullable": true, "is_system": false},
  {"name": "phone", "type": "VARCHAR(50)", "nullable": true, "is_system": false},
  {"name": "custom_data", "type": "JSONB", "nullable": true, "is_system": false},
  {"name": "created_at", "type": "TIMESTAMP", "nullable": false, "is_system": true},
  {"name": "updated_at", "type": "TIMESTAMP", "nullable": false, "is_system": true}
]
```

欄位說明：

| 欄位 | 說明 |
|------|------|
| `name` | 欄位名稱 |
| `type` | 資料型別（UUID, VARCHAR, TEXT, INTEGER, BOOLEAN, NUMERIC, JSONB, DATE, TIMESTAMP 等） |
| `nullable` | 是否可為 NULL |
| `is_system` | 是否為系統欄位（id, tenant_id, created_at, updated_at 等，不可手動寫入） |

> ⚠️ **這四個鍵就是全部——帶 CHECK 約束的欄位其合法值域從這裡看不到**（2026-09-02 實測）。
> 照 `type: VARCHAR` 填語意合理的值（`customer_type: "person"`）會直接 **500**
> `CheckViolationError`，回應是資料庫例外原文，不指出欄位也不列合法值。
> 值域來源有兩個，規劃匯入 payload 時**先查再寫**，不要對正式租戶試寫：
>
> 1. **Meta API** `GET /api/v1/data-center/meta/tables/{key}`（登入即可）——回傳 `FieldDef`，
>    select 型欄位帶 `options`。**2026-09-03 測試租戶實測已可用**（預設 86 張＋該租戶自建表，以實列為準）：
>    `crm_clients` 回 `customer_type ∈ [company, individual]`、`sale_orders` 回 `state`／`tax_type`／
>    `invoice_format` 的值域。⚠️ **Meta key ≠ proxy／refs 面的表名**（客戶在 Meta 是 `crm_clients`，
>    proxy 面是 `customers`）——先 `aigo_data.py meta tables --grep` 找 key 再取
>    （`references/data-operations.md` §4）
> 2. 下表——從平台原始碼 `backend/app/models` 的 `CheckConstraint` 整理（2026-09-01 main），
>    Meta API 打不到或表不在其中時用這張

#### 20.2.1 常用預設表的 CHECK 值域（核自原始碼；`customer_type` 兩值已 prod 實測 201）

| 表 | 欄位 | 合法值 |
|---|---|---|
| `customers` | `customer_type`（必填） | `company`（配 `is_company=true`）／`individual` |
| `customers` | `status` | `active`／`suspended` |
| `sale_orders` | `state` | `draft`／`sent`／`sale`／`done`／`cancel` |
| `sale_orders`、`sale_order_lines` | `invoice_status`（可空） | `no`／`to_invoice`／`invoiced` |
| `sale_order_lines` | `display_type`（可空） | `line_section`／`line_note` |
| `product_templates` | `type` | `consu`／`service`／`combo` |
| `product_templates` | `invoice_policy`（可空） | `order`／`delivery` |
| `product_templates` | `service_type`（可空） | `manual`／`timesheet` |
| `product_templates` | `expense_policy`（可空） | `no`／`cost`／`sales_price` |
| `account_payments` | `payment_type` | `inbound`／`outbound` |
| `account_payments` | `partner_type`（可空） | `customer`／`supplier` |
| `account_payments` | `state` | `draft`／`posted`／`cancel`／`reconciled` |
| `crm_leads` | `type` | `lead`／`opportunity` |
| `crm_leads` | `priority` | `'0'`／`'1'`／`'2'`／`'3'`（字串） |
| `crm_activities` | `activity_type` | `email`／`call`／`meeting`／`todo` |
| `crm_activities` | `state` | `planned`／`done`／`overdue`／`cancelled` |
| `hr_leaves` | `state` | `draft`／`confirm`／`refuse`／`validate1`／`validate`／`cancel` |
| `hr_expenses` | `state` | `draft`／`reported`／`approved`／`done`／`refused` |
| `hr_expense_sheets` | `state` | `draft`／`submit`／`approve`／`post`／`done`／`cancel` |

不在表上的欄位：先打 Meta API；再不行，把該欄留空或填 `draft` 一類最保守的值先建列，
值域確認後再 PATCH——**不要**在正式租戶用試寫法窮舉。

**必填欄**（`nullable=False` 且無預設值，如 `customers.customer_type`、`hr_expenses.employee_id`、
`project_milestones.project_id`）與**唯讀表**（`stock_moves`、`analytic_lines` 等平台獨寫表）的清單在
`default-table-lookup.md` §4——匯入 payload 缺必填欄、或寫到唯讀表，都不是值域問題，先查那裡。

> 上面的回應範例是 `customers` 這類「自帶 `tenant_id`」的表。**不是每張表都有 `tenant_id`**，
> 缺了也不代表沒保護——見 §20.3。

### 20.3 租戶邊界：不要用「有沒有 `tenant_id`」判斷

這是最容易誤判的一點。你會看到某些表的欄位清單裡**沒有** `tenant_id`，例如
`msg_messages`、`announcement_reads`、`import_mappings`、`ir_sequences`、`account_accounts`。

**這些都不是 bug，租戶隔離也沒有失效。** DB Proxy 的租戶邊界依表而定，有四種形態：

| 形態 | 邊界怎麼來 | 例子 |
|---|---|---|
| 自帶 `tenant_id` | 直接過濾（多數表） | `customers`、`sale_orders` |
| **欄位別名** | 租戶欄位存在，但欄位名是歷史欄位名 `company_id` | `ir_sequences`、`partner_banks` |
| **父表歸屬** | 子表本身無租戶欄位，靠 `EXISTS` 子查詢繞父表驗證 | `msg_messages`→`msg_threads`、`announcement_reads`→`announcements`、`import_mappings`→`import_jobs` |
| **全域表** | 平台 seed 的參考資料，全租戶共用，**刻意不過濾**；讀放行、寫 403 | `countries`、`currencies`、`account_accounts` |

上表的例子是舉例、不是窮舉，**不要拿這份清單當判定依據**（真正的依據見下面守則 2）。
（自建表不在此列，那是另一軌，見 §19。）

**兩條實作守則：**

1. **不要自己補 `WHERE tenant_id = ...`。** 邊界由 Proxy 注入，你手動補在後三種形態的表上，
   只會因為欄位不存在而直接失敗。
2. **不要因為「這張表沒有 `tenant_id`」就改用別的資料表、或自己加一層過濾。**
   平台的判定依據是後端的顯式登記表，不是欄位偵測。

> **反過來也成立**：若你查詢某張表時拿到「欄位不存在」類的 500，代表這張表未被登記為
> 上述任一形態——它不是給 App 引用的表，換一張，不要試圖繞過。

### 20.4 典型使用流程

```
Phase 1.5 實作計畫時：

1. GET /api/v1/refs/available-tables
   → 取得所有可用預設表清單

2. 對每個候選表 GET /api/v1/refs/tables/{name}/columns
   → 確認欄位結構、是否有 custom_data (JSONB)
   ★ 欄位判定只認這一步；Meta 面的 fields 是策展白名單會少欄（§20.2）

3. 決定資料架構：哪些需求用預設表、哪些用自建表（見 §19）

4. 在 AI GO Builder 後台將選定的預設表加入 Data Reference

5. 用 GET /api/v1/refs/apps/{app_id} 確認引用已包含所需的表

6. 要移除引用：DELETE /api/v1/refs/{ref_id}（ref_id 從第 5 步的清單取；204，再刪 404「引用不存在」）
   ⚠️ 不是 DELETE /api/v1/refs/apps/{app_id}/{ref_id}——那條路徑不存在，回 404「Not Found」
   （2026-09-08 prod 實打）。改欄位／權限用 PATCH /api/v1/refs/{ref_id}
```

> **重要**：`available-tables` 僅列出可用表名，實際將表加入 App 的 Data Reference 需在 AI GO Builder 後台操作。
> 加入後，該表的 schema 由 Runtime 在執行期注入；**VFS 裡的 `src/db.json` 實測恆為 `{}`，
> 不能用來確認引用狀態**——一律查 `GET /api/v1/refs/apps/{app_id}`（見 `platform-behaviors.md` §6）。

> **自建表也走同一組引用**：`/refs/apps/{app_id}` 不只給預設表。app 要讀寫的自建表同樣得登記
> （事前用 `POST /api/v1/refs/apps/{app_id}`，`builder.access`；被擋下後才可在 Builder「資料與 API 權限」分頁的「待允許的資料表」補），
> 登記後即時生效、不必重新發布。完整說明與建表路徑對照 → `data-center.md` §7「app 讀寫自建表要先登記引用」。

## 21. 架構設計理念

### 為什麼是 TypeScript + Python

TypeScript（前端）和 Python（後端 Server Action）是 AI GO 精選的開發語言組合，基於以下特性選定：

- **低出錯率與高可靠性**：TypeScript 的靜態型別系統和 Python 的清晰語法，大幅降低常見程式錯誤的發生率
- **依賴樹扁平、注入漏洞少**：靜態型別減少了動態語言常見的型別注入與未預期行為，提供更安全的執行環境
- **LLM 生成與閱讀最佳化**：這兩種語言在 LLM 訓練資料中覆蓋度最高，AI Agent 生成的程式碼品質與正確性顯著優於其他語言

因此，TypeScript + Python 最適合 **AI Coding 的新手或非技術工作者**，用來開發需要可靠性的公司內部系統。

### 為什麼資料存取走 API，不直連資料庫

- **避免結構混亂**：直接連線資料庫且 schema 可疊加時，非技術的 AI Coder 容易重複建立類似的表或欄位，造成資料結構混亂
- **通用結構先行**：AI GO 預先定義了中小企業通用的資料庫結構（預設表），涵蓋專案、客戶、銷售、會計等常見業務場景
- **擴充彈性**：同時保有自建表的自訂擴充能力（租戶級真實資料表），以及預設表的 `custom_data`（JSONB）欄位
- **安全與一致性**：中間統一走 API 與反向代理，確保多租戶隔離、權限控制、資料驗證等安全機制

### 現有系統遷移

若用戶的情景屬於「現有系統匯入 AI GO 部署」，且現有系統不是 TypeScript + Python：

1. **解釋語言選擇理由**：說明上述 TypeScript + Python 的精選特性
2. **建議建立新專案重構**：在 AI GO 上建立全新 Custom App 專案，以 AI GO 架構重新設計
3. **原專案不更動**：用戶的本地原始專案保持不變，AI GO 專案獨立開發
4. **業務邏輯遷移**：引導用戶將現有系統的業務邏輯和資料結構，對應到 AI GO 的預設表 + 自建表雙軌架構

## 22. 外部 Schema 映射指引

當用戶要將外部系統（Supabase / Google Sheet / MySQL 等）遷入 AI GO 時，需要將外部 DB 的表結構映射到 AI GO 的資料架構。

### 22.1 映射流程

```
1. 列出外部系統的所有資料表與欄位
2. 盤點兩邊：GET /data-center/tables（既有自建表）＋ 預設表語意對照
   （default-table-lookup.md §2 ＋ Meta API 標題；Refs API 只有表名，見 §20.1）
3. 逐表比對：
   租戶已有語意相同的自建表？    → 重用；欄位不足 → 加實體欄位（data-center.md §7）
   平台有同語意的實體？        → 預設表原生欄位（外部表名不是語意，用業務語言查；
                                   欄位有無只認引用面 columns，Meta 面會少欄——§20.2）；
                                   無原生對應 → app 要讀寫的欄位用 custom_data JSONB 或改走自建表、
                                   只在資料中心 UI 維護的正式欄位才用延伸欄位（data-center.md §10）
   查過查表與 Meta 仍沒有？      → 自建表（映射表寫下「已對照 X／不採用理由」）
4. 處理外鍵 / 關聯
5. 產出映射表（模板見 resources/migration_mapping_template.md）
```

### 22.2 語意重疊表的合併 / 分離決策

當多個外部系統有語意相同的表（如都有「客戶表」）時：

| 判斷條件 | 結果 | 說明 |
|---------|------|------|
| 指向同一群實體 + 未來需統一檢視 | **合併** | 進同一張預設表，各 App 用 `app_domain` 標籤區分來源 |
| 指向同一群實體 + 各自獨立運作 | **合併** | 但各 App 只過濾自己 `app_domain` 的資料 |
| 指向不同群實體（如不同市場的客戶） | **分離** | 各自建自建表，或（走預設表時）用不同 `app_domain` 隔離 |
| 欄位結構差異過大（>50% 不同） | **分離** | 硬塞進同一張表會造成 custom_data 過於複雜 |

決策樹：

```
多個外部系統都有語意相同的表
  ├─ 是同一群實體？
  │   ├─ 是 → 合併進同一張預設表 / 自建表
  │   │       ├─ 欄位聯集 → 共有欄位用原生欄位，各自特有欄位放 custom_data
  │   │       └─ 去重策略 → 以 email / 名稱為 key，衝突時由用戶決定保留哪邊
  │   └─ 否 → 分離
  │           ├─ 各自對應不同 AI GO App
  │           └─ 各自做 Schema 映射
  └─ 不確定 → 問用戶確認
```

### 22.3 外鍵 / 關聯處理

外部 DB 的 FK 關係要依「兩端各落在哪一軌」決定轉換方式：

| 外部 FK 類型 | AI GO 處理方式 |
|-------------|---------------|
| `tasks.project_id → projects.id`（兩表都遷自建表） | 自建表的 `relation` 欄位指向自建表 → **建真正的資料庫外鍵**，刪除被引用列會被 DB 擋下（409） |
| 自建表 → 預設表 | `relation` 指向預設表 = **軟關聯不建 FK**（跨 schema），只在寫入時驗證目標存在 |
| `orders.customer_id → customers.id`（兩表都用預設表） | 直接用預設表的 `customer_id` 欄位；無原生 FK 約束 |
| 多對多（junction table） | 建一張自建表存放關聯（兩個 relation 欄位），或在 `custom_data` 存 ID 陣列 |

> **重要**：只有「自建表 → 自建表」的 relation 有真 FK。其餘情況（預設表之間、
> 自建表 → 預設表）的參照完整性需由 Server Action / 前端程式碼維護，
> AI GO 不會自動做 cascading delete。

### 22.4 多系統遷入時的 custom_data 命名空間

> **僅適用 Data Reference 那一軌。** 自建表有自己的實體欄位，不需要命名空間前綴，
> 也不該帶 `app_domain`（見 `CONTEXT.md`）。

當多個 App 共用同一張預設表時，建議在 `custom_data` 中使用 `app_domain` 作為命名空間前綴：

```json
{
  "app_domain": "crm_leads",
  "crm_leads__level": "VIP",
  "crm_leads__source": "官網"
}
```

或使用巢狀結構：

```json
{
  "app_domain": "crm_leads",
  "ext": {
    "level": "VIP",
    "source": "官網"
  }
}
```

選擇哪種取決於查詢複雜度，但**必須在 Phase 1.25 全景表中統一決定**，所有 App 遵循同一規範。

## 23. 資料遷移方法

當用戶決定要將外部系統的歷史資料遷入 AI GO 時，使用以下指引。

### 23.1 遷移策略矩陣

| 資料量 | 關聯複雜度 | 建議方式 |
|--------|-----------|---------|
| 少（< 200 筆） | 簡單（無 FK） | API 逐筆寫入，可手動或簡單 script |
| 少（< 200 筆） | 複雜（有 FK） | Server Action 批次匯入，先匯主表再匯子表 |
| 中（200~2000 筆） | 任意 | Server Action 批次匯入 |
| 多（> 2000 筆） | 任意 | Server Action 分批匯入（每批 100 筆），加入錯誤處理與斷點續傳 |

**★ 匯入前必查：目標預設表有沒有掛簽核流程（§24）**——這一步漏掉的代價是
「匯 2000 筆歷史資料＝開 2000 張簽核單」，而且規則 24 明訂 pending **不可重試**，
匯入腳本的錯誤重送邏輯會把災難翻倍（重複建記錄＋重複開單）。只影響
Data Reference 軌；自建表不在簽核範圍，不受此限。

- **查法**：請租戶管理員在簽核設定確認目標表；§24.1 列了常設流程的表
  （`sale_orders`、`purchase_orders`、`account_moves`…）——匯入目標命中清單時
  一律當作「有掛」處理，直到管理員確認沒有
- **命中時的處置**（規則 24：`db.ts`／`ctx.db`／`ctx.erp` 同一套守衛，**沒有旁路**，
  不要嘗試換路徑寫入）：
  1. **首選：請管理員暫停該表的簽核流程 → 匯入 → 恢復**。計畫中明寫暫停窗口，
     匯完立即恢復並向用戶確認
  2. 量小（數十筆內）且流程不可暫停 → 接受逐筆 pending，請簽核人批次核准；
     匯入腳本把 `approval_status: "pending"` 視為**已送出**（不成功不失敗），
     絕不重試
  3. 流程不可暫停且量大 → 回頭重新分流：這批資料是否真的必須進該預設表
     （§19 決策樹重走一次，考慮自建表）
- update／remove 型的資料修正（如遷移後補值）被 pre-guard 攔下時同理——
  payload 已暫存進簽核單，重打只會再開一張單

### 23.2 Server Action 批次匯入範例

```python
def execute(ctx):
    """批次匯入外部資料到預設表（Data Reference）或自建表"""
    records = ctx.params.get("records", [])
    table = ctx.params.get("table", "")
    target = ctx.params.get("target", "saas")      # "saas" | "custom_table"
    app_domain = ctx.params.get("app_domain", "")

    results = {"success": 0, "failed": 0, "errors": [], "id_mapping": {}}

    for record in records:
        try:
            # app_domain 只標在預設表；自建表不需要也不該帶
            if target == "saas" and app_domain:
                record.setdefault("custom_data", {})
                record["custom_data"]["app_domain"] = app_domain

            # 記住外部 ID 用於後續關聯映射
            old_id = record.pop("_external_id", None)

            if target == "custom_table":
                result = ctx.db.insert_row(table, record)
            else:
                # ctx.db.insert 收**扁平 dict**——不要包成 {"data": ...}，
                # 那會被欄位過濾濾光並回 400「無有效欄位資料」。
                # 需要 {"data": ...} 包裝的是**前端 db.ts**，不是 ctx.db。
                result = ctx.db.insert(table, record)
            results["success"] += 1
            
            if old_id and result.get("id"):
                results["id_mapping"][str(old_id)] = result["id"]
        except Exception as e:
            results["failed"] += 1
            results["errors"].append({"record": record, "error": str(e)})
    
    ctx.response.json(results)
```

### 23.3 ID 體系轉換

外部系統通常使用自增整數 ID 或 Google Sheet 行號，AI GO 使用 UUID。遷移時需要：

1. **匯入主表**，記錄 `{外部 old_id → AI GO new_uuid}` 映射
2. **匯入子表**時，用映射表替換 FK 欄位的值
3. 映射表可存在 Server Action 的回傳結果中，或暫存為一張自建表

```
遷移順序（有 FK 時）：
1. 匯入 customers → 取得 old_id → new_uuid 映射
2. 匯入 orders → 用映射表替換 orders.customer_id
3. 匯入 order_items → 用映射表替換 order_items.order_id
```

### 23.4 Google Sheet 遷移特殊考量

| 問題 | 處理方式 |
|------|---------|
| 無明確型別（全部是字串） | 遷入時在 Server Action 中做型別轉換（數字、日期） |
| 無外鍵 | 需人工識別哪些欄位是關聯欄位（如「客戶名稱」→ 對應到 customers 表） |
| 欄位名稱為中文 | 映射時建立「中文欄位名 → AI GO 英文**實體名**」對照表。★ 英文實體名不是自動來的：建表時把英文名填進 `display_name` 才會生成（兩步命名法，`dev-rules.md` 規則 18.5）；直接拿中文欄位名建會得到 `col_2`、`col_3` |
| 空行 / 重複行 | 遷入前先清洗：去除空行、依關鍵欄位去重 |
| 格式不一致（日期混用） | 在 Server Action 中統一格式化 |

### 23.5 遷移後驗證 Checklist

```
✓ 總筆數比對：外部系統 N 筆 → AI GO N 筆
✓ 關鍵欄位抽驗：隨機抽 5~10 筆，比對名稱/金額/日期等關鍵欄位
✓ 關聯完整性：子表的 FK 欄位都能對應到主表的有效記錄
✓ app_domain 標籤：所有預設表記錄都帶有正確的 app_domain（自建表不檢查此項）
✓ custom_data 結構：JSONB 欄位的 key 符合映射表定義
✓ 延伸欄位值：抽驗列用 :batch-get 取回比對（§23.8；缺值不回填，空 {} ≠ 寫入成功）
✓ 簽核流程已恢復：匯入前暫停的簽核流程已請管理員恢復（§23.1 匯入前必查）
✓ 無殘留測試資料：遷移過程中的測試記錄已清除
```

### 23.6 資料抽取路徑（★ 資料怎麼離開來源系統）

§23.2 的匯入 action 假設 records 已經在 `ctx.params` 裡——**「誰去源頭拉資料」要先定案**。
依來源型態選路徑：

| 來源 | 抽取路徑 |
|------|---------|
| **MySQL / Postgres 直連**（含 Supabase 的 DB 連線字串） | **只能在本地做**：本地腳本用 DB driver 讀出 → 打平台 API 寫入（見下）。`ctx.http.call` 只講 HTTP，講不了 MySQL/Postgres 線協定；runner 又是 default-deny egress——**不存在「Server Action 直連源 DB」這條路**，不要往那個方向設計 |
| **Supabase REST**（PostgREST） | 本地腳本打 REST 抓取（最簡單）；或 Server Action `ctx.http.call` + egress 白名單 `<project>.supabase.co`（§25）——只有「遷移後仍要持續同步」才值得建 egress，一次性遷移用本地路徑就好 |
| **Google Sheet** | 匯出 CSV 本地解析（量小）；或 Sheets API 走 egress（要持續同步時） |
| **CSV / Excel 匯出檔** | 本地解析 → 打平台 API 寫入 |

**本地腳本的寫入端（兩軌各有路）**：

- **自建表**：`scripts/aigo_data_center.py` 的 `insert_record()`
  （`POST /api/v1/data-center/...`，逐筆）——量小直接用
- **預設表、或需要匯入邏輯**（補 `app_domain`、ID 映射、型別轉換）：
  先佈一支 §23.2 的匯入 action，本地腳本分批呼叫
  `POST /api/v1/actions/apps/{app_id}/run/{action_name}`，records 放 params。
  base_url 一律走租戶空間（核心規則 29），token 用 `aigo_auth.get_token()`
- **延伸欄位值**：匯入 action 寫不了（`ctx.db` 無封裝）——本地腳本直打
  REST 逐列寫，見 §23.8

**大量資料（數千筆以上）的節奏**：

- Server Action 有執行時間上限（`event-triggers.md` §1.6）——**分批的迴圈放在本地腳本**，
  每批 100~500 筆呼叫一次 action；不要設計成「一發 action 自己拉完全部」，
  超時中斷後你不知道停在哪
- 本地腳本記錄斷點（已成功的批次序號 / 最後一筆外部 ID），失敗可續傳
- 匯入 action 對「同一批重送」要冪等（以外部 ID 查重），否則斷點續傳會重複建資料
- **Hosted App 線（Open Proxy）另有限流**：`/api/v1/open/*` **每分鐘 600 次、桶鍵＝該 app 的 API Key**
  （整支 app 共用，`rate_limit.py` `OPEN_API_RATE_LIMIT`，核自 prod tag v1.13.1）；超過回 429 帶
  `X-RateLimit-Limit`。逐列寫入 16,000 列＝至少 27 分鐘，估時程與分批節奏要把這條算進去
  （`hosted-apps.md` §5）

一次性遷移結束後，把只為遷移建立的 egress 外部服務與金鑰**清掉**，不要留白名單。

### 23.7 外部型別 → 自建表型別降級對照

自建表只有 9 種型別（`data-center.md` §3），外部 DB 的型別按此表降級：

| 外部型別 | 自建表型別 | 注意 |
|---------|-----------|------|
| VARCHAR / TEXT / CHAR / UUID | `text` | |
| INT / BIGINT / FLOAT / NUMERIC | `number` | 金額等高精度欄位遷移後**必做抽驗比對**；不容許任何精度損失時改 `text` 保存原字串 |
| BOOLEAN / TINYINT(1) | `boolean` | |
| DATE | `date` | |
| TIMESTAMP / DATETIME | `datetime` | 時區語意先確認（平台側行為見 `dev-rules.md` 規則 28） |
| ENUM / CHECK IN (...) | `select` | 正好對應——必須提供選項集，值受 CHECK 約束 |
| JSON / JSONB | `json` | |
| ARRAY | `json` | 存成 JSON 陣列 |
| 外鍵欄位 → 自建表 | `relation` | 真 FK，但**沒有 cascade**——原本 `onDelete: cascade` 的鏈要由葉到根手刪（`data-center.md` §3） |
| 外鍵欄位 → 預設表 | **`text`**（存 UUID） | `relation` + `target_erp_key` 只有部分表可解析、無法事先查（`data-center.md` §3）；規劃時一律當不支援，建表規格標「可升級」 |
| 複合主鍵／`ON CONFLICT`／partial unique index／業務 slug 主鍵 | `legacy_id`（`text`, unique） | 全部改成「決定性字串塞進唯一欄」＋ 409 當 compare-and-set，見 §23.9 |
| 圖片 / 附件 URL | `image` 或 `text` | `image` 存 storage key（`data-center.md` §6）——外部檔案要先下載、重新上傳 Storage、再存 key；不遷檔案就用 `text` 暫存外部 URL，並向用戶說明原站關閉後連結會失效 |
| 自增 ID | 不遷 | UUID 自動生成，走 §23.3 的 ID 映射 |
| 複合唯一鍵 / 跨欄 CHECK / DEFAULT 運算 | 無對應 | 約束上移：匯入與後續寫入都經同一支 Server Action，在 action 內檢查 |

### 23.8 延伸欄位的匯入（映射表把欄位分到 EAV 軌時）

§19 決策樹把外部欄位分流到**延伸欄位**時，§23.2 的匯入 action 寫不進去——
延伸欄位讀寫走獨立端點，`ctx.db`／`db.ts` 都沒有封裝（`data-center.md` §10）。
機制如下（端點契約核自平台原始碼；讀面 2026-09-01 實測、寫入端點 2026-09-02
形狀探測證實已上線並驗證欄位定義——完整寫值流程仍未實測）：

1. **先匯主列**：原生欄位＋`custom_data` 照 §23.2 走匯入 action，
   從回傳的 `id_mapping` 拿到每列的 AI GO row id
2. **再寫延伸值**：**本地腳本**逐列
   `PATCH /api/v1/data-center/ext-values/{erpKey}/{rowId}`（`builder.access`），
   body 是 **`{"values": {"<欄位實體名>": <值>}}`**——⚠️ **少包那層 `values` 會靜默 no-op 回 200**
   （連未定義欄位都吞掉，422 只保護包了 `values` 的請求；對照組見 `data-center.md` §10）。
   **沒有批次寫入端點**（`:batch-get` 只管讀），每列一發；
   PATCH 覆寫語意天然冪等，斷點續傳不會重複
3. **驗證**：抽驗列用 `POST /ext-values/{erpKey}:batch-get`（`row_ids` ≤ 200）
   取回比對。⚠️ 「缺值不回填」——回傳空 `{}` 代表**沒寫進去**，不是預設值，
   別把空回應當成功
4. **量的紅線**：逐列 PATCH 意味 N 列＝N 個請求。上千列且欄位多時，
   先回頭重新評估這個實體是否該整個走自建表（§10 的建議同源）——
   「大量讀寫延伸欄位」本身就是分流錯誤的訊號
5. ★ **遷入前先確認 app 不需要讀這些值**：本節這條路只有本地腳本走得通，
   遷完之後 **app 執行期讀不到**（`data-center.md` §10 通道表）。
   遷入的欄位若要在 app 畫面上出現，回 §19 改分流——不要先遷完才發現

- 延伸欄位定義（建欄）需 `datacenter.schema_write`：匯入前先確認欄位已建好
  （`GET /ext-fields/{erpKey}`），缺欄請有權限者先建，匯入腳本不要動結構
- 匯入順序不可反過來：延伸值掛在 row id 上，主列不存在時寫值必失敗

### 23.9 沒有交易、沒有 JOIN、沒有條件式 UPDATE 時怎麼寫（★ 遷入案的資料層改寫指引）

> 2026-09-02 一個 56 表、Tier 3（金流／預約／訂閱）系統遷入 AI GO 時收斂的做法，
> 45 張表、35 支資料模組上實作並線上端到端驗證。Custom App（`ctx.db`）與 Hosted App
> （Open Proxy）同適用。這些不是平台缺陷，是**能力邊界**——遷入案第一個撞到的就是它們。

**唯一的伺服器端原語：自建表單欄 unique 的 409**（`data-center.md` §3）。封裝成
`claim(table, data) → {won: true, row} | {won: false}`，呼叫端把 `won` 當控制流、不當例外。
預設表**沒有**這個原語（`customers.ref` 無唯一約束），需要冪等的預設表寫入先在自建表搶錨點：

```
1. claim(user_identity_map, legacy_id = 外部 member_id)     ← 唯一的併發防線
     201 → 由我建 customers 列，回寫 customer_id 到錨點
     409 → 讀錨點列拿 customer_id
2. 錨點在、customer_id 為空（前次中途失敗）→ 補完
```

| 原本的 SQL 機制 | 對應寫法 |
|---|---|
| 複合主鍵 `(a, b)` | `legacy_id = "{a}:{b}"` |
| `INSERT … ON CONFLICT DO NOTHING` | 逐列 INSERT，201 = 新增、409 = 已存在 |
| `INSERT … ON CONFLICT DO UPDATE`（upsert） | INSERT，409 則查既有列再 PATCH |
| partial unique index（同人同時段只能一筆 confirmed） | `legacy_id = "{slot}:{user}"`，取消時改寫或刪列 |
| 業務 slug 主鍵（`courses.id = 'chinese-a1'`） | slug 存 `legacy_id`，對外 id 一律回 `legacy_id` |
| 批次建立去重（原靠 advisory lock） | 自然鍵寫進目標表的 unique 欄（`"batch:{kind}|{date}|{start}"`），409 = 略過 |
| 條件式 `UPDATE … WHERE state=?`（樂觀鎖） | 沒有。目標表加 `version` 數字欄＋一張 `xxx_versions` 自建表，`legacy_id = "{id}:v{n+1}"`：讀當前 → claim 版本列（409 = 有人同時改）→ PATCH 目標列含新 version。寫入方把 version 放進自己的唯一鍵，寫完重讀比對，不同就自刪 |
| advisory lock | 租約鎖表 `app_locks{legacy_id U, expires_at}`：acquire = claim `"{鎖名}|{n}"`；409 時讀該列，未過期回「忙碌」讓呼叫端重送，過期就 claim `n+1`——**不要刪或改舊列**（兩個實例同時讀到過期，後刪的會刪掉先搶到的新列；同 `hosted-apps.md` §2.1） |
| 計數器（座位數、點數餘額） | **每格一列**：`slot_seat_claims."{slot}#v{ver}#{seat}"`（seat 0..capacity-1，隨機起點掃）、`credit_ledger."{grant}#{seq}"`。超賣在結構上不可能；`booked_count` 變成認領後重算的衍生值；取消 = 刪列 |
| 交易（webhook 履約多步驟） | **決定性唯一鍵＋inbox 兩階段**：先 claim `webhook_events{legacy_id=event_id, status='received'}`（409 且既有列 done → 直接 ACK；409 且仍 received → 上次中途失敗，重跑）；每個副作用各自用可重算的 legacy_id claim（`orders="session:{id}"`、`unlocks="{user}:{type}:{item}"`），全部做完才 PATCH done。沒有 rollback，但任一步崩潰都可重送重跑而不重複發權益；要讓上游重送就把 inbox 列刪掉 |

**JOIN 的替代**（兩平面的過濾契約見 `platform-behaviors.md` §1.5）：

| 情境 | 做法 |
|---|---|
| 自建表 → 預設表（`bookings.user_id` → `customers`） | 撈完自建表列，對預設表 proxy 用 **`in`** 一次取回 |
| 預設表 → 自建表 | records 面用 **`in`** 一次取回（prod v1.15.4 已有；json 欄除外，`data-center.md` §7）；量大仍考慮**寫入時反正規化**到自建表 |
| 自建表 ↔ 自建表 | **從過濾條件最強的一側出發**（kind／日期區間／`contains`），再逐筆點查另一側；量級限「單一使用者／單一目標」時可接受 |
| 小表 | 整表撈回程序內 join；**一個請求範圍內**用 Loader（`Map<table, Promise<rows[]>>`）避免同表重撈。**不做跨請求快取**——Hosted App 可能兩個副本，無法互相失效，後台寫完立刻讀回會看到舊資料 |
| 聚合（`count(*)`／`GROUP BY`） | 讀分頁信封的 `total`，每個分組一次請求；量大改物化。三支 `GROUP BY` 改寫後是每位成員 3 次 `total`（3N 請求）：數十可接受，破百就該在寫入端反正規化組織 id——**反正規化在這個平台不是最佳化，是必需** |
| 模糊搜尋 | 預設表 `ilike`；自建表 `contains`（每欄一次，沒有 OR，「姓名或 email」= 兩次請求後合併）；跨表撈回後用戶端 `includes` |

一次預約實測約 4–6 次請求。兩套資料層實作（原 DB／AI GO）並存逐模組切換時，
route 用 `instanceof` 判斷的業務錯誤類別必須是**同一個物件**，各自宣告會讓 4xx 全變 500。

## 24. 簽核工作流攔截（Approval）

租戶管理者可對預設表設定簽核流程。**流程一旦命中，你的寫入不會照你以為的方式發生**——
這不是錯誤、不能重試，是平台的前置守衛（pre-guard）。**只影響 Data Reference（預設表）那一軌；
自建表與 CustomObject 不在簽核範圍。**

### 24.1 誰會被攔

| 呼叫端 | 受管制操作 | 攔截行為 |
|--------|-----------|---------|
| 前端 `db.ts` | `insert` / `update` / `remove`（預設表） | insert = insert-then-flag；update/delete = pre-guard |
| Server Action `ctx.db` | 同上 | 同上；pre-guard 以例外呈現 |
| Server Action `ctx.erp`（套 pre-guard） | `confirm_sale_order`、`confirm_purchase_order`、`post_move`、`confirm_payment`、`validate_picking`、`confirm_payroll_run` | pre-guard，拋例外 |
| Server Action `ctx.erp`（**不套** pre-guard） | `reconcile_payment`、`cancel_payroll_run`、`create_invoice`、`create_bill`（後兩者建 draft 單據，只做租戶隔離驗證） | 不攔；白名單共 10 個方法（`scope_map.py`） |

常見設流程的表：`sale_orders`、`purchase_orders`、`account_moves`、`account_payments`、
`stock_pickings`、`mrp_productions`、`hr_leaves`。

### 24.2 兩種攔截語意（★ 必須分清）

- **insert －insert-then-flag**：記錄**照樣寫入**（為了拿到 id），但不觸發後續業務邏輯，
  回傳的 dict 多出 `approval_status: "pending"`、`approval_request_id`、`approval_message`。
  ⚠️ **不要因為 pending 重試 insert**——會重複建記錄＋重複開簽核單。
- **update / remove、`ctx.erp.*` －pre-guard**：**完全不執行**；payload 暫存在簽核單裡，
  全部層級核准後由平台自動執行。Server Action 收到的是例外（訊息含「需要簽核審批」與 `request_id`）。
  ⚠️ **不要重試、不要改走另一條路徑寫入**——`db.ts` / `ctx.db` / `ctx.erp` 同一套守衛，沒有旁路。

```typescript
// 前端：pending 既不是成功也不是失敗
const res = await insert("sale_orders", { data: { amount_total: 5000 } });
if (res.approval_status === "pending") {
  toast(res.approval_message || "已送出簽核，待核准後生效");
} else {
  toast.success("建立成功");
}
```

```python
# Server Action：pre-guard 以例外呈現，捕捉後回報，不重試
def execute(ctx):
    try:
        ctx.erp.confirm_sale_order(ctx.params["order_id"])
    except Exception as e:
        if "簽核" in str(e):
            ctx.response.json({"pending_approval": True, "message": str(e)})
            return
        raise
    ctx.response.json({"ok": True})
```

### 24.3 讓核准自動改狀態（免寫後端）

請用戶在建立簽核流程時填 `approved_state_field` / `approved_state_value` /
`rejected_state_value`，引擎會在核准／退回時自動更新該欄位。App 只要查
`state === 'approved'` 即可，**不需要為簽核寫任何 Python**。

### 24.4 要做簽核介面時

- 前端：`src/approval.ts`（**僅 Internal App**，External 呼叫直接拋錯）
  `myPending()`、`recordStatus(resModel, resId)`、`approve(lineId, comment?)`、
  `reject(lineId, comment?)`、`cancel(requestId, reason?)`。
  `myPending()` 已由後端過濾成「本人有資格簽」的項目，**前端不要自己判斷誰能簽**。
- Server Action：`ctx.approval.list_pending / get_record_status / approve / reject / cancel`，
  身分是**觸發 action 的使用者**——app 不能代簽；無使用者身分的 invocation（排程）一律拒絕；
  `cancel` 僅申請人本人。需授權 scope：`approval.read`（低風險）、
  `approval.decide` / `approval.cancel`（高風險，授權擴大需擁有者密碼二次驗證）。

> 完整規格（多層／會簽、非必要層、一表多流程、API 旁路、REST 端點）見公開文件
> [Custom App 開發者指南 §23](https://www.ai-go.app/zh-TW/docs/custom-app-dev)。

## 25. 對外 API 呼叫與 Egress 閘道

### 25.1 怎麼呼叫

Server-Side Action 要打第三方 API，**一律走 `ctx.http.call(<egress-slug>, <path>)` 閘道**。
另有 `ctx.http.fetch(service, url, headers=None)`：經 `system.admin` 建立的 wildcard 外部服務
（`allow_dynamic_host=True`）GET 任意公網 URL，回 `{status, headers, data}`；GET-only、無 body、
不注入憑證，與 `call` 同一個 `http` scope、同一組 egress 限制（§25.4），服務仍須授權給本 app。

```python
def _secret(ctx, key):
    value = ctx.secrets.get(key)
    if not value or not value.strip() or value.strip() == "PENDING_PASTE_VALUE":
        return None
    return value


def execute(ctx):
    # slug 對應租戶註冊的「外部服務」（EgressService）——純域名白名單，
    # base_url 鎖定可打的 host。金鑰由 app 自己帶：存 ctx.secrets、自組 header。
    key = _secret(ctx, "EXAMPLE_API_KEY")
    if key is None:
        ctx.response.json({"status": "not_configured", "message": "請先在 Builder 貼上金鑰值"})
        return  # 不外呼、不寫入業務資料、不推進進度
    resp = ctx.http.call(
        "example-api",
        "/v1/orders",
        method="GET",
        headers={"Authorization": f"Bearer {key}"},
    )
    if int(resp.get("status") or 500) >= 400:
        ctx.response.json({"error": "外部服務暫時無法使用", "status": resp.get("status")})
        return
    ctx.response.json({"orders": resp.get("data")})
```

- **不要直接 `import httpx / requests / urllib.request`**：runner pod 是
  **default-deny egress**（出口網路只放行平台閘道），raw 連線**必定 timeout**
  （實測約 20 秒後才失敗，還會把 action 拖到逾時）。這些套件 **import 得進來**——
  語言級沙箱已拆（`sandbox.py` 檔頭；2026-09-13 實打 `httpx`／`requests`／`urllib.request`／
  `subprocess` 全部 importable），擋的是 NetworkPolicy，別把「能 import」誤判成能連。
- **閘道只做域名驗證，不碰憑證**（平台 ADR 0010，2026-07-29 起）：閘道**不代管、
  不注入、也不剝除**任何認證標頭——呼叫端 headers（含 `Authorization`）**原樣轉送**，
  只擋 hop-by-hop（`Host`、`Content-Length`、`proxy-*`）。API 金鑰是 **app 自己的
  責任**：開 `ctx.secrets` 欄位存金鑰，action 自組 `headers={"Authorization": ...}`
  傳給 `ctx.http.call`。
  > 舊行為（閘道注入 EgressService 憑證、剝除自帶 `Authorization` 並回 401）
  > 已**整個移除**，硬切、無相容期——靠平台代灌 key 的舊 app 需改寫。
- 回傳是 dict：`resp["status"]`（HTTP 狀態碼）與 `resp["data"]`（回應 body）——
  **自己檢查 status**，閘道不會替你 raise。
- Webhook 或排程觸發的 action 要**冪等**（見 `event-triggers.md`），
  對外呼叫失敗重試時才不會重複送出。

### 25.2 外部服務註冊與 App 授權（★ 呼叫前的必要設定）

`ctx.http.call` 的第一參數 slug 必須對應租戶已建立的**外部服務**（EgressService）——
以**同名 slug** 登記，填 base_url 鎖定可打的 host。**沒有金鑰欄位**：寫入 API 對
`auth_type ≠ none` 或非空 `connection_config` 直接回 400（域名驗證 only，ADR 0010）。

而且是**三層設定**，發布閘門分成三種互斥的 gap：slug 沒建立連不出去
（`egress_service_not_found`）；服務**被停用**連不出去（`egress_service_inactive`）；
服務存在且啟用但**沒授權給本 App** 也連不出去（`egress_not_authorized`）。

> ⚠️ 授權**當下**會擋停用中的服務，但**之後把服務停用並不會回收授權清單裡的 id**。
> 所以「已授權 ∧ 已停用」是可達狀態——只看「有沒有在授權清單裡」會誤判成通過，
> 發布卻回 409 `service_inactive`。外部服務是租戶共用池，別人停用它你不會收到通知。
> 遇到就經用戶確認後重新啟用（`PATCH …/egress-services/{service_id}` `{"is_active": true}`；停用可能是別的 App
> 擁有者刻意做的，先問），**不要再建一個同名的**（slug 唯一）。→ `platform-behaviors.md` §13.5

設定位置：**Builder（`/builder/{app_id}`）的「外部服務」tab**，同一處做租戶級建立／編輯與本 App 授權，
新建預設順便授權本 App。（舊入口 `/dashboard/settings/integrations` 已移除，ADR 0011。）

> ★ **AI 代設，先確認再動手**：外部服務的建立／修改／啟停與 App 授權、金鑰（`ctx.secrets`）的新增／更新，
> **AI 可以直接用 API 完成**（端點見下方與 `uat-environment.md` 附錄 A），但寫入前一律過這道確認：
>
> 1. **列一張外部服務／資料表，用白話講給用戶聽**（非技術語言）：每一列是要連到**哪個網域**（base_url）、
>    **會送出哪些資料**（哪些欄位、有沒有個資或客戶資料）、**哪支 action／哪個功能**會用，並說明外部服務是
>    **租戶共用池**（同租戶其他 App 擁有者看得到、也能改）；金鑰列出 `key_name` 與用途
> 2. **這是獨立的一步，不併進計畫同意**：用戶說「計畫同意」不等於同意這張表——要單獨問、單獨得到明確同意。
>    沒回覆、回覆含糊或只同意其中幾列 → 只做同意的那幾列。**網域或送出的資料一有變動就重新確認那一列**
>    （含 Pending host 核准 `egress-pending-hosts/{id}/approve`，它會建立並授權一支共用池服務）
> 3. **預設先建 key，再請用戶貼值**：先核對所有使用該 key 的 action（含 webhook／排程）已部署 §25.1 的防護，
>    將空值、空白與 `PENDING_PASTE_VALUE` 視為未設定；尚未防護的既有 action 不可先塞佔位值。
>    用 `scripts/aigo_secrets.py create-key <app> <KEY> --description "用途與使用的 action"` 建立；
>    值先填固定佔位值 `PENDING_PASTE_VALUE`（空字串不能建立），**同名已存在不改值也不改說明**。
>    隨即通知「請到 Builder → 這支 App →『服務』→ `<KEY>` 貼上 value」，附目前租戶的 `/builder/{app_id}` 連結。
>    不向用戶要值、不代為產生第三方金鑰，**值不進對話、不印出、不讀回**。替代輸入見下方。
> 4. 回讀驗證：外部服務看 `available-egress-services` 的 `is_active` 與授權清單；金鑰用 `status` 只查名稱。
>    現有列表不提供安全的「是否仍為佔位值」資訊，所以只能回報「已存在，設定狀態未確認」，不能報「已設定」。
>    **永遠不呼叫 `GET /actions/secrets/{id}/value`** 來判斷。名稱存在、`updated_at` 有變、發布成功都不代表憑證有效。
>    用戶確認貼值後，再驗證實際功能；通過前保持排程停用，不把這一步當成業務已完成。
>
> **刪除**外部服務（租戶共用池，別的 App 可能在用）與刪除金鑰（`aigo_secrets.py delete … --confirm`）要另外逐項確認。
> 設定缺口不是平台 bug（→ §25.3 第 6 點、`issue-reporting.md`）——經確認後補上即可。

**替代輸入（不需經對話傳值）**：

```bash
# 用戶先在本機設定該程序可繼承的環境變數；指令只放變數名稱，Windows 也可用
uv run --project scripts python scripts/aigo_secrets.py set <app> <KEY> --from-env MY_API_KEY
# POSIX 備案：用戶填一顆金鑰的純值檔，不是 KEY=value；一般檔、非 symlink、權限 600
uv run --project scripts python scripts/aigo_secrets.py set <app> <KEY> --from-file <工作區>/.aigo/secrets/<KEY>
uv run --project scripts python scripts/aigo_secrets.py status <app>
```

AI 不自行掃描環境變數、讀取整份 `.env` 或代填值；只使用用戶指定的變數。環境變數必須在
**執行工具的同一程序或其父程序**中設定，另一個終端設定不會自動傳給目前 agent。
不要把值放進 shell 指令（會留在 history）、對話或除錯輸出；`--from-env` 不載入 `.env`，
本版不提供 `--from-dotenv`。檔案路徑在 Windows 仍拒絕，改用環境變數或 Builder 貼值。
本機金鑰檔不得進版控（先確認工作區 `.aigo/` 已被忽略）。

**未設定時的行為**：§25.1 範例回 `not_configured`，前端要顯示「尚未設定」，不可顯示成功。
排程可回 `{"status": "skipped", "reason": "secret_not_configured"}` 而不拋出重試例外，
但必須顯示待設定狀態，不記為已送出／已完成，不推進游標或消耗任務。
Webhook 不可只吞掉事件後回成功：要保留事件供補值後重放，或沿用來源端可重試的回應策略。
佔位值可能通過只看名稱的發布檢查；**發布成功不等於可啟用外呼**。

> 一律用**相對路徑**指引用戶，不要寫死主機名稱——子網域日後可能變動。
> 用戶自己登入的後台網域是什麼就接在前面。

- 權限（v1.15.4 核對）：**建立**（`POST /builder/apps/{id}/egress-services`，預設授權本 App）與**改授權清單**
  （`PUT /builder/apps/{id}/authorized-egress-services`）＝`builder.access` 且本 App **管理者**
  （建立者／協作者／`system.admin`，2026-10-30 起 `require_app_owner_or_admin` 改用管理者判準）；
  **編輯／停用／刪除**（`PATCH`／`DELETE /builder/apps/{id}/egress-services/{service_id}`）＝`builder.access` 且
  （同租戶任一 App 的擁有者或 `system.admin`，`require_tenant_app_owner_or_admin` 未改）；
  **金鑰**（`/actions/apps/{id}/secrets`）＝`builder.access`
  且看得到這支 app。租戶級 `/api/v1/egress-services` 掛 `system.admin`，不在本 skill 的路徑上。
  403「僅 App 擁有者或管理員可管理外部服務」→ 帳號不是這支 app 的管理者，請建立者加為協作者
  或由租戶管理員操作（確認流程照舊），開發者自己繞不過去。
- 外部服務是**租戶共用池**、無服務擁有者：任一 App 擁有者或 admin 可改／刪／停用，
  其他 App 各自授權使用。

### 25.3 被擋掉時長什麼樣

對外呼叫失敗時，**先完整讀出回傳的 status 與 error message**，再對症：

| 症狀 | 成因 | 處置 |
|------|------|------|
| timeout（約 20 秒） | raw `httpx`/`requests` 直連——default-deny egress，連線被黑洞 | 改寫成 `ctx.http.call` |
| timeout，且**確實走 `ctx.http.call`** | 是閘道的 `timeout_ms`（預設 10000／上限 30000），不是 manifest，也不是直連 | 見 §25.4——先確認該外部服務的 `timeout_ms` 設成多少 |
| `ctx.http.call` 連不出去／錯誤指向 egress | slug 沒有同名外部服務（`egress_service_not_found`）、服務**被停用**（`egress_service_inactive`），或服務未授權給本 App（`egress_not_authorized`） | 經用戶確認後建立外部服務（base_url）／重新啟用，並授權本 App（§25.2 確認流程） |
| 401 | 外部 API 拒絕請求帶的憑證——閘道不注入也不剝除，`Authorization` 是 action 自己組的 | 檢查 action 是否有帶 `Authorization` header、`ctx.secrets` 的金鑰是否正確 |

給 AI Agent 的處理準則：

1. Action 對外呼叫失敗時，**先把回傳的 error message 完整讀出來**，
   不要立刻假設是程式碼寫錯。
2. 若訊息指向 Egress／權限，**停止改 code**——這是設定問題，改幾次都一樣。
3. 把原始 error message 轉給用戶，照 §25.2 說明目的地與會送出的資料，**用戶同意後由 AI** 以同名 slug
   建立／修正外部服務並授權本 App（用戶也可以選擇自己到 Builder「外部服務」tab 做）；
   權限不足（非本 App 擁有者且非 `system.admin`）→ 請租戶管理員操作。
4. **401 是 app 側問題不是平台設定**：回頭檢查 action 組的 header 與
   `ctx.secrets` 金鑰，別再往外部服務設定找。
5. 確認設定生效後才重試。
6. **這是設定缺口，不是 bug**：外部服務未建立／停用／未授權、金鑰缺少
   （發布 409 `EGRESS_NOT_READY` 的四種 `gaps[].kind`，或呼叫期的 `egress_service_not_found`／`egress_service_inactive`／`egress_not_authorized`）
   ——列出具體缺項、停止改 code 與相關重試，走 §25.2 確認流程補上（停用的重新啟用，不要重建同名的），
   補完再驗證。**不要回報成平台問題**。只有設定寫入本身異常失敗（5xx、非權限的 4xx）、或設定完成後
   回讀／發布結果與設定矛盾，才依 `pre-report-self-grill.md` 正常判定；不得僅因錯誤含 egress／secrets 就排除真正異常。

### 25.4 閘道的四道上限（★ 2026-09-09 prod 實打＋平台原始碼核對）

| 上限 | 值 | 撞到時的樣子 |
|---|---|---|
| 單次對外呼叫的時間 | 該 EgressService 的 `timeout_ms`：**預設 10000 ms**、**硬上限 30000 ms** | **整支 action 被砍**：`status: "timeout"`、`result: null`、`error: "Action 執行超時(<該服務的 timeout_ms>ms)"` |
| 送出去的請求本體 | **8388608 位元組（8 MiB）** | `status: 413`、`detail: "送往外部服務「<slug>」的請求本體超過閘道的大小上限（8388608 位元組）"` |
| 收回來的回應本體 | **5242880 位元組（5 MiB）**＝EgressService `max_response_bytes`（**只調得下去**） | 回應被閘道擋下 |
| 呼叫頻率 | **每分鐘 120 次**，key 是「**單一 App × 單一 slug**」 | `429`、`呼叫外部服務「<slug>」的頻率超過每分鐘 120 次上限` |

四道都掛在閘道上，跟另外兩道**不同層**的限制常被混為一談：
`actions/manifest.json` 的 `timeout_ms`（runner 執行上限，1000～120000，§7），
以及呼叫 action 的 API 入口 request body（pad 512 KiB／4／8／12 MiB 實打全 200，**12 MiB 送得進去**）。

- ⚠️ **30000 是「上限」不是「你會拿到的值」**：外部服務建立時沒明給 `timeout_ms`，
  落庫預設是 **10000**（2026-09-09 測試租戶實打建立確認）——這種服務在**約 10 秒**就被切，
  不是 30 秒。排查時先確認那支服務的 `timeout_ms` 實際是多少（`available-egress-services` 不回這欄——請用戶到 Builder「外部服務」看），
  錯誤訊息括號裡的毫秒數也會照實印。
- `timeout_ms` **調不高**：`PATCH` 60000 與 120000 皆回 **422**
  「`timeout_ms` 必須是 1～30000 之間的正整數（毫秒）」。要拿滿 30 秒，把該服務的 `timeout_ms` 調到 30000（`PATCH /builder/apps/{id}/egress-services/{service_id}`，
  §25.2 確認流程：它是租戶共用池，其他 App 也會一起變）。
- `ctx.http.call` **沒有** per-call timeout 參數：傳 `timeout=90` 回
  `TypeError: HttpModule.call() got an unexpected keyword argument 'timeout'`。
  單次對外呼叫的逾時只由 EgressService 的 `timeout_ms` 決定，action 端覆寫不了。
- `max_response_bytes` **只調得下去**：平台預設值就是硬上限（閘道單 replica 全量緩衝回應，
  拉高等於 OOM），送超過的值回 422。
- **串流（SSE）不繞過這道時間牆**：閘道原樣轉送 SSE、上游也收
  `stream_options: {"include_usage": true}`，串流路徑本身可用（短工作串流 15.6 秒成功，
  usage 與 cost 都解得出來）；但砍的是**單次呼叫的總時間**不是 idle，同一份長工作非串流 timeout、
  串流一樣 timeout（`duration_ms` 30350）。
- 每分鐘 120 次那道的 key 含**呼叫端給的 slug**，換 slug 就是換一個新桶；在迴圈裡逐筆對同一個
  服務呼叫最容易撞到，改批次或加快取。（**這一道只有原始碼佐證、沒有實打**——其餘三道皆 prod 實打。）

★ **怎麼分辨是這道牆還是 runner ceiling**：兩者錯誤原文同形，只能看
「這支 action 有沒有走 `ctx.http.call`」。同一支**已發布**、manifest `timeout_ms: 120000`
的 app：純 `time.sleep(100)`（完全不碰網路）→ `success`、`duration_ms: 100002`（ceiling 正常）；
同一支 app 走 `ctx.http.call` 的長工作四發（該服務 `timeout_ms` 設成 30000），
`duration_ms` 落在 **30394～30405**（離散度 11 ms，一道 wall-clock 硬牆的形狀），
換 terra／sonnet-5／gemini-3.8-flash 三家模型都一樣。

### 25.5 規劃階段就要處理

Phase 1.5 實作計畫裡就該**列出所有要打出去的外部服務（egress slug + base_url + 會送出的資料）**。
計畫同意之後、寫 code 之前，把這張表當成**獨立的一步**照 §25.2 再確認一次，同意的列才由 AI 建立外部服務並授權本 App、
依 §25.2 先防護 action、建立 key，再請用戶貼值（或指定環境變數輸入），驗證後才啟用外呼——等到部署後才發現連不出去，等於整段開發白做。

## 26. 建立與刪除 App（API，不必走 UI）

> 2026-09-01 對 prod 實測全流程通過（create → GET 驗收 → delete → 404）。

```http
POST /api/v1/builder/apps          （權限：builder.access）
{
  "name": "我的系統",                    // 必填，1–100 字
  "template_slug": "starter-internal",  // 必填——API 是模板驅動，不能建純空白 app
  "subdomain": "...",                   // 選填；撞名 422；4–63 字
  "url_name": "..."                     // 選填；未填由 name 自動產生（中文名產不出→留 null）
}
→ 201 CustomAppResponse——app_id 從回應的 id 拿，回填 .aigo/config.json
```

兩個網址欄位的契約（決定 app 網址長什麼樣，`platform-behaviors.md` §6.2）：

- **`subdomain` 落庫值＝`{租戶前綴}-{你填的值}`**，不是你填的原字串。建立前可先
  `GET /builder/apps/check-subdomain/{值}` → `{available, reason, stored_subdomain}`（prod 實打），
  組網址一律用回讀的 `stored_subdomain`／app 物件的 `subdomain`。internal 與 external 都可以有。
- **`url_name` 只允許小寫英數與連字號、不可連字號開頭結尾**（`GET /builder/apps/check-url-name/{值}`
  prod 實打，中文回 `available: false`＋這句 reason）。名稱是中文時自動產生會得到空值，
  app 物件的 `url_name` 就是 `null` 或等於 `slug`；**發布後凍結**。它只用在 internal 網址的路徑，
  external 的路徑永遠用 `slug`（§6.2 的理由）。

### 26.1 起手式模板怎麼選（★ 建立前先確認情景）

| slug | access_mode | 情景 |
|---|---|---|
| `starter-internal` | `internal` | **預設，凡有登入者都是它**。登入者＝租戶成員（員工、外部經銷商、客戶都算），Runtime 注入權限快照（`__USER_ROLES__`／`__USER_PERMISSIONS__`），沿用平台角色權限（規則 23）；誰能開由 `access_role_ids` 決定（`member-admin.md` §3） |
| `starter-external` | `external` | **例外**：只在「匿名頁必須留在 Custom App 內」時（`product-line-decision.md` §3）。終端使用者自助註冊／登入（§14），權限快照恆空、UI 要有降級路徑；執行期 API 走 `/ext/*`（SDK 自動分流）；匿名 `/pub` 要平台核可（§15.1）。**不是給外部人員登入用的模式** |

- **`access_mode` 由模板決定**——body 裡的 `access_mode` 欄位是殘留 fallback，
  模板必填所以恆被模板蓋掉。建立後不可改模式，選錯要砍掉重建
- **模板 slug 由 Phase 1.5 計畫的 app 分配表指定，不在建立時臨場判**：新建情景要先過
  §1.0 需求盤點的「誰在用」與產品線判斷；計畫未經用戶確認前不建 app
- **只用這兩支建 app**。模板商城的其他（業務）模板**不用其 slug 建 app**——那條路會照模板預設繫結
  全套 provision（灌碼、建自建表、建引用），之後要改繫結只能事後清。業務模板是**素材**：
  `GET /api/v1/templates` 盤點、`GET /api/v1/templates/{slug}/preview` 取碼，抄回本地改造、自行 provision
  （`template-workflow.md`）
- `self_built` 是 access_mode 的第三值，但它屬於 Hosted App 隨附整合，
  **不是** builder 起手式的選項，不要手動指定

### 26.2 建立後的注意事項

- app 的 `slug` 系統自動生成（如 `961273541bc6`），**不可指定**
- **起手式不是全空白**：實測 `starter-internal` seed 了 23 個檔案，
  含示範 action（`export_leads_csv.py`／`summarize_leads.py` 等 leads 範例）——
  走 Phase 0 review 時會看到，與需求無關就清掉，不要在範例上疊功能
- **★ 起手式自帶 `_template.json`，宣告 `required_egress: {"openrouter": …}`**（2026-09-09 實打時是 `openai`，2026-11-24 prod 實打已是 `openrouter`）（`starter-internal` 1.6.0／
  `starter-external` 1.4.0 皆是，2026-09-09 prod 實打；`GET /templates/{slug}` 看不到這個欄位，只有 VFS 裡看得到）：
  什麼都沒改直接發布就 409 `EGRESS_NOT_READY`。清示範時 **`actions/summarize_leads.py` 與 `_template.json`
  兩個都要刪**（只刪 action 仍擋；README、`actions/manifest.json` 的殘留不影響閘門）。刪遠端檔用
  `DELETE /builder/apps/{id}/source/files` 帶 `paths` 與 `expected_version`（缺就 400）——`aigo_sync.py` 的
  `sync_to_cloud()` 只 PATCH 不會刪，本機清掉遠端還在：`actions/` 底下的用 `full_deploy(on_remote_only="delete", delete_paths=[用戶確認過的路徑])`，
  `_template.json` 這類其他路徑用 `delete_remote_files()`。閘門規則與參數見 §8
- ⚠️ **用業務模板 slug 建 app 會當場 seed 模板定義的自建表與 Data Reference 引用**（起手式兩款不帶）——
  表照模板預設繫結建好，改繫結要事後清，而清自建表有副作用。這正是本 skill 只用 starter 建殼的理由（§26.1）；
  已經這樣建了的 app，先盤 `GET /data-center/tables` 與 `GET /refs/apps/{id}` 再決定清不清，清之前逐張確認
- 金鑰**不在建立時收**——建立後照 §25.2 確認流程先建 key，再請用戶到 Builder「服務」貼值（備案：指定環境變數或 POSIX 600 檔案）。寫入 API 見 `uat-environment.md` 附錄 A
- 複製既有 app：`POST /apps/{app_id}/duplicate` → 201

### 26.3 刪除

```http
DELETE /api/v1/builder/apps/{app_id}   （builder.access；實測回 200，之後 GET 404）
```

不像自建表有兩段式確認——**打了就刪**。代用戶刪除前必須明確確認過。

## 27. 租戶資料存取規則（Auth gate）：平台側人軸執法（2026-09 起）

> 與 `platform-behaviors.md` §12 的「App API 權限閘」是**兩條軸**：§12 是 **app 軸**
> （這支 app 宣告了哪些 API 群、audit 模式）；本節是**人軸**——租戶自己訂
> 「哪個角色對哪張表能做什麼、看得到哪幾列／哪幾欄」，由**平台**在資料函式層執法，
> app 不用也不該各自實作一套。

**現況（2026-12-11）：prod 已在執法**。執法開關 `POLICY_GATE_MODE` 自平台 v1.16.0 起 prod＝on
（`hosted-apps.md` §5 末條）；2026-12-11 在客戶的 prod 租戶實打，`GET /api/v1/data-policy/rules` 回
`policy_gate_mode: "on"`，租戶級 deny 規則讓直接打 records 回 403（§27.4 實測表）。
本節 2026-09-07 初稿時 prod 還是 off，舊文件、舊對話裡「prod off、規則不生效」的說法都已過時。

> ★ **規劃時就要用到本節，不只是 403 排查**：app 有敏感資料（薪資、個資、考核……）時，
> 資料層保護只能靠租戶級規則——action 內分流擋不了別的 App 與直接打 API（§27.4）。

### 27.1 規則長什麼樣、掛在哪

- 規則掛在 **app 之下**（Builder `/builder/{app_id}`「資料存取規則」分頁；API
  `/api/v1/apps/{app_id}/data-policy/rules`）或**租戶級**（`/api/v1/data-policy/rules`，
  `app_id=NULL`，對本租戶所有 app 生效）。寫入需 `system.admin` 或 `builder.manage_access`
- 每條規則：`subject_role_ids`（空＝所有人）× 表 × 動詞（read／create／update／delete／`*`）→
  `effect=deny`，或 `effect=restrict` 帶 **`where_dsl`**（列過濾：`{field, op, value}` 清單，
  `op` ∈ eq/ne/in/not_in/lt/lte/gt/gte/is_null，值可為 `$user.id`／`$user.employee_id`／
  `$user.role_ids`／`$user.department_id`／`$user.manager_id`）與 **`hide_columns`**（欄遮蔽）。
  另有 `kind=script` 的 Python 規則跑在租戶專屬 policy-runner（200 ms 逾時，app 碰不到）
- **欄位值域**（2026-12-11 prod 的 422 訊息原文）：`effect` ∈ `deny`／`restrict`，**沒有 allow**；
  `resource_type` ∈ `dc_table`／`erp_table`；`verb` ∈ `*`／`create`／`delete`／`read`／`update`；
  `kind` ∈ `declarative`／`script`。`name` **必填**（缺了 422）；自建表的 `resource_id` 填表的
  **實體名 `physical_name`**（或 `*`），不是顯示名
- **`kind=script` 規則不要替租戶寫**：帶 `effect` 回 422「script 列不得帶此欄位」，程式介面本 skill 沒有文件；
  存檔時**不檢查 Python 語法**（`code: "x = ("` 照樣 201，錯誤要到求值時才浮現）；`subject_role_ids`／`where_dsl`／
  `hide_columns` 帶**空陣列** `[]` 回 **500**、規則沒建出來——script 列這三欄要整個省略或給 `null`
  （2026-12-11 測試租戶實打）。宣告式（`declarative`）做得到的就用宣告式
- **判定以使用者角色為準，擁有者也不豁免**：`subject_role_ids` 為空、或與呼叫者的角色有交集才命中
  （核自 `services/data_policy/evaluator.py`）；`system.admin` **沒有**豁免（2026-12-11 prod：deny 對象設成
  「擁有者」角色，擁有者本人直接打 records 也 403）。經由 App 呼叫時判的也是使用者角色——explain 回
  `principal: {kind: "user", role_ids: […]}`
- **多條規則疊加取最嚴**：任一 deny ⇒ deny；`restrict` 的 `where` 全部 AND；`hide_columns` 取聯集
  （核自 `services/data_policy/matcher.py`）。一人掛多個角色時，任一角色命中的限制都會套到他身上
- **App 身分沒有角色**：排程、webhook、Hosted `/open/*` 這類 App 身分的呼叫，指定角色的規則一律不命中，
  只有「對所有人」（`subject_role_ids` 為空）的規則套得到；那種規則若用到 `$user.*`，對 App 身分解不出→整列 deny
  （核自 `evaluator.py`，未實打）
- 生命週期：建立時 `enabled=false`、`mode=audit`；切 `enforce` 前必過 dry-run（重放最近 100 筆
  拒絕紀錄、錯誤 0 筆才准）。`GET /apps/{app_id}/data-policy/explain?role_ids=…` 回合成視圖
  （每表每動詞 `open`｜`restricted`｜`denied`｜`unreferenced`），與執法走同一條求值路徑。
  2026-09-08 prod 實打：`POST …/rules {resource_type: "dc_table", resource_id: "*", verb: "*",
  kind: "declarative", effect: "deny"}` 201；`PATCH …/enabled {enabled: true}`、`PATCH …/mode
  {mode: "enforce"}` 皆 200（零樣本仍准）；explain 回 `{policy_gate_mode, principal:{kind, role_ids},
  verbs, rows:[{resource_type, resource_id, cells:[{verb, reference:{referenced, verb_granted},
  scope:{api_group, granted}, rule, result}]}]}`
- 被擋了看哪裡：`GET /apps/{app_id}/data-policy/decision-logs`（拒絕紀錄，含 audit 模式的 would_deny）、
  `GET /data-policy/decision-counts`（各 app 過去 24 小時 would_deny／would_restrict 計數）。
  租戶級規則的管理頁在 **`/dashboard/settings/data-policy`**（T69）；app 級在 Builder 分頁
- `where_dsl` 的 `field` 引用主鍵 `id`：ERP 面 read 自 T72（2026-09-07）起隱含放行（除非 `id` 同時被
  hide）；**write 面仍不放行 `id`／`created_at`／`updated_at`**（落地值不經綁定參數，fail-closed 判
  `policy_invalid`）——「只准改近期建立的列」這類規則 read 通、write 403 是設計
- 產品定位（ADR 0029，2026-08-18 定案）：AI GO 是**租戶自擔授權責任的 PaaS**——規則由租戶訂、
  平台執法。**這不代表 AI 可以不提**：規劃時看到敏感資料，要主動擬規則草案交租戶管理員確認（§27.4）；
  寫 code 時再把 403 接好（§27.2）。「誰能看什麼」最後由租戶拍板，但不提出來，租戶通常不知道有這層可用

### 27.2 ★ app 會撞到什麼（寫 code 時就要接住）

| 情況 | app 看到 |
|---|---|
| 命中 `deny`、或 `restrict` 的 `$user.*` 解不出（例如 app 身分、無員工列的假帳號） | **HTTP 403**，body `{reason: "policy_denied", rule_id}` |
| 管理員按「封鎖此 app 的資料存取」 | 403 `reason: "app_data_access_suspended"`；**app runtime host 會整頁顯示「資料存取暫停」**，app 自己的畫面不會渲染 |
| script 規則的 policy-runner 掛了且無快取（enforce） | 403 `reason: "runner_unavailable"` |
| 規則引用了已刪欄位／不合法運算子（enforce） | 403 `reason: "policy_invalid"` |
| create／update 的 payload **碰到** `hide_columns` 裡的欄位（碰＝違規，不論值） | 403 `reason: "hidden_column_write"`——先於 400／404 |
| read 命中 `restrict` | **不報錯**：`where` AND 進查詢（`total` 也照套）、`hide` 欄位從回應消失；同時 hide 欄位**不能**出現在 `filters`／`sort`／`order_by`／search／`count_only`——指到 hide 欄位時 `filters`／search 回 **400「未授權的篩選欄位」**（與欄位不存在同形，不是 403），`order_by` 被**靜默略過**、退回預設排序 |
| 所有可投影欄位都被 hide 蓋掉 | 403 `policy_invalid`（不會回空欄位的列） |

- **403 body 的 `reason` 才是分辨鍵**：同樣 403，`builder.access` 破口（`data-center.md` §7.5）、
  `ctx.erp` 白名單、Egress 都沒有 `reason`。有 `reason` ＝ 租戶規則擋的，**app 端改 code 無解**，
  把 `rule_id` 轉給租戶管理員到「資料存取規則」分頁看
- **App 級規則只管經過那支 App 的存取；擋得住所有入口的只有租戶級規則**：規則的 `app_id` 要是 NULL
  （租戶級）或等於這次呼叫經過的 App 才命中（核自 `services/data_policy/matcher.py` 的 `rule_matches`）。
  直接打 `/api/v1/data-center/tables/{key}/records` 沒有經過任何 App，只會命中租戶級規則；別的開發者
  在自己的 App 引用同一張表，命中的是租戶級規則加上他那支 App 的規則。所以 A App 的 App 級規則
  不會延伸到 B App，也擋不了直接存取——要保護表本身，用租戶級規則（§27.4）
- **沒有 allow，所以做不到「只放行某支 App」**：規則只能收窄，判定又看使用者角色，分不出「從 A App 進來」
  與「直接存取」。資料層的界線只能用平台角色劃
- 前端要有降級：清單少了幾欄、少了幾列是**預期行為**，不是 bug；別把 hide 欄位寫死在
  `order_by`／`filters`：`filters`／search 指到 hide 欄位回 400「未授權的篩選欄位」（與欄位不存在同形），
  `order_by` 指到 hide 欄位被靜默略過——都不是 403；`policy_invalid` 只在規則自身引用越權欄位、或所有
  可投影欄位全被 hide 時出現（核自 `app_data_proxy.py` 的 `_build_filter_clause`／`_build_order_clause`）
- Server Action 的 `ctx.db.*` 與前端 SDK 都在執法範圍；匯入、審批回呼、模板安裝走 system 身分不套人軸
- **不要在 action 裡自己重做一套角色→表的判斷去「補強」**：規則歸租戶管、平台執法；action 只做
  業務層分流（`ctx.user_permissions`），資料層交給 gate。**反過來也成立**：只在 action 分流、資料層沒有
  租戶級規則，敏感表對所有持 `builder.access` 的人是敞開的（§27.4）

### 27.3 v0 的 app 側自律模板（`auth_gate`）——與 27.1 不是同一套

marketplace 另有 `auth_gate`／`hrms_core_gated` 模板：把 `templates/auth_gate/actions/_shared/auth.py`
複製進自己的 `actions/_shared/auth.py`，action 第一行 `auth.check(ctx, resource=…, verb=…,
user_attrs=…)` 拿 `(allow, row_filter, columns)`，**row_filter 要自己接進 query**。
它**不在請求路徑上、擋不了任何人**、`user_attrs` 平台不驗、規則表 `auth_rules` 任何
`builder.access` 都能改——是自律模型，平台側 v1（27.1）才是執法點。
⚠️ 它讀 `ctx.user_role_ids`，**runner 今天（2026-09-07 main）還沒有這個屬性**（接線分支未 merge），
模組會退回空清單＝「沒有任何角色」，只有 `entity_id="*"` 的規則列會命中——方向是更嚴不是誤放行，
但表示 v0 模板現階段**做不到依角色放行**。v1 在 prod 已 on，要人軸控管用 27.1 的規則，不要再擴 v0。

### 27.4 ★ 規劃時：敏感資料的資料層保護（計畫第 1.7 項第四問）

**為什麼 action 內分流不夠**：`dev-rules.md` 規則 23 的 `ctx.user_permissions` 分流只管「從這支 App 進來」。
持 `builder.access` 的人有兩條路繞過它：

1. **直接打 REST**：`/api/v1/data-center/tables/{key}/records` 對使用者本人的 JWT **不檢查 App 引用**
   （核自 `services/data_center/app_scope.py`：`app_id is None`＝租戶使用者本人，不需引用），
   全租戶每一張自建表都能查、增、改、刪（`data-center.md` §2）
2. **在自己的 App 引用同一張表**：引用不限於建表的那支 App

能同時擋住這兩條路的，只有**租戶級**資料存取規則（§27.2「App 級規則只管經過那支 App 的存取」）。
租戶一開放員工自行開發（發 `builder.access`），這一題就不能省。

**2026-12-11 prod 實測**（客戶的 prod 租戶；測試表與 4 條租戶級規則，`app_id` 為 null；擁有者的使用者 JWT
**直接**打 `GET /api/v1/data-center/tables/{key}/records`，不經任何 App；測後規則與測試表都已刪除）：

| 規則 | 結果 |
|---|---|
| 無規則 | 200 |
| `effect=deny`、`verb=read`、`subject_role_ids=[]` | **403** `{"reason":"policy_denied","rule_id":…}` |
| deny，只對某個本人沒有的角色 | 200（指定角色有效） |
| deny，對「擁有者」角色 | **403**（`system.admin` 不豁免） |
| 同上規則（只擋 read），改打 `POST …/records` | 201（只管指定的動詞） |
| `effect=restrict`、`hide_columns=["note"]` | 200，回應沒有 `note` 欄 |

另實測：新規則是 `enabled=false`、`mode=audit`；沒有拒絕紀錄時 `PATCH …/enabled`、`PATCH …/mode {"mode":"enforce"}` 直接 200。

**規劃步驟**（產出「資料保護表」，與授權架構表並列；`member-admin.md` §1 第四問）：

1. **列敏感表與敏感欄**：薪資、個資（身分證、住址、電話）、考核、醫療、財務明細……沒有就寫「無敏感資料」，這題就結束
2. **每張表定三件事**：哪些角色**完全不能碰**（`deny`，可只擋某些動詞）；哪些角色**只能看自己的列**
   （`restrict` 的 `where_dsl`，例：`{field: "employee_id", op: "eq", value: "$user.employee_id"}`）；
   哪些角色**看不到哪幾欄**（`restrict` 的 `hide_columns`）
3. **查角色重疊**：規則疊加取最嚴（§27.1），一人多角色時任一角色的限制都會套上。有權看全表的人
   不能同時掛被限制的角色——例如 HR 也掛著「一般員工」，「一般員工只看自己」那條會讓 HR 也只看到自己。
   角色要設計成互斥，或規則只對「不該看」的角色下
4. **查 App 身分的路徑**：排程、webhook、Hosted `/open/*` 要讀這張表時，指定角色的規則對它們不生效；
   「對所有人」的規則若用 `$user.*`，它們會整列 403（§27.1 末條）
5. **查外部人員**：沒有員工列的帳號，`$user.employee_id` 類值解不出→整列 deny（`member-admin.md` §1 陷阱）
6. **寫成租戶級規則草案**（JSON，`resource_id` 用實體名、`name` 必填）放進計畫，交租戶管理員確認
7. **上線順序**：用戶同意後才建（建立屬寫入，過 `data-operations.md` §3.5 寫入閘門）→ 先 `enabled=true`
   留在 `audit`，用 decision-logs 看會擋到誰 → 確認後切 `enforce` → 用一般員工帳號實測 App 的關鍵路徑

**資料保護表**：

```
| 表（實體名） | 敏感欄 | 角色 → 處置（deny 動詞／只看自己的列／隱藏欄） | 排程／webhook 會讀嗎 | 規則草案 |
```

沒有敏感資料就一列：`| — | — | 無敏感資料，不設規則 | — | — |`。

**租戶開放員工自行開發時的角色設計**（同一張授權架構表裡寫清楚）：

- `builder.access`：可讀寫全租戶所有自建表（上面第 1 條路）。發給誰，誰就碰得到所有沒被規則保護的表
- `builder.manage_access`：可以**改、刪資料存取規則**（§27.1 寫入權），等於能拆掉保護——不能發給一般開發者
- `builder.publish`：誰把關上線（App 改版、常駐這類設定也是這一把，§28）
- 一般開發者角色本身也要列進資料保護表：敏感表對它通常是 `deny`

**未實測**：只有 `builder.access` 的非管理員帳號本人、資料中心 UI、App action（`ctx.db`）路徑的實打結果。
多角色疊加、App 身分不套指定角色的規則兩項是核自原始碼，未實打。

## 28. 執行模式：冷啟動／常駐（`always_on`，租戶自選；v1.13.0 起上 prod）

已發布 app 的 runner 預設 **scale-to-zero**：閒置後縮到 0，下一次呼叫 action 要等 pod 拉起
（第一發明顯慢、甚至逾時）。租戶可把單支 app 切成**常駐**（隨時保留一個實例）：

```http
PATCH /api/v1/builder/apps/{app_id}/runtime-settings   （builder.publish）
{"always_on": true}
→ {"app_id", "always_on", "effective_mode": "always_on"|"scale_to_zero",
   "locked_reason": null|"messaging_trigger", "apply_state": "applied"|"skipped"|"failed"}
```

- UI 在 Builder 列表的 App 設定 Dialog「執行模式」radio；權限與「能發布」同一把（`builder.publish`）
- **免費租戶 403 `ALWAYS_ON_REQUIRES_PAID_PLAN`**（T43：免費方案不提供常駐）；**未發布 422
  `RUNTIME_SETTINGS_REQUIRE_PUBLISHED`「App 發布後才能設定執行模式」** 不寫
  （2026-09-08 prod 實打：發布前 422、發布後 `{always_on: true, effective_mode: "always_on",
  locked_reason: null, apply_state: "applied"}`，切回 false 即 `scale_to_zero`）
- **綁了通訊渠道（messaging trigger）的 app 一律常駐**：`always_on=false` 照存但不生效，
  回 `locked_reason: "messaging_trigger"`，UI 鎖定不可切——trigger 要常駐收訊息
- `apply_state` 是 k8s 重套結果，設定已落 DB；`failed` 不代表沒存，稍後 publish 會再套
- 草稿（draft runner）**固定冷啟動**，本設定只作用於已發布 runner
- **縮到零時 pod 的 `/tmp`（emptyDir）與程序記憶體一起消失**——action 寫在本機的 `.json`／sqlite
  不是資料層，常駐也擋不住 publish 換 revision；業務資料與 app 狀態一律落表（§19「禁止項」）
- **怎麼讀回現況**（2026-09-11 測試租戶實查，當時以 prod openapi 核對＋實打）：Builder 線**只有 `PATCH`，沒有
  `GET /runtime-settings`**（該路徑只存在於 Hosted 線）；`GET /builder/apps/{id}` 明細（`CustomAppResponse`）
  **也不含** `always_on`。唯一的讀回點是**列表** `GET /api/v1/builder/apps`——`CustomAppListItem`
  每筆帶 `always_on` 與 `has_messaging_trigger`。
  ⚠️ 列表的 `always_on` 是**存的設定值、不是生效值**：實查到的那支綁通訊渠道的 app
  `always_on=false` 但 `has_messaging_trigger=true`，實際是常駐——兩個欄位要一起讀。
  （同一次實查：該租戶 66 支 app 的 `always_on` 全是 `false`，這就是這條線的常態）
- 常駐會佔租戶機器的保留量（運算資源頁「App 佔用」卡把常駐 app 的副本 0 也列出來）；
  共用池租戶要考慮 ResourceQuota，撞牆症狀見 SKILL.md 錯誤處理的 503 `quota_hint`
- **per-app CPU／記憶體上限（`runner_resources`）沒有租戶 UI**——Builder App 這組值由 ops 直改 DB；
  Hosted App 才有 `resources` 自設（`hosted-apps.md` §4.1）

### 28.1 `always_on` 決策閘（★ Custom App 線；預設 `false`，**絕大多數 Custom App 就是冷啟動**）

與 `hosted-apps.md` §3.0 同一套立場，但 **Custom App 只剩一題**：Builder App 的 action 是
request/response，沒有「容器內排程」與「長連線」兩題（平台排程是入站請求、會喚醒縮到零的 runner；
綁通訊渠道的 app 平台自己鎖常駐），剩下的只有冷啟動等待。

**預設結論是「關」，而且不必每支 app 都主動去問 owner。** 多數 Custom App 是內部業務介面，
閒置後第一個人等幾十秒是可接受的；「第一發慢」本身不是開的理由，純排程／批次／webhook app 一律不開。
只有**命中即時互動訊號**才問那一題：owner 自己提到現場等待（櫃檯、掃碼、來電查詢、客戶在線上等回覆）、
或需求寫明「幾秒內要出結果」。沒有訊號就直接寫 `常駐＝關（預設）`，不用在計畫裡追加問答。

| 命中訊號後問 owner 的業務問題 | 答案 | 設定 |
|---|---|---|
| 「閒置一陣子後，第一個人打開要等 **N 秒**能不能接受？」——要問出實際容忍秒數，不要預設「快比較好」 | 忍得了（或答不出具體場景） | **`false`**（預設，不要動） |
| 同上 | 忍不了，且說得出是哪個場景在等 | `true`，並寫下秒數與場景 |

**判「開」之後還有兩個前提要先確認，否則寫進計畫也設不上去**：

- **租戶方案**：免費租戶 `PATCH` 直接 403 `ALWAYS_ON_REQUIRES_PAID_PLAN`——開不了。
  此時不要把「已開常駐」寫進計畫，改成「已知冷啟動等待 N 秒，方案不支援常駐」攤開給 owner，
  或走減少冷啟動影響的設計（前端先給 loading 與預期秒數、把第一次呼叫提前到使用者還在填表時）
- **時序**：未發布 422 `RUNTIME_SETTINGS_REQUIRE_PUBLISHED`——只能在**首次 publish 之後**才設，
  所以這是交付前的一步，不是建 app 當下的一步

agent 不自行開、也不把「要不要常駐」丟給 owner 選。決策的落點：
**需求盤點表 §四.1-B ＋ app 分配表該列**（`new_app_requirements_template.md`），
交付前在里程碑清單核對一次（SKILL.md「驗證流程快速參照」）：用 **`GET /api/v1/builder/apps`
列表**讀回該 app 的 `always_on`（Builder 線沒有 `GET /runtime-settings`、明細也不帶這個欄位，見 §28 末列），
**必須等於計畫 app 分配表那列的結論**；讀到 `true` 就要拿得出「理由 X；退場條件 Y」，拿不出來＝未通過。
接手別人建的 app 用同一支列表看現況（UI 則在 Builder App 設定 Dialog 的「執行模式」radio）。
綁了通訊渠道的 app 列表會是 `always_on=false` ＋ `has_messaging_trigger=true`——**平台鎖的常駐**
（`locked_reason: "messaging_trigger"`），不必填也不算違反本閘。

## 29. 存取通道端點總表：internal／external／匿名／Hosted（★ 四條通道，四種憑證）

> 核自 `backend/app/main.py` 的 router 掛載與各 router 的 `Depends`（2026-09-09；當時另以 prod
> openapi 逐條對照 `/ext`、`/pub`、`/open` 三組路徑與原始碼一致——平台後來已停供 openapi，本表即權威）。**同一種資料在四條通道各有一組前綴，憑證不能互換。**

| 通道 | 誰在用 | 憑證 | 前綴 | 權限閘 |
|---|---|---|---|---|
| **internal** | internal Custom App 前端（登入者） | `__APP_TOKEN__`＝app-scoped JWT（代表登入者；`POST /app-scoped-token/{app_id}`／`app-runtime-session` 發） | `/api/v1/data-center`、`/proxy/{app_id}`、`/actions/apps/{app_id}`、`/storage`、`/approvals`、`/ai-hub`（`ai-hub.md` §5）（★ `/refs` 與平台管理面**不在** route catalog 內，今天打得到是 audit 放行，見下） | 登入者的權限（自建表記錄 CRUD 掛 `builder.access`，§7.5；預設表看 Data Reference 授權） |
| **external** | external／self_built Custom App 前端（app 使用者） | `__APP_TOKEN__`＝`custom-app-auth` 發的使用者 token（claim 帶 `custom_app_id`） | `/api/v1/ext/{data-center,proxy,actions,storage,data,compile,preview-token,runtime-errors,ai-hub}`＋`/custom-app-auth/{slug}/*`（另有 `/ext/request-evidence` JWKS，SDK 不用） | app 脈絡，不驗使用者權限；別種憑證一律 401「無效或已過期的 Token」（實打） |
| **匿名** | 未登入訪客（只有 external／self_built 可開） | 無 | `/api/v1/pub/{data-center,proxy,data}/{slug}/…`（**唯讀**：只有 GET／`query`） | 表要 `is_public_readable`＋app 開旗標＋**平台核可**（§15.1）；120 次/分/IP |
| **Hosted／self_built 後端** | Hosted App 容器、第三方自建應用 | `Authorization: Bearer <API key>`（容器內 `AIGO_API_TOKEN`；`X-API-Key` 相容） | `/api/v1/open/{data-center,proxy,data,members,storage,ai-hub}`（`/open/members` 只有 `GET /{user_id}/context`，prod v1.15.4 起；`storage`／`ai-hub` prod v1.16.0 起，另需 scope 開關，`hosted-apps.md` §5.2） | app 身分（API key 本身沒有 user；internal Hosted 的登入者由 proxy 注入 header 帶進來）；預設表零授權起步，600 次/分/key（`hosted-apps.md` §5） |

同一張表的四條路徑（自建表記錄為例；預設表把 `data-center/tables/{key}/records` 換成 `proxy/{table}` 即可）：

| 動作 | internal | external | 匿名 | open |
|---|---|---|---|---|
| 列表 | `GET /data-center/tables` | `GET /ext/data-center/tables` | `GET /pub/data-center/{slug}/tables` | `GET /open/data-center/tables` |
| 查 | `GET /data-center/tables/{key}/records` | `GET /ext/data-center/tables/{key}/records` | `GET /pub/data-center/{slug}/tables/{key}/records` | `GET /open/data-center/tables/{key}/records` |
| 增 | `POST …/records` | `POST /ext/…/records` | — | `POST /open/…/records` |
| 改 | `PATCH …/records/{id}` | `PATCH /ext/…/records/{id}` | — | `PATCH /open/…/records/{id}` |
| 刪 | `DELETE …/records/{id}` | `DELETE /ext/…/records/{id}` | — | `DELETE /open/…/records/{id}` |
| 預設表 proxy | `GET …/{table}`、`POST …/{table}/query`、`POST …/{table}`、`PATCH`／`DELETE …/{table}/{row_id}`（★ **單列 GET 不存在**，見下） | `/ext/proxy/{table}`（無 `app_id`） | `GET /pub/proxy/{slug}/{table}`、`POST …/query` | `/open/proxy/{table}` |
| 跑 action | `POST /actions/apps/{app_id}/run/{name}` | `POST /ext/actions/run/{name}`（已發布讀 published；未發布 fallback 草稿；無 `use_dev`） | — | —（Hosted 沒有 action） |
| 結構操作（建表／欄位） | `/data-center/tables…`（建改 `datacenter.schema_write`；刪除 `system.admin`） | **無** | **無** | **無** |
| **身分與 ACL 的來源** | `__USER_ROLES__`／`__USER_PERMISSIONS__` 快照＋action 的 `ctx.user_permissions`／`ctx.user_id`（★ **不是** `/members`，見 `member-admin.md` §3.6） | app 脈絡的使用者，**沒有**平台角色（快照恆為空陣列） | 無身分 | internal Hosted：proxy 注入 `X-Aigo-User-Id`／`-Tenant-Id`／`-App-Id`／`-Population`（client 自帶的會被剝），角色／權限用 API key 打 `GET /open/members/{user_id}/context`；`/api/v1/members*`、`/auth/me` 仍一律 401。public Hosted／第三方後端沒有 user（`hosted-apps.md` §6） |

★ **預設表 proxy 面的兩條寫入契約**（2026-09-16 測試租戶實打，自己寫 client 或用本地腳本時會踩）：

| 打法 | 結果 |
|---|---|
| `POST /proxy/{app}/{表}` body `{"data": {...}}` | **201** |
| `POST /proxy/{app}/{表}` body 裸物件 `{"name": …}` | **400「無有效欄位資料」** |
| `PATCH /proxy/{app}/{表}/{row_id}` body `{"data": {...}}` | 200 `{"id":…,"updated":true}` |
| `DELETE /proxy/{app}/{表}/{row_id}` | 204 |
| **`GET /proxy/{app}/{表}/{row_id}`** | **405 Method Not Allowed** |

- **寫入 body 必須包一層 `data`**（handler 取的是 `payload.get("data", {})`）。這與 records 面同一條契約，
  但**反應不同**：records 面裸物件是靜默忽略後 422 抱怨必填欄（`data-center.md` §7），
  proxy 面是明確 400——proxy 這側比較好認。前端 `db.ts` 的 `insert()`／`update()` 已經包好（§3 的 DB Proxy 段）。
- **`{row_id}` 只支援 PATCH／DELETE，沒有單列 GET**。取單列走列表或 `POST …/query` 過濾；
  照「`…/{row_id}`」的字面直打 GET 會拿到 405。

★ **打錯「面」的錯誤訊息會指向錯的方向**（2026-09-16 實打）：

```
GET /api/v1/data-center/tables/hr_employees/records
  → 404 {"detail":{"error":"table_not_found","message":"自建表不存在：hr_employees"}}
```

**「自建表不存在」＝你走錯面了**，不是「這張預設表在這個租戶沒有／名字拼錯」。
預設表要走 `/proxy/{app_id}/{表}`（上表那一列）。反過來也一樣：自建表打 proxy 面不會通。

- **不要在 app 內硬編任何一組前綴**：SDK 讀 `__IS_EXTERNAL__` 自動分流（§6.0）。本地腳本要重現
  external 鏈路時先走 §14 登入拿使用者 token，再打 `/ext/*`；拿平台 JWT 或 app-scoped token 打
  `/ext/*` 是 401「無效或已過期的 Token」（§12 的實打）。
- `/pub/*` 沒有寫入端點——匿名頁的「送出表單」要嘛做成 external 使用者登入後寫，要嘛由
  Server Action 代寫（action 只能被已登入者觸發）。
- Server Action 內的 `ctx.db`／`ctx.erp` 走第五條通道 `/internal/ctx/invoke`（invocation token，
  不驗使用者權限，`data-center.md` §7.5）——它不在上表，因為前端碰不到。
- `/ext/data`、`/open/data`、`/pub/data` 是 legacy CustomObject 的對應面（`data-center.md` §8），
  只讀不加。

🚨 **internal 這一列「打得到」≠「是 app 的能力」。** app-scoped token 的可呼叫面由平台的
route catalog 界定（`core/app_scope_routes.py` 的 `BROWSER_ROUTES`），未登記的路由被判
`allowed=False, reason=route_not_registered`——但那個判定**只有 `APP_SCOPED_TOKEN_MODE=enforce`
才轉成 403**，`audit` 記完 log 就放行，而 prod／UAT 現役值都是 `audit`
（`infra/k8s/{prod,uat}/backend.yaml`）。2026-09-16 測試租戶實打：一個 `scopes` 只有
`["db.read"]` 的 app-scoped token，打 `/api/v1/members`、`/members/roles`、`/invitations`、
`/auth/me`、`/refs/available-tables` **全部 200**。

⇒ **判一支端點 app 能不能用，不能靠自己打一次的狀態碼**：要看它在不在上表登記的前綴內，
以及**一般使用者**（不是開發者帳號）有沒有那支端點要的 permission。身分與 ACL 該從哪裡拿，
見 `member-admin.md` §3.6。


---

## 30. 前端資料狀態：載入中／有資料／空資料／錯誤，加上送出中（★ 核心規則 30 的寫法）

> 規則本體在 `dev-rules.md` 規則 30；這節是寫法。新專案腳手架（`aigo_scaffold.py`）已帶
> `src/components/DataState.tsx`、`App.css` 的 `.skeleton`／`.state-box` 樣式與示範用的 `DashboardPage`，
> 既有 app 沒有的話照下面補上。

### 30.1 哪些畫面要做

**只要畫面上的內容要等 API 才出得來，就要做四態**——不只啟動那一次：

| 時機 | 常見漏法 |
|---|---|
| app 啟動 | 長 API 成功後才第一次渲染 → 8 秒空渲染誤報（`platform-behaviors.md` §11） |
| 換頁、開明細 | 新頁面先渲染成「沒有資料」，資料到了才跳出來 |
| 切篩選、翻頁、搜尋 | 舊結果還掛在畫面上，看起來像新結果；快速切換時舊回應晚到、蓋掉新結果 |
| 重新整理、送出後重抓 | 整頁閃成空白 |
| 送出（新增／修改／刪除／`runAction`） | 按鈕沒鎖，連點兩下送兩次 |

### 30.2 四態怎麼分

- **用一個狀態欄位分出載入中／有資料／錯誤**，空資料是「有資料但長度 0」。不要用 `data` 初始值 `[]`
  兼當載入中——那樣載入中與空資料長得一模一樣
- **錯誤一定要渲染出來**並給「重試」。`runAction` 在 HTTP 非 2xx 或 action 回 `status: "error"` 時會
  **throw `Error`**（訊息取 `detail`／`error`），`catch` 之後只 `console.error` 的話畫面會永遠停在載入中
- **快速切換時丟掉過期的回應**：`useEffect` 清理時標記作廢，晚到的舊回應不寫回 state

```tsx
import React, { useCallback, useEffect, useState } from "react";
import { runAction } from "../action";
import DataState from "../components/DataState";

type Load<T> =
  | { status: "loading" }
  | { status: "ready"; data: T }
  | { status: "error"; message: string };

export default function OrdersPage() {
  const [keyword, setKeyword] = useState("");
  const [state, setState] = useState<Load<any[]>>({ status: "loading" });
  const [reloadKey, setReloadKey] = useState(0);
  const reload = useCallback(() => setReloadKey((k) => k + 1), []);

  useEffect(() => {
    let stale = false;                        // 篩選又變了 → 這次的回應作廢
    setState({ status: "loading" });          // 不沿用上一個篩選的結果
    runAction("list_orders", { keyword })
      .then(({ data }) => { if (!stale) setState({ status: "ready", data: data?.items ?? [] }); })
      .catch((e: Error) => { if (!stale) setState({ status: "error", message: e.message }); });
    return () => { stale = true; };
  }, [keyword, reloadKey]);

  return (
    <div className="page-content">
      <input value={keyword} onChange={(e) => setKeyword(e.target.value)} placeholder="搜尋" />
      <DataState
        loading={state.status === "loading"}
        error={state.status === "error" ? state.message : null}
        empty={state.status === "ready" && state.data.length === 0}
        emptyText={keyword ? "找不到符合的訂單，換個關鍵字試試" : "還沒有訂單"}
        onRetry={reload}
      >
        {state.status === "ready" && state.data.map((o) => <div key={o.id} className="card">{o.name}</div>)}
      </DataState>
    </div>
  );
}
```

- 列表已經有資料、只是在重抓（例如送出後刷新）時，可以保留舊資料並在上方顯示小的「更新中」，
  不要整頁換回 skeleton；但**換了篩選條件就必須清掉舊資料**，否則使用者會把舊結果當成新結果
- skeleton 的形狀盡量接近真正的內容（幾行列表、幾張卡片），切換時版面不會大幅跳動

### 30.3 送出中：鎖按鈕、回應回來才解鎖

```tsx
const [saving, setSaving] = useState(false);

async function handleSave() {
  if (saving) return;                         // 擋住連點與 Enter 連按
  setSaving(true);
  try {
    const { data } = await runAction("save_order", form);
    if (data?.approval_status === "pending" || data?.pending_approval) {
      toast(data.approval_message || data.message || "已送出簽核，待核准後生效");  // 規則 24：不是失敗、不要重試
    } else {
      toast.success("已儲存");
    }
    reload();
  } catch (e) {
    toast.error((e as Error).message || "儲存失敗，請稍後再試");
  } finally {
    setSaving(false);
  }
}

<button className="btn btn-primary" onClick={handleSave} disabled={saving}>
  {saving ? "儲存中…" : "儲存"}
</button>
```

- 在 AI GO 這不只是 UX：預設表寫入命中簽核時，連點兩下就是**兩筆記錄＋兩張簽核單**（`§24.2`）
- 會花比較久的動作（匯入、批次、呼叫外部服務、冷啟動後的第一次 action）在按鈕旁說明大概要等多久；
  不開常駐的 app 第一次呼叫可能要多等幾秒（§28.1）
- 刪除這類不可逆動作要先在畫面上確認（`confirm()` 在 Shadow DOM 不可用，用頁內對話框，核心規則 11）

### 30.4 共用元件 `DataState`（腳手架內建）

```tsx
// src/components/DataState.tsx
import React from "react";

type Props = {
  loading: boolean;
  error?: string | null;
  empty?: boolean;
  emptyText?: string;
  onRetry?: () => void;
  rows?: number;                              // skeleton 列數
  children?: React.ReactNode;
};

export default function DataState({ loading, error, empty, emptyText = "目前沒有資料", onRetry, rows = 3, children }: Props) {
  if (loading) {
    return (
      <div aria-busy="true" aria-live="polite">
        {Array.from({ length: rows }).map((_, i) => <div key={i} className="skeleton" />)}
        <span className="sr-only">載入中…</span>
      </div>
    );
  }
  if (error) {
    return (
      <div className="state-box state-error" role="alert">
        <p>資料載入失敗：{error}</p>
        {onRetry && <button className="btn btn-primary" onClick={onRetry}>重試</button>}
      </div>
    );
  }
  if (empty) return <div className="state-box">{emptyText}</div>;
  return <>{children}</>;
}
```

### 30.5 交付前自查（Phase 5 第 10 項）

逐頁過一次，每一格都要答得出「畫面上看到什麼」：

- [ ] 啟動到第一個畫面之間有 skeleton／載入中，不是空白
- [ ] 每個會抓資料的畫面：載入中、空資料、錯誤三種各長什麼樣（錯誤可把 action 名稱暫改錯、或斷網試）
- [ ] 換篩選／翻頁時舊資料會清掉，快速連切不會被舊回應蓋掉
- [ ] 每個送出按鈕送出中會停用、有「處理中」字樣，失敗會解鎖並顯示原因
- [ ] 存一筆、刪一筆之後畫面不切回整頁「載入中」、捲動位置沒跳（`dev-rules.md` 規則 38）：就地更新或只重抓會變的表
- [ ] 命中簽核時顯示「已送簽核」，不是成功也不是失敗
- [ ] 畫面上沒有多餘的副標與說明文字（`dev-rules.md` 規則 35）：逐段問「拿掉它使用者會不會卡住」，不會就刪；
      上面幾格的狀態文字不在此列
- [ ] 介面上沒有 emoji（`dev-rules.md` 規則 36）：標題、按鈕、狀態標示、toast、空資料與錯誤文字逐一看過；
      圖示用 `lucide-react`。使用者輸入或資料裡本來就有的 emoji 不在此列

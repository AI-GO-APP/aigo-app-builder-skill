# 使用者授權架構與成員／角色管理

> **定位**：兩個入口共用本檔——
> ① `SKILL.md` Phase 1.5 計畫第 **1.7 項「授權架構選型」**的 SSOT（新建與遷入兩條路都走）；
> ② 資料操作線的一條 playbook：以**登入者本人**的 JWT 批次建邀請連結、增刪改查角色，
> 不建 app、不走 `/open/*`、不用 app 憑證。
> 端點、權限與後端硬閘核自 ai-go `main`（2026-09-08，v1.13.1 之後）：
> `backend/app/api/invitations.py`、`members.py`、`core/permissions.py`、`core/invite_links.py`、
> `infra/auth-proxy/internal/core/cookies.go`。

---

## 目錄

- 0. 立場（★ 判任何授權問題前先讀）
- 1. 授權架構選型（計畫第 1.7 項）
- 2. 端點與權限對照
- 3. app 角色白名單 `access_role_ids`（兩條產品線）
- 4. 邀請：批次建連結的固定流程
- 5. 角色 CRUD 流程
- 6. Hosted internal app 收到的身分：四個注入 header ＋ context 查詢
- 7. 既有系統的使用者搬遷
- 8. 回應怎麼讀（2026-09-08 測試租戶擁有者帳號實打；★ 標記＝實測字串）
- 9. 這條線不做的事

---

## 0. 立場（★ 判任何授權問題前先讀）

- **AI GO 的帳號體系是內外人員共用的**：員工、外部經銷商、合作夥伴、客戶……凡是要**登入**的人
  都是**租戶成員**，差別只在掛什麼**角色**。角色決定「能做什麼」（permissions），
  app 的角色白名單 `access_role_ids` 決定「看得到哪支 app」（§3）。
- 因此**「誰在登入」不再決定 app 模式**：只要有登入者，Custom App 一律 `starter-internal`、
  Hosted App 一律 `visibility=internal`。「員工後台＋客戶前台」不是拆成兩種模式的理由——
  同一支 internal app 用角色分流，或拆成兩支 internal app 各掛不同 `access_role_ids`。
- **不在 app 內另建使用者表、角色表、登入流程**（`dev-rules.md` 規則 23）。遷入案的 `users` 表
  也不例外（§7）。
- 「角色群組」在平台裡**沒有獨立物件**——`Role` 只有 `category` 分類欄（如 `System`、`Sales`）。
  你要的「外部經銷商群組」就是一個角色，`category` 填 `External` 之類方便管理員辨識。
- Custom App 的 `external` 模式**不是**「給外部人用」的意思，它只對應一種需求：
  **Custom App 內要有不登入就能看的匿名頁**，而且拆不成 Hosted public 靜態站。
  沒有這個需求就不要提它；有這個需求先評估 Hosted public（`product-line-decision.md` §3 問題二），
  真的判進 external 才讀 `custom-app-dev-guide.md` §14／§15，並把「平台核可、無 SLA」列進計畫。

## 1. 授權架構選型（計畫第 1.7 項）

輸入：§1.0 需求盤點的「使用者群」清單、1.5 的 app 分配表。四問問完填表，缺一不算完成計畫。

| # | 問什麼 | 決定什麼 |
|---|---|---|
| 一 | **有哪些使用者群**？（員工的哪些部門、外部經銷商、客戶、稽核……） | 每群一個角色：沿用租戶既有角色，或**新開**（§5）。新開的角色列出 permissions，且必須是建角色者權限的**子集**（§2） |
| 二 | **每支 app 誰能開**？ | `access_role_ids`（§3）。空＝全租戶成員都能開；只給特定群就填角色 id。**兩條產品線都有這個欄位** |
| 三 | **人怎麼進來**？已是成員／要邀請／從既有系統搬遷 | 邀請走 §4（一人一連結、落點直達 app）；搬遷走 §7 |
| 四 | **有沒有敏感資料、要不要資料層保護**？（薪資、個資、考核……；租戶有沒有開放員工自行開發） | 有＝擬**租戶級**資料存取規則草案，產出**資料保護表**（`custom-app-dev-guide.md` §27.4）；沒有＝寫「無敏感資料」 |

**產出：授權架構表**（寫進計畫，與 app 分配表並列；用戶確認後照表建角色、設白名單、發邀請）：

```
| app（alias） | 模式 | access_role_ids（角色名） | 角色 → permissions（新開／沿用） | 進入方式／邀請落點 |
```

預設情況一列：`| <alias> | starter-internal | （空＝全租戶成員） | 沿用既有角色 | 已是成員 |`。

**第四問的產出：資料保護表**（格式與規劃步驟在 `custom-app-dev-guide.md` §27.4）。沒有敏感資料也要寫一列
`| — | — | 無敏感資料，不設規則 | — | — |`，讓「判過了」被看見。

> ★ **為什麼要問**：action 內用 `ctx.user_permissions` 分流（`dev-rules.md` 規則 23）只管「從這支 App 進來」。
> 持 `builder.access` 的人可以直接打 REST 讀寫全租戶所有自建表，也能在自己的 App 引用同一張表。
> 擋得住這兩條路的只有**租戶級**資料存取規則；規則只有 deny／restrict、沒有 allow，判定看使用者角色，
> 所以資料層的界線只能用平台角色劃，做不到「只放行某支 App」。

**填表時要攤開的陷阱**（每條都在計畫裡明寫，不留到上線）：

- **非員工帳號沒有員工列**：租戶「資料存取規則」（Auth gate，`custom-app-dev-guide.md` §27）的
  `restrict` 規則若用到 `$user.employee_id`／`$user.department_id`／`$user.manager_id`，
  對經銷商這類帳號**解不出→整列 deny→403 `policy_denied`**（enforce 後）。
  對外部人員的角色，規則只能用 `$user.id`／`$user.role_ids`，或把用到員工欄位的規則只對員工角色下
  （`subject_role_ids`；規則沒有 allow，「另設規則放行」做不到）；
  計畫裡要提醒租戶管理員這一點。
- **租戶開放員工自行開發（發 `builder.access`）時**：`builder.access` 等於能讀寫全租戶所有自建表，
  包括別的 App 的表；`builder.manage_access` 能改、刪資料存取規則（等於能拆掉保護），不發給一般開發者；
  `builder.publish` 決定誰把關上線。授權架構表要寫出「開發者」角色拿哪幾把，敏感表在資料保護表裡對它通常是 `deny`
- **有權看全表的角色不要同時掛被限制的角色**：規則疊加取最嚴，一人多角色時任一角色的限制都會套上
  （例：HR 也掛「一般員工」，「一般員工只看自己」那條會讓 HR 只看到自己；`custom-app-dev-guide.md` §27.4 第 3 步）
- **Hosted internal app 內依角色分功能**：容器從 `X-Aigo-User-Id` 認人，再用 app API key 打
  `GET /api/v1/open/members/{user_id}/context` 取 `role_ids`／`permissions`（§6，prod v1.15.4 已有），
  判斷放在 app 伺服端；門口仍用 `access_role_ids` 粗分。
- **判斷授權用 permission 標籤，不用角色名**（角色可被改名，`dev-rules.md` 規則 23）。
- **經銷商角色的 permissions 從空集合起步**：Custom internal app 的資料存取走 Server Action
  （app 憑證，`dev-rules.md` 規則 31），成員本身不需要模組權限就能用 app；只有 app 前端要直呼
  模組 REST 或平台功能頁時才逐項加。權限給多了，這個人在平台主站也拿得到——
  `system.*`、`hr.*`、`accounting.*` 這類不要給外部人員。
- **`ai.hub.invoke`：internal app 前端直接用 `AI_SDK` 時，每個要用 AI 的角色都要有**（平台 AI 端點以
  使用者權限把關；走 Action `ctx.ai` 則不需要）。它會讓這個人也能在主站直接花租戶的 AI Credit，
  所以外部人員角色預設不給——外部人員要用 AI 功能時，把 AI 呼叫放進 Action → `ai-hub.md` §5。
  ⚠️ **平台的預設角色都沒有 `ai.hub.invoke`**（只有 `system.admin` 自動有），授權架構表要逐一列出要開的角色；
  它在角色設定裡叫「平台 AI（AI Hub）呼叫」，和 `ai.access`（AI 助手 Cowork）是兩個權限。
- **邀請一人一連結、48 小時過期、受邀者要驗證信箱**（§4 邊界）——批次邀請經銷商時要規劃
  誰轉交連結、過期怎麼重發。

## 2. 端點與權限對照

| 動作 | 端點 | 需要的權限 |
|---|---|---|
| 建邀請（回連結） | `POST /api/v1/invitations`，body `{email, name, role_ids[], redirect_url?, send_email?}` → 回 `token`、`chat_invite_link` | `system.invitations` |
| 列／作廢邀請 | `GET /api/v1/invitations`、`DELETE /api/v1/invitations/{token}` | `system.invitations` |
| 列成員（含 email／roles／permissions） | `GET /api/v1/members` | `hr.member_manage`（★ 一般成員打會 403，見下方「不要拿它做 app 的 ACL」） |
| 邀請成員（另一入口） | `POST /api/v1/members`（body 含 `role_ids`、`redirect_url`、`send_email`）→ 回 `chat_invite_link`；`POST /members/{id}/resend-invite` 重寄 | `hr.member_manage` |
| 列角色 | `GET /api/v1/members/roles` | **登入即可**（掛 `get_current_user`，不是 `system.roles_manage`；核自 `api/members.py` 的 `list_roles`，2026-09-16 測試租戶實打 200） |
| 建角色 | `POST /api/v1/members/roles`，body `{name, comment?, category?, permissions[]}` | `system.roles_manage` |
| 改角色（含權限字串） | `PUT /api/v1/members/roles/{role_id}` | `system.roles_manage` |
| 刪角色 | `DELETE /api/v1/members/roles/{role_id}` | `system.roles_manage` |
| 改成員角色 | `PUT /api/v1/members/{id}`，body `role_ids[]` | `hr.member_manage` |
| Custom App 角色白名單 | `PATCH /api/v1/builder/apps/{app_id}/settings`，body `{access_role_ids: [...]}` | `builder.manage_access` ＋ **擁有者層**（`ensure_custom_app_owner`：app 建立者 `user_id` 或 `system.admin`；協作者與其他人回 404「App 不存在」；只收登入 session） |
| Hosted App 可見度與白名單 | `PUT /api/v1/hosted-apps/{id}/access-settings`，body `{visibility, access_role_ids}` | `hosted_apps.deploy`，再收窄到 app 的 `created_by`／admin |
| Custom App 協作者名單（§3.7） | `GET /api/v1/builder/apps/{app_id}/collaborators` | `builder.access` ＋ 管理者（建立者／協作者／`system.admin`） |
| 加／移除協作者（§3.7） | `POST …/collaborators` body `{user_id}`（201）；`DELETE …/collaborators/{user_id}`（204） | `builder.access` ＋ 擁有者層（POST）；DELETE 擁有者可移除任何人、協作者只能移除自己 |
| 轉移 Custom App 建立者 | `POST /api/v1/builder/apps/{app_id}/transfer-ownership`，body `{new_owner_id}` | 登入 ＋ 擁有者層（建立者本人或 `system.admin`） |
| 直接建 pending 使用者（不寄邀請信） | `POST /api/v1/invitations/admin-users`，body `{email, name?}` → 回 `user_id`，之後用 `POST /invitations {user_id}` 發連結 | `system.invitations` |
| 管理員重設成員密碼 | `POST /api/v1/members/{id}/reset-password` → 產生臨時密碼並強制下次登入改密；不可重設自己或其他 `system.admin` | `hr.member_manage`（★ 寫入閘門：影響他人登入，只在用戶明確交辦時執行，不代操作） |

**憑證**：這些端點都掛 `require_permission(...)`，**只有真人 JWT 打得到**——
`aigo_auth.get_token()` 取的就是登入者本人的平台 JWT。隨附整合 API Key 只走 `/open/*`、
Deploy Token 只認 `/hosted-apps*`、Custom App 的 service token 掛在無角色的 service account 上
（403）、app-scoped 瀏覽器憑證的路由表不含 members／invitations／roles。

★ **「路由表不含」目前不等於「打不到」——不要據此把成員面當成 app 的能力**
（2026-09-16 測試租戶實打）。app-scoped token 打 `GET /api/v1/members`、`/members/roles`、
`/invitations`、`/auth/me` 全部回 **200**，而該 token 當次發出的 `scopes` 只有 `["db.read"]`。
成因是 `APP_SCOPED_TOKEN_MODE`：未登記路由確實被判 `allowed=False, reason=route_not_registered`，
但那個判定**只有 `enforce` 才轉成 403**，`audit` 記完 log 就放行——而 prod／UAT 兩份 manifest
現役值都是 `audit`（`infra/k8s/{prod,uat}/backend.yaml`）。詳見 §3.6。

**後端硬閘**（AI 不用自己判，但要能解讀 403，§8）：

- 建角色：新角色的 `permissions` 必須是**呼叫者權限的子集**（`assert_can_define_role_permissions`）。
- 邀請／指派時帶 `role_ids`：每個角色的 `permissions ⊆ 呼叫者權限`，且角色屬本租戶
  （`assert_can_grant_roles`）。持 `hr.member_manage` 的人**不能**把「系統管理員」派給任何人。
- `system.admin` 短路第 2 道，不短路租戶邊界。

## 3. app 角色白名單 `access_role_ids`（兩條產品線）

| | Custom App | Hosted App |
|---|---|---|
| 設定端點 | `PATCH /builder/apps/{id}/settings {access_role_ids}` | `PUT /hosted-apps/{id}/access-settings {visibility, access_role_ids}` |
| 空陣列的語意 | 所有人可用（internal 下＝全租戶成員） | **`internal`＋空＝全租戶已登入成員**；`public` 下必須為空（DB CHECK） |
| 免檢（不受白名單限制） | 建立者（app 的 `user_id`）**與協作者**（§3.7，2026-10-29 起；含資料代理） | 建立者（app 的 `created_by`）**與 Hosted 協作者**（`GET/POST/DELETE /hosted-apps/{id}/collaborators`，同一套判準） |
| 不在名單的人看到 | **404「App 不存在」**（fail-closed，與查無此 app 同形，不用 403 洩漏存在性）；資料面、action、compile、cron 端點同一守門 | proxy 依 `is_hosted_app_visible_with` 判定，不可見同樣不放行 |

- `access_role_ids` 是**可見度**，不是資料授權：進得了 app 的人能打到 app 所有 action，
  action 內仍要用 `ctx.user_permissions` 分流（`dev-rules.md` 規則 23／31）；資料層的人軸交給
  Auth gate（dev-guide §27）。
- 角色 id 從 `GET /members/roles` 取；寫入前把「角色名 → id」對照印給用戶確認。
- 開發者自己有 `builder.access` 也**不再無條件繞過**白名單（action／compile 端點已收緊）——
  測試時把自己的角色放進名單、用建立者帳號，或請建立者把你加成協作者（§3.7，協作者免檢）。
- 2026-09-08 測試租戶實打：兩條線設定後 GET 立即讀回一致；錯的角色 id 兩線同一句 400「角色不存在或不屬於此租戶：<id>」；
  Custom 送非 UUID 400「access_role_ids 含無效的角色 ID（需為 UUID 格式）」；Hosted `public`＋角色 422
  「public visibility 不可搭配 access_role_ids」。受限帳號側的 404 未實打（§8）。

### 3.6 app 的 ACL 來源：**不要打成員 API**（★ 最貴的錯誤結論）

問「app 要怎麼知道這個人是誰、有什麼角色」時，**正確答案不是 `GET /api/v1/members`**。
那支是管理面，拿它當 app 的身分來源會做出「開發者能用、一般使用者一律 403」的 app。

| app 要什麼 | 正確來源 | 不要用 |
|---|---|---|
| 目前使用者的角色／權限（前端做條件顯示） | `__USER_ROLES__`／`__USER_PERMISSIONS__` 唯讀快照（`src/user.ts` SDK 反序列化；internal＋已登入才注入） | `GET /members`、`GET /auth/me` |
| **授權強制**（真正擋得住的那一層） | Server Action 內的 `ctx.user_permissions`／`ctx.user_id`（`dev-rules.md` 規則 23／31） | 前端任何判斷 |
| 進得了 app 的人是誰（可見度） | `access_role_ids` 白名單（§3） | app 自建的名單表 |
| 員工的 email／部門／到職等主檔欄位 | 預設表 `hr_employees`（引用後走 proxy 面；它在 `sensitive_ack_tables()`，授權時要明示確認） | `GET /members` |
| 自建表要記「哪個使用者」 | `text` 欄存 user UUID ＋ `GET /api/v1/users` 解顯示名（`data-center.md` §9）。平台主站所有成員下拉的選項值一律是 **`users.id`**（不是 `members.id`；沒有登入帳號的成員列出但停用，2026-11-04 #2230），app 存這個值就對得上 | 自建 user／role 表 |

**兩個獨立的理由，任一個都足以讓成員 API 在 app 內不可用**（2026-09-16 測試租戶實打＋源碼核對）：

1. **權限軸**：`GET /api/v1/members` 掛 `require_permission("hr.member_manage")`
   （`api/members.py` 的 `list_members`）。開發者自己通常有，**一般員工沒有**——
   用擁有者帳號測會全綠，換成真正的使用者就 403。與 `dev-rules.md` 規則 31 同一類
   「開發時測不出來、上線就爆」。
2. **路由軸**：成員面不在 app-scoped token 的 route catalog 裡，今天打得到純粹是
   `APP_SCOPED_TOKEN_MODE=audit` 的放行（見 §2 憑證段）。旗標切 `enforce` 就整批 403，
   那是部署面的決定，不由 app 控制。

⚠️ **實打 200 不等於那是一個能力**。判斷一支端點 app 能不能用，看的是
「它在不在 route catalog」＋「一般使用者有沒有那個 permission」，不是自己打一次的狀態碼。

★ **App 一律不自建 user／role 模型**：身分、角色、可見度全部交給平台這三樣
（`__USER_PERMISSIONS__`／`ctx.user_permissions`／`access_role_ids`）。
遷入既有系統時，來源的 `can_login`／`is_admin`／`is_super` 這類欄位與整張「公司成員表」
是**要被平台取代的東西**，不是要照搬的自建表（§7）。

### 3.7 Custom App 協作者：管理者層 vs 擁有者層（2026-10-29 起，#2150／#2154；核自 `core/permissions.py`、`api/custom_app_collaborators.py`）

**誰是誰**：建立者＝`custom_apps.user_id`；協作者＝建立者加進名單的同租戶、持 `builder.access` 的使用者；
**管理者**＝建立者／協作者／`system.admin`（`ensure_custom_app_manageable`）；**擁有者**＝建立者／`system.admin`
（`ensure_custom_app_owner`）。`builder.manage_access` 不在任一判準內。兩道守門不過都回 **404「App 不存在」**，
與查無 app 同形；只收登入 session（app 憑證、opaque token 一律 403）。

| 層 | 誰過 | 管哪些面 |
|---|---|---|
| 管理者層 | 建立者、協作者、`system.admin` | 改碼存檔、publish（仍需 `builder.publish`）、AI 寫回／還原／升級模板、機密 `…/secrets`、資料引用 `POST /refs/apps/{id}`、外部服務授權（egress 面不過是 403 不是 404）、`GET …/collaborators` |
| 擁有者層 | 建立者、`system.admin`（協作者 404） | `PATCH …/settings`（白名單、`url_name`）、`DELETE /apps/{id}`、`POST …/transfer-ownership`、`POST …/anonymous-access-request`、`POST …/collaborators`、移除他人 |

- 持 `builder.publish` 的非管理者存檔被拒時，後端另記 `custom_app_save_denied` 事件；對呼叫端仍是 404，
  不是權限字串問題——先看 `GET /builder/apps/{id}` 的 `is_manager`／`is_owner`（`platform-behaviors.md` §6.2）。
- 協作者對可見度免檢（§3 表）：不受 `access_role_ids` 限制，含資料代理。
- 名單端點與錯誤碼見 §2 表與 §8；加人前 `user_id` 從 `GET /api/v1/users` 取、印給用戶確認（寫入閘門）。

## 4. 邀請：批次建連結的固定流程

```
1. aigo_auth.py status                                    ← 工作區＝租戶；登錄表可為空
2. aigo_data.py me                                        ← 確認有 system.invitations（或 hr.member_manage）
3. aigo_data.py call GET /api/v1/members/roles            ← 角色名 → id；要新開角色先走 §5
4. 讀名單（csv／json：email, name, 角色名）→ 印出「N 人、角色、落點」給用戶確認（§3.5 寫入閘門）
5. 先試一筆 POST /api/v1/invitations，讀回 chat_invite_link 驗證落點正確
6. 迴圈其餘，每筆記錄 email, name, roles, chat_invite_link, expires_at；失敗列單獨列出
7. 輸出表交給用戶轉交（send_email=false 時平台不寄信）
```

**四個邊界**（平台行為，不是 skill 限制）：

1. **一人一連結，沒有匿名多人共用連結**：`InvitationCreate` 要求 `email` 或 `user_id` 至少一個；
   註冊端比對 email，不符回 400「Email 與邀請不符」。
2. **48 小時過期**；同租戶同 email 重發會作廢先前 pending 的那張。
3. **帶外連結的受邀者仍要走信箱驗證**：只有平台代寄（`send_email: true` 且投遞成功）那條路免驗證；
   你拿回來轉交的連結，受邀者註冊時仍要驗證收件信箱。
4. **限流只在寄信那一層**：`send_email: false` 只建 token，沒有限流，迴圈數百次不會被擋；
   `send_email: true` 走 `check_invite_email_rate_limit`，**每租戶每小時 60 封**（key
   `invite-email:{tenant_id}`）。超限時 **API 仍回 200、token 已簽發，只是信靜默不寄**（後端只記 log）——
   批次代寄超過 60 人要分批跨小時，或改 `send_email: false` 自己轉交連結。
   `data-operations.md` §3.5 寫入閘門對所有 POST 都適用——批次仍要「估影響面 → 試一筆 → 確認」。

**`redirect_url` 落點白名單**（fail-closed 422；核自 `core/invite_links.py`）：
`/app-login/`、`/runtime/`、`/customApp/`、`/builder/`、`/dashboard/`、`/onboarding`、`/hosted-app-handoff/`。

- `/app-login/{slug}`：**直達 internal Custom App 的登入頁**，中間不繞 `/register`；
  落點只收純 ASCII `[A-Za-z0-9/._~-]`，不可含 `?`／`#`，≤256 字。**一律填 app 的自動 `slug`**
  （12 位十六進位）——`url_name` 可能是 `null`、發布前還能改，slug 永遠存在且不變（下方 §4 末段）。
  external app 沒有這個落點：它的使用者不是租戶成員，入口是 app 執行期網址（`platform-behaviors.md` §6.2）
- `/hosted-app-handoff/{slug}`：直達 Hosted internal app
- 其餘前綴走 `/register?token=…&redirect=…`；**不指定落點的受邀者會落在 `/dashboard`**——
  對只有 app 角色的外部人員那是他沒權限的地方，**邀請外部人員一律指定落點**
- 重寄（`resend-invite`）省略 `redirect_url` 會沿用上一張的落點
- ⚠ 2026-10-02 prod 實打：`POST /invitations`（`send_email:true`、`redirect_url:/hosted-app-handoff/<slug>`）的**新註冊者**
  註冊完落在工作區 `/dashboard`，沒有帶到 app——交付時另外給 app 網址，不要只靠落點
- **`POST /members` 與 `POST /invitations` 在 `send_email:false` 下是同一件事**（★ 實打）：都只建邀請、回
  `token`＋`chat_invite_link`，`POST /members` 回應的 `id`／`user_id` 是 `null`——受邀者註冊完成前**沒有成員列**，
  之後要改角色（`PUT /members/{id}`）或重寄（`resend-invite`）都要先從 `GET /members` 找到他的 id
- 批次名單的 slug 一律用 app 的**自動 slug**（`GET /builder/apps/{id}` 的 `slug`，12 位十六進位），
  不用 `url_name`——它可能是 `null`（名稱是中文時平台產不出候選）、發布前還能改；
  （1.36 以前寫「`url_name` 可含中文會被 422 擋」是錯的：`url_name` 本身只收小寫英數與連字號，
  prod `check-url-name` 實打，`custom-app-dev-guide.md` §26）

## 5. 角色 CRUD 流程

```
1. GET /api/v1/members/roles              ← 現況：名稱、category、permissions、is_system_role
2. aigo_data.py me                        ← 呼叫者的 permissions＝可鑄造的權限全集（子集規則）
3. 擬定：name、category、permissions[]   ← 外部人員角色從 [] 起步（§1 陷阱）
4. 把「現況 → 改動後」的 diff 印給用戶確認（§3.5）
5. POST／PUT；讀回 GET 驗證
```

- `is_system_role=true` 的角色不可刪；同租戶角色名唯一（409）。
- 改既有角色的 `permissions` 會**立即影響所有掛該角色的人**——改前看 `GET /members/roles` 回的
  `user_count`（★ 實打有此欄）；`access_whitelist_count` 是有多少支 app 把它放進白名單。
- 刪角色會**連帶從各 app 的 `access_role_ids` 清掉**，回應帶 `access_whitelist_cleaned`／`access_whitelist_locked`
  計數（★ 實打）——刪外部角色前先確認沒有 app 只靠它放行，否則那些 app 會退回「全租戶成員可開」。
- `system.admin` 帳號**可以**改系統角色（`is_system_role=true`）的 permissions（★ 實打 200）——腳本不要碰它們，
  §3.5 閘門在這裡尤其重要。
- 權限字串以 `aigo_data.py me` 印出的清單為準，不手抄；拿不到的字串（不在呼叫者權限內）
  建角色會 403（§8）。

## 6. Hosted internal app 收到的身分：四個注入 header ＋ context 查詢

**門口擋人，門內用 header 認人、用 context 查角色**（核自 prod tag v1.15.4；細節與可信前提見 `hosted-apps.md` §6）：

- auth-proxy 先剝掉 client 自帶的 `X-Aigo-*`／`X-User-*`／`X-Tenant-*`，再從驗過的 session 注入
  `X-Aigo-User-Id`／`X-Aigo-Tenant-Id`／`X-Aigo-App-Id`／`X-Aigo-Population`（固定 `internal`）。
  容器看到的值只可能來自平台，**可以當身分用**；平台 cookie 仍被剝，別拿 cookie 認人
- 只認 8080 上的標頭。同租戶 App 互連用的 18080 上的 `X-Aigo-*` 是對方 App 自己寫的，不可據以認人
  （`hosted-apps.md` §6.1）
- email／角色／權限：`GET /api/v1/open/members/{user_id}/context`，`Authorization: Bearer $AIGO_API_TOKEN`
  → `{user_id, email, role_ids, role_names, permissions}`，即時計算。不在這支 app 受眾內的人
  （非 active、別租戶、不在 `access_role_ids` 放行角色內）一律 **404「成員不存在」**
- `AIGO_API_TOKEN` 仍是 **app 身分**：`/api/v1/auth/me`、`/api/v1/members*` 一律 401；`/open/proxy` 打
  `users`／`roles`／`user_role_rel`／`members` 一律 403（2026-09-09 實打）。查人只走上面那支 context
- 2026-09-09 實打時 proxy 尚未開注入（容器一個 `X-Aigo-*` 都沒有），平台 2026-09-11 起開、隨 tag 上 prod；
  仍收不到 → 先確認 app 是 `internal`、請求經平台 proxy

**要在畫面內依角色開關功能**：伺服端依 context 的 `permissions`（不用角色名，`dev-rules.md` 規則 23）判斷，
前端隱藏只是 UX。拆成多支 internal Hosted App 各掛不同 `access_role_ids`（§3）仍可行，但只在各角色本來
就是不同產品時才值得。

401 處置與 cookie 剝除見 `hosted-apps.md` §6。

## 7. 既有系統的使用者搬遷

原系統的 `users`／`accounts` 表**不進**資料表映射（`migration-workflow.md` §2.4）。人一律成為租戶成員：

| 原系統的登入者 | 去向 | 怎麼做 |
|---|---|---|
| 員工 | 租戶成員＋既有角色 | 已是成員的不用動；不是的走 §4 邀請，落點直達 app |
| 外部經銷商／客戶／夥伴 | 租戶成員＋一個新開的外部角色（`category` 標 External） | §5 建角色 → §4 批次邀請（名單從原 users 表匯出 email／name）→ 落點指定 app |
| Hosted **public** 站的匿名訪客 | 不是使用者，不遷 | 若原站有會員登入，優先評估改 Hosted internal＋角色；確需 app 自理才連原認證一起搬（`hosted-apps.md` §7.1） |

- **密碼 hash 不遷**：受邀者走邀請連結設定新密碼；溝通流程要先寫進計畫。
- 使用者表上跟著人走的業務欄位（偏好、等級、標籤…）拆出來存自建表，以**平台 user id** 當 key。
- 原系統的「群組／角色」表 → 對映成平台角色（§5），不要建成自建表。

### 7.1 登入方式二選一；選用 AI GO 登入時要過兩道門（2026-09-21 立；2026-10-02 改為可選）

搬遷案的登入有兩種正當做法，由客戶與 PO 依案決定，**skill 不預設引導任何一種**。
例外是原系統用 Supabase Auth：Supabase 要整個退場（2026-12-11 定案），使用者都能成為租戶成員的改用 AI GO 登入；
有不能成為成員的使用者時，App 自己跑 GoTrue 範本，名單在租戶專屬資料庫，平台不管理（`supabase-to-dedicated-db.md` §2 第 12 項）。

- **維持原系統自己的登入**（例如自家帳密）：app 照舊自己認人，平台不介入登入；
  本節以下的兩道門與 `dev-rules.md` 規則 34 都不適用。
- **選用 AI GO 登入**：使用者用 AI GO 帳號進 app，走下面的兩道門；若同時保留自家認證後端，加做規則 34 的即時撤權。

選用 AI GO 登入時，使用者要進得了 app，要過兩道門，順序固定：

1. **平台這道**：是這個租戶的成員，且帳號掛著該 app `access_role_ids` 裡的角色（§3）。沒過這道，看到的是平台的
   「無法存取此應用：您的角色不在此應用的允許名單內」——app 根本還沒被叫到。
2. **app 自己那道**：app 要先**拿到**使用者身分才能查自己的名單，身分怎麼來依產品線而定：
   - **Custom App internal**：`ctx.user_id`／`__USER_ROLES__`（§3.6）。
   - **Hosted App internal**：proxy 注入 `X-Aigo-User-Id`，email／角色用 `/open/members/{user_id}/context`
     查（§6）。Hosted **public** 當 Custom 後端時沒有注入身分，照舊由 Custom 端換票、Hosted 自驗簽章把信箱帶過去
     （`hosted-apps.md` §5.1）。
   - **external**：Custom App Auth 的使用者（`custom-app-dev-guide.md` §29）。

第二道門查的是 app **自己的業務名單**（部門、主管、頭銜、啟用中）；**可見度與授權仍由平台決定**——
`access_role_ids` 與租戶資料存取規則才是授權來源，app 名單上的 `can_login`／`is_admin` 這類欄位是
§3.6 說的「要被平台取代的東西」，遷入後只能當業務屬性，不能當第一道門的替代品。
「使用者資料」兩邊各一份是正常的：AI GO 只有帳號（信箱）與角色，app 的資料庫才有業務屬性；兩邊靠**同一個信箱**對上。

- **盤點**：遷入計畫要有一張「app 可登入名單 vs 租戶成員」對照（不在租戶／在租戶但沒角色／兩邊都齊三類）：
  `GET /api/v1/members`（§2，需 `hr.member_manage`）對 app 的名單比信箱與別名。
- **誰來邀**：把客戶的使用者邀進客戶的租戶，是**客戶（租戶管理員）的事**，不是遷入者自己批次跑——邀請會寄信給真人、
  等於正式上線。遷入者交清單、說明兩道門，由客戶決定名單與時機。
- **名單會漂**：app 之後每新增一個可登入的人，AI GO 那邊也要有帳號與角色。對照做成冪等腳本，切換當天跑一次、之後定期跑。
- **UAT**：只補測試者，不邀整批人（`uat-environment.md` §3.5）。
- **移除成員不會通知 app**：平台沒有成員被移除的 webhook，app 若保留自家認證後端（自己發 session／token），
  被移除者已發出的 token 會續用到期。若選用這種做法，必須做即時撤權：`dev-rules.md` 規則 34。

## 8. 回應怎麼讀（2026-09-08 測試租戶擁有者帳號實打；★ 標記＝實測字串）

**成功回應的形狀**（拿來寫驗證，不要猜）：

| 端點 | 實測 |
|---|---|
| `GET /members/roles` | ★ `{items: [{id, name, comment, permissions[], is_system_role, sequence, category, user_count, access_whitelist_count}]}`——`user_count` 是掛此角色的人數，改權限前看這格 |
| `POST /members/roles` | ★ 201，回角色物件（無 `user_count`） |
| `POST /invitations` | ★ 200 `{token, chat_invite_link, user_id: null}`；落點 `/app-login/{slug}` 時連結形狀 `https://<租戶>.ai-go.app/app-login/{slug}?token=…`，不帶落點時 `…/register?token=…` |
| `GET /invitations` | ★ `{items: [{email, name, role_ids[], status, expires_at, invited_by_id, token, chat_invite_link}]}`；同 email 重發後**舊那張 `status` 變 `expired`**（不是 `revoked`）；`expires_at` ＝ 建立時間＋48h |
| `DELETE /invitations/{token}` | ★ 204 無 body |
| `POST /members`（`send_email:false`） | ★ 200，但 **`id` 與 `user_id` 都是 `null`**——受邀者註冊前沒有成員列，`PUT /members/{id}` 改角色要等他註冊完成；回應同樣帶 `token` 與 `chat_invite_link`（落點照 `redirect_url`） |
| `PATCH /builder/apps/{id}/settings` | ★ 200 回整個 app 物件（含 `vfs_state`，很大——驗證只看 `access_role_ids`） |
| `PUT /hosted-apps/{id}/access-settings` | ★ 200 回 hosted app 物件，`visibility`／`access_role_ids` 立即生效；`POST /hosted-apps` 不帶 `visibility` 時預設 `public` |
| `DELETE /members/roles/{id}` | ★ 200 `{detail: "已刪除", access_whitelist_cleaned, access_whitelist_locked}`——平台會把該角色從各 app 的 `access_role_ids` 清掉並回計數 |

**錯誤回應對照**：

| 症狀 | 意思 | 處置 |
|---|---|---|
| `POST /members/roles` 400 ★「不允許的權限：xxx」 | 權限字串不存在（**不是**子集規則；子集規則才 403） | 字串以 `aigo_data.py me` 或既有角色的 `permissions` 為準，不手抄 |
| `POST /members/roles` 409 ★「資料重複：相同的唯一值已存在。」 | 同租戶角色名重複 | 先 `GET /members/roles` 查，重用既有角色 |
| `POST /members/roles`／帶 `role_ids` 的邀請 403 | 目標角色的 permissions 不是呼叫者權限的子集，或想鑄造的權限超出自己所有（後端子集規則） | 印出兩邊 permissions 差集給用戶看；請更高權限者操作，**不要**改用別的角色硬塞 |
| 邀請／白名單帶角色 id 400 ★「角色不存在或不屬於此租戶：<id>」 | `role_ids`／`access_role_ids` 裡的 id 錯（三個端點同一句：`POST /invitations`、`PATCH /builder/apps/{id}/settings`、`PUT /hosted-apps/{id}/access-settings`） | 角色 id 一律從 `GET /members/roles` 取，不從別的租戶或舊筆記抄 |
| `PATCH /builder/apps/{id}/settings` 400 ★「access_role_ids 含無效的角色 ID（需為 UUID 格式）」 | 送了角色名或非 UUID | 名 → id 先對照 |
| `POST /invitations` 422 ★「邀請落點不可含 ? 或 #（連結尾端要接 token，會互相衝突）」／★「邀請落點不在允許清單內：/app-login/、/runtime/、/customApp/、/builder/、/dashboard/、/onboarding、/hosted-app-handoff/」／★「邀請落點只允許英數字與 / - _ . ~」 | `redirect_url` 形狀不合（fail-closed） | 照 §4 白名單組落點；slug 用 app 的自動 slug（永遠存在、不變），不要用可能為 `null` 的 `url_name` |
| `POST /invitations` 422 ★「invitations require either user_id or email」 | 沒給 `email` 也沒給 `user_id` | 一人一筆，email 必填 |
| `DELETE /invitations/{token}` 404 ★「Invitation not found.」 | token 不存在或已被新邀請作廢清掉 | 用 `GET /invitations` 現查 |
| `DELETE /members/roles/{id}` 404 ★「角色不存在」 | id 錯或已刪 | — |
| `PATCH /builder/apps/{id}/settings {allow_anonymous_access: true}` 400 ★「Internal App 不支援匿名存取」 | internal 開匿名 | 匿名頁拆 Hosted public（`product-line-decision.md` §6），不是換模式 |
| 有 `builder.manage_access`，`PATCH /builder/apps/{id}/settings` 仍 404「App 不存在」 | 呼叫者不是這支 app 的建立者也不是 `system.admin`（擁有者層守門；協作者同樣 404） | 看 `GET /builder/apps/{id}` 的 `is_owner`；請建立者操作，或由建立者 `transfer-ownership`（§3.7） |
| `POST /builder/apps/{id}/collaborators` 422 `ineligible`／409 `already_creator`、`already_collaborator`；`DELETE …/collaborators/{user_id}` 404 `not_collaborator` | 目標跨租戶、不存在、非 active、service account 或缺 `builder.access`／已在名單／名單裡沒這個人 | 先 `GET …/collaborators` 現查，`user_id` 從 `GET /api/v1/users` 取 |
| `PUT /hosted-apps/{id}/access-settings` 422 ★「public visibility 不可搭配 access_role_ids」 | `public` 帶了非空白名單 | 要限角色就 `internal`；`public` 時 `access_role_ids` 送 `[]` |
| `POST /invitations` 403 | 呼叫者沒有 `system.invitations` | 換 `POST /members`（需 `hr.member_manage`）或請管理員授權 |
| 用 Deploy Token／`AIGO_API_TOKEN`／app token 打任何本檔端點 401／403 | 憑證體系不對（§2） | 換登入者 JWT，不是 bug |
| 使用者開 app 拿 404「App 不存在」 | 角色不在 `access_role_ids` 內、或 app 未發布 | 先查白名單再查發布狀態；不是路由問題（受限帳號側的 404 形狀**未實打**，核自 `core/permissions.py`） |
| 403 body 帶 `reason`／`rule_id` | 租戶資料存取規則擋的（人軸） | `custom-app-dev-guide.md` §27；外部人員角色特別注意 `$user.employee_id` 類規則 |

未實打（測試租戶只有擁有者帳號）：子集規則的 403 本體、受限帳號開 app 的 404、`PUT /members/{id}` 改角色、
`resend-invite`（要有已存在的成員列）。這幾條的行為核自 `core/permissions.py`（`assert_can_grant_roles`／
`ensure_app_visible`）與 `api/members.py`。

## 9. 這條線不做的事

- 不為了邀人或改角色建 app、建整合；不走 `/open/*`、`/ext/*`。
- 不猜權限字串；子集規則 403 就停，請更高權限者操作。
- 不用 `system.admin` 帳號替一般使用者做他自己沒權限的事而不告知。
- 不在 app 內另建帳號、角色、登入流程；不把原系統 users 表建成自建表。
- 不主動提 Custom App external 模式；只有 §0 的匿名頁條件成立才展開。

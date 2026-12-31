# 租戶已在 AI GO v2：交接流程

本 skill 只適用 AI GO v1。客戶逐一升級到 v2，兩代會並行一段時間。
以下任一情況成立就照本檔做，不進 Phase 0 之後的任何流程：

- 腳本印出「⛔ 這個租戶已經在 AI GO v2 上」，或 `aigo_auth.py status` 的「平台世代」是 v2
- 使用者說這個租戶已經升級、給了新網址，或工作目錄是 v2 專案（有 `wrangler.toml`／`aigo.toml`）

判定以**租戶**為單位。同一台機器上其他還在 v1 的租戶照常用本 skill：
**不要解除安裝本 skill，不要刪 v1 的憑證、Token 與工作區。**

## 目錄

- §1 先分清是哪一種情況
- §2 這條線不能做的事
- §3 交接步驟
- §4 入門步驟的備援（v2 技能裝不起來時才用）：§4.1 取得 CLI、§4.2 帳號有哪些登入方式、§4.3 登入與核對
- §5 兩代並存的注意事項
- §6 判定紀錄與指令

## 1. 先分清是哪一種情況

| 情況 | 怎麼看出來 | 做法 |
|---|---|---|
| 原網址被 v2 接手（**常態**：UAT 與正式環境看到的都是這一種） | 腳本自己停下來並印出依據 | 直接做 §3 |
| 升級後換了網址（還沒有實際案例） | 舊網址仍然回 v1，**腳本擋不到**；只能從使用者的話或工作目錄看出來 | 問到 v2 的租戶網址，執行 `aigo_platform.py moved --url <舊網址> --to <新網址>`（新網址探得出是 v2 才會記），再做 §3 |
| 使用者說沒有升級 | 腳本判成 v2，使用者不認同 | `aigo_platform.py detect --url <網址> --force` 重探；仍是 v2 就以探測為準，把依據那一行給使用者看。只有紀錄是先前 `moved` 記錯的才用 `forget` |

原網址被接手時，租戶網址不變（正式環境仍是 `https://[tenant].ai-go.app`），使用者自己可能也不知道平台換了；
第一句就要說清楚「同一個網址，後面已經是新平台」。
換網址的情況沒有平台訊號可查（v1 與 v2 都沒有「這個租戶已升級」的欄位，2026-12-16 核對兩邊原始碼），
所以使用者一提到升級就要問清楚並記下來；記過一次，之後這台機器對該租戶的 v1 操作都會自動停下。

## 2. 這條線不能做的事

- **不對 v2 的租戶送 v1 請求**：登入、`/api/v1/builder/*`、proxy、`aigo hosted …` 都不送。
  兩代的登入端點同形，試了只會得到一個和密碼錯分不出來的失敗。
- **不拿 v1 的帳密去試 v2**：v1 的密碼不會帶到 v2，帳號在 v2 甚至可能沒有密碼（§4.2）。
- **不繞過閘門**：不改 `~/.aigo/tenants.json`、不自己用 httpx／curl 打 v1 端點、不為了讓腳本通過而清紀錄。
- **不把 v1 的規則套到 v2**：預設表、Data Reference、`ctx.*`、Custom App／Hosted App 產品線都是 v1 的。
  v2 的工作負載是 Worker 與 Container Service，做法以 v2 技能為準。

## 3. 交接步驟

標「本人」的步驟由使用者自己做，其餘由 agent 執行。

1. **告知**：哪個租戶、v2 的哪種模式（線上託管或自管）、依據是什麼，以及接下來會做哪幾步。
2. **確認 v2 技能已安裝，而且有起手流程**：可用技能裡有 `aigo-getting-started` 才算。
   沒有就安裝，裝在 agent 所在的環境（Windows 上就在 Windows 這一側裝，不必進 WSL）。
   scope 跟本 skill 一致：本 skill 在 `~/.claude/skills` 或 `~/.agents/skills` 底下就是 user scope，加 `-g`；
   在某個專案資料夾的 `.claude/skills` 底下就是專案 scope，不加 `-g`。

   ```bash
   npx skills add urfit-tech/aigo-v2-skills -y          # Windows 加 --copy（Windows 預設建不了符號連結）
   ```

   已經裝過 v2 技能、卻沒有 `aigo-getting-started` 的，是裝到比較舊的版本，更新一次：
   `npx skills update -g --source urfit-tech/aigo-v2-skills`（專案層級把 `-g` 換成 `-p`）。
   v2 技能庫由另一組人維護，內容與版本會變動：**安裝、更新的方式以該 repo 的 README 為準**，本檔寫的指令對不上時照 README。
   裝完確認技能目錄裡有 `aigo-getting-started/SKILL.md`。檔案在、但 agent 的可用技能清單裡還看不到 `aigo-getting-started` 時，代表要新會話才會載入：請使用者重開會話，並把原本的需求再說一次。
3. **確認這台機器能跑 v2 的 CLI**：

   | 作業系統 | 做法 |
   |---|---|
   | Linux、Apple Silicon 的 macOS | 直接使用 |
   | Windows x64 | 原生可用（v2 技能庫 0.5.1 起）：照 `aigo-getting-started` 的 `references/install-windows.md`，預設裝到 `%LOCALAPPDATA%\Programs\aigo-v2\aigo.exe`，不改 PATH、不蓋掉 v1 的 `aigo.exe`。機器上已有 WSL 裡的 v2 CLI 也可以沿用。兩種都沒有、又裝不到 v2 技能時才退回 §4（§4 的指令是 shell script，要在 WSL 裡跑）|
   | Intel 的 macOS | v2 的 CLI 不支援，停下來告知 |

4. **交給 v2 技能**：之後的工作一律照 v2 技能。

   | 要做的事 | v2 技能 |
   |---|---|
   | **第一步**：確認模式、取得 CLI、確認帳號的登入方式、登入並核對 | `aigo-getting-started` |
   | 登入之後的部署、看日誌等 CLI 操作 | `aigo-cli` |
   | 把這個租戶的 v1 Custom App 搬到 v2 | `aigo-custom-app-migration`（v1 工作區的 `src/`、`actions/` 是搬遷的輸入，留著） |
   | 決定用 Worker 還是 Container Service | `aigo-worker-vs-service` |
   | 維運租戶的服務或自管的叢集 | `aigo` |

   上表是 2026-12-20 v2 技能庫裡有的技能。v2 技能庫會增刪技能（例如安裝自管控制面的技能已經移除），**以使用者實際裝到的技能與該 repo 的 README 為準**；表裡的名字找不到時照 README 的選用表。

   入門步驟（取得 CLI、確認帳號的登入方式、第一次登入）以 v2 的 `aigo-getting-started` 為準；§4 只在 v2 技能裝不起來時當備援。

   使用者原本的需求不要丟掉。要改的若是舊平台上做的 Custom App，它在 v2 上要先搬遷才能改，第一步之後接 `aigo-custom-app-migration`；先跟使用者確認這件事，不要直接開始改程式。

## 4. 入門步驟的備援（v2 技能裝不起來時才用）

> v2 技能庫有 `aigo-getting-started`，**正常情況照它做，不要照本節**；兩邊寫法不同時以 v2 技能為準。
> 本節是 2026-12-17 當天實測結果的摘要，只在裝不到 v2 技能（沒有網路、沒有 `npx`）時使用，之後不再跟著 v2 更新。
> 本節提到的「Windows 在 WSL 裡執行」「Windows 這一側的終端機不能隱藏輸入」也是當天的狀況；v2 技能庫 0.5.1 起已有 Windows x64 原生安裝與登入的做法，裝得到 v2 技能時一律照它。
> 2026-12-17 在第一個正式環境的 v2 租戶上走過：官方安裝停在下載被拒；重新設定密碼後 CLI 可以登入，唯讀指令可用。

這一節最容易卡住的是 §4.2。**先做 §4.2 再做 §4.1 也可以**：帳號沒有密碼的話，裝好 CLI 也登不進去。

### 4.1 取得 CLI

1. 先看部署有沒有提供：`<v2 網址>/cli/latest` 要回純文字版號，`<v2 網址>/install` 要回 shell script。
   任何一個回的是網頁 → 這套部署沒有提供 CLI，停。
2. 兩個都正常時，把下面的指令給使用者看，同意後才執行（Windows 在 WSL 裡執行）：

   ```bash
   curl -fsSL <v2 網址>/install | sh -s -- --api-url <v2 網址>
   ```

3. **下載被拒就停**。輸出出現 `returned error: 403` 與 `could not download …` 代表 CLI 還沒有公開的下載檔——
   2026-12-17 正式環境就是這個狀態，不是使用者的網路或權限問題。
4. 裝好後確認 `aigo --version` 跑得起來、`aigo skills list` 有輸出（有輸出才是 v2 的 CLI，見 §5）。
   **不要用版號判斷新舊**：目前每一版都顯示同一個版號。要知道某個功能有沒有，看指令在不在
   （例如 `aigo auth --help` 有沒有列出 `forgot-password`）。

停下來時告訴使用者：目前照官方方式裝不到 CLI，要請 AI GO 團隊提供。
不重試、不從別處找安裝檔、不自己編譯；裝之前先看 §5 的同名 CLI。

### 4.2 先弄清楚帳號有哪些登入方式

**CLI 只能用信箱加密碼登入，不能用通行密鑰。** `aigo auth step-up` 會用到通行密鑰，
但它只能替已經登入的 CLI 工作階段提高驗證等級，不能用來登入。

所以登入之前先問使用者兩件事：啟用帳號時有沒有設定密碼？當時是不是同時勾了註冊通行密鑰？

> ⚠️ 用設定連結啟用帳號時，**同時填密碼並勾選註冊通行密鑰，密碼不會被設定**，畫面仍然顯示啟用成功
> （2026-12-17 正式環境實際遇到；讀原始碼確認與密碼長度無關）。這種帳號只有通行密鑰。

| 帳號的狀態 | 做法 |
|---|---|
| 有密碼，也記得 | 直接做 §4.3 |
| 有密碼，忘了 | 判定紀錄的 `password_recovery_enabled` 是 `true`，而且帳號驗證過復原信箱：到登入頁按「忘記密碼」，或 agent 執行 `aigo --api-url <v2 網址> auth forgot-password --email <信箱>`，本人點信裡的連結設新密碼。其餘情況照下一列 |
| **只有通行密鑰**（沒設過密碼，或啟用時同時勾了通行密鑰） | 自助的方法都用不了：申請重設會回「已受理」，但**不會寄信**；變更密碼要先輸入目前的密碼。請**另一位**管理員在主控台的成員頁替這個帳號簽發**重設**連結（管理員不能替自己簽發；「邀請」連結會被拒絕）。兌換時**只填密碼**（至少 10 碼）、**不要勾註冊通行密鑰**、**不要勾清除既有憑證**（勾了原本的通行密鑰會被清掉） |
| 租戶沒有第二位管理員，或本人不想設密碼 | 還有服務帳號 token 這條路：本人用通行密鑰登入主控台，完成進階驗證後建立服務帳號並簽發 token，自己設到環境變數 `AIGO_TOKEN`。這時 CLI 是以服務帳號的身分操作，不是本人；需要通行密鑰驗證的指令可能不能用。要不要走這條路由使用者決定，主控台找不到建立的地方就問 AI GO 團隊 |

- 密碼、token、重設連結都不經過 agent：不代填、不請使用者貼進對話、不寫進任何檔案。重設連結等同憑證，拿到的人就能替帳號設定登入方式。
- 簽發重設連結與建立服務帳號，都需要有管理成員權限並通過進階驗證的管理員。
- `aigo login` 回 `Invalid email or password` 時**不要重試**，回到這張表：最常見的原因是帳號根本沒有密碼。

### 4.3 登入與核對

1. **登入（本人輸入密碼）**。本人在終端機執行 `aigo --api-url <v2 網址> login --email <信箱>`。
   Windows 要在 WSL 的終端機裡執行；Windows 這一側的終端機不能隱藏輸入，CLI 會直接報錯。
2. **核對**。agent 執行 `aigo --api-url <v2 網址> auth whoami`，確認登入的是這個租戶
   （線上託管時 `tenant_id` 等於租戶網址的第一段）。還沒登入時它回 401 `missing Bearer token or session cookie`，
   代表 CLI 連得到部署、只是沒有登入。
3. `--api-url` 沒帶時 CLI 會連 `http://127.0.0.1:8080`，回 `client error (Connect)`。
   每個指令都要帶，或設環境變數 `AIGO_API_URL`。

## 5. 兩代並存的注意事項

- **CLI 同名**。v1 的 Hosted App CLI 和 v2 的 CLI 都叫 `aigo`，預設都裝在 `~/.local/bin`，後裝的會蓋掉先裝的。
  裝 v2 的 CLI 之前先跑 `python scripts/aigo_cli_check.py --json`：
  機器上有 v1 的 CLI，而且還有 v1 租戶的 Hosted App 要部署時，先照該腳本印出的做法把 v1 的 CLI 移到另一個目錄
  （`AIGO_BIN_DIR`＋`AIGO_V1_CLI`）。Windows 加 WSL 的機器不會撞：v1 的是 Windows 這側的 `aigo.exe`，v2 的在 WSL 裡。v2 裝在 Windows 原生時，照 v2 技能的建議裝到獨立目錄 `%LOCALAPPDATA%\Programs\aigo-v2\`、不改 PATH，同樣不會蓋掉 v1。
- **憑證各自獨立**。v1 在 `~/.aigo/.env` 與 `<工作區>/.aigo/token.json`，v2 在 `~/.config/aigo/credentials.json`。不要互相搬。
- **專案目錄分開**。v2 的 `aigo dev` 預設也把本機狀態放在專案的 `.aigo/`。v2 的專案另開目錄，不要建在 v1 的工作區裡。
- **平台問題的回報**。v2 的問題不要用本 skill 的 `report_issue.py`。回報方式照 v2 技能庫 README 當時的說明；沒有寫的話，把狀況整理好請使用者聯絡 AI GO 團隊。

## 6. 判定紀錄與指令

判定存在機器層的 `~/.aigo/tenants.json`，以租戶網址為鍵。`aigo_auth.py` 在取 Token、登入、`run` 之前都會讀它：

| 紀錄 | 行為 |
|---|---|
| v2 | 不連線，直接停下並印出交接指示。不會過期 |
| v1，一小時內判定的 | 放行 |
| v1 但超過一小時、或沒有紀錄 | 打一次探針（`GET /api/v1/system/mode`，免登入）再決定 |
| 探針逾時或回應認不得 | 放行、不寫紀錄；同一次執行內不重探 |
| 登入失敗 | 立刻重探一次，是 v2 就改印交接指示 |

```bash
python scripts/aigo_platform.py detect --url <租戶網址>            # 判定；v2 時結束碼 3
python scripts/aigo_platform.py detect --url <租戶網址> --force --json
python scripts/aigo_platform.py moved --url <v1 網址> --to <v2 網址>
python scripts/aigo_platform.py list
python scripts/aigo_platform.py forget --url <租戶網址>
```

不給 `--url` 時用目前工作區的租戶，這時要用 `uv run --project scripts python scripts/aigo_platform.py …`。
`mode` 的值：`cloud_saas`、`managed_dedicated` 是線上託管，`self_hosted` 是自管；未登入時專機版也會回 `cloud_saas`。

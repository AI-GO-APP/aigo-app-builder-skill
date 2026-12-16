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
- §4 v2 技能還沒涵蓋的入門步驟（暫行）
- §5 兩代並存的注意事項
- §6 判定紀錄與指令

## 1. 先分清是哪一種情況

| 情況 | 怎麼看出來 | 做法 |
|---|---|---|
| 原網址被 v2 接手 | 腳本自己停下來並印出依據 | 直接做 §3 |
| 升級後換了網址 | 舊網址仍然回 v1，**腳本擋不到**；只能從使用者的話或工作目錄看出來 | 問到 v2 的租戶網址，執行 `aigo_platform.py moved --url <舊網址> --to <新網址>`（新網址探得出是 v2 才會記），再做 §3 |
| 使用者說沒有升級 | 腳本判成 v2，使用者不認同 | `aigo_platform.py detect --url <網址> --force` 重探；仍是 v2 就以探測為準，把依據那一行給使用者看。只有紀錄是先前 `moved` 記錯的才用 `forget` |

換網址的情況沒有平台訊號可查（v1 與 v2 都沒有「這個租戶已升級」的欄位，2026-12-16 核對兩邊原始碼），
所以使用者一提到升級就要問清楚並記下來；記過一次，之後這台機器對該租戶的 v1 操作都會自動停下。

## 2. 這條線不能做的事

- **不對 v2 的租戶送 v1 請求**：登入、`/api/v1/builder/*`、proxy、`aigo hosted …` 都不送。
  兩代的登入端點同形，試了只會得到一個和密碼錯分不出來的失敗。
- **不拿 v1 的帳密去試 v2**：v1 的帳號到 v2 通常要重設密碼（§4）。
- **不繞過閘門**：不改 `~/.aigo/tenants.json`、不自己用 httpx／curl 打 v1 端點、不為了讓腳本通過而清紀錄。
- **不把 v1 的規則套到 v2**：預設表、Data Reference、`ctx.*`、Custom App／Hosted App 產品線都是 v1 的。
  v2 的工作負載是 Worker 與 Container Service，做法以 v2 技能為準。

## 3. 交接步驟

標「本人」的步驟由使用者自己做，其餘由 agent 執行。

1. **告知**：哪個租戶、v2 的哪種模式（線上託管或自管）、依據是什麼，以及接下來會做哪幾步。
2. **確認 v2 技能已安裝**：可用技能裡有 `aigo-cli`、`aigo-worker-guide` 就算有。沒有就安裝，
   scope 與 agent 跟本 skill 當初的裝法一致（user scope 加 `-g`）：

   ```bash
   npx skills add urfit-tech/aigo-v2-skills -y          # Windows 加 --copy
   ```

   裝完確認技能目錄裡有 `SKILL.md`。agent 要新會話才會載入新技能時，請使用者重開會話再繼續。
   （2026-12-16 在 Windows 實測 `--list`：由 agent 執行時會自動走非互動模式。）
3. **確認這台機器能跑 v2 的 CLI**：

   | 作業系統 | 做法 |
   |---|---|
   | Linux、Apple Silicon 的 macOS | 直接使用 |
   | Windows | 走 WSL。`wsl --status` 正常就在 WSL 裡做後面所有 CLI 步驟；沒有 WSL 時告知使用者需要系統管理員權限、通常要重開機，`wsl --install` 由**本人**執行 |
   | Intel 的 macOS | v2 的 CLI 不支援，停下來告知 |

4. **交給 v2 技能**：之後的工作一律照 v2 技能。

   | 要做的事 | v2 技能 |
   |---|---|
   | 登入、部署、看日誌等 CLI 操作 | `aigo-cli` |
   | 把這個租戶的 v1 Custom App 搬到 v2 | `aigo-custom-app-migration`（v1 工作區的 `src/`、`actions/` 是搬遷的輸入，留著） |
   | 決定用 Worker 還是 Container Service | `aigo-worker-vs-service` |
   | 自管版的安裝與叢集維運 | `aigo-install`、`aigo` |

   v2 技能還沒寫到的入門步驟（取得 CLI、重設密碼、第一次登入）先照 §4。

## 4. v2 技能還沒涵蓋的入門步驟（暫行）

> 2026-12-16 依 v2 主線原始碼與 README 整理，**沒有實跑過**（當天 v2 的 CLI 沒有可公開下載的檔案）。
> v2 技能有對應內容之後，以 v2 技能為準，本節不再適用。

1. **取得 CLI**。先確認這套部署有提供：`<v2 網址>/cli/latest` 要回純文字版號（`X.Y.Z`），
   `<v2 網址>/install` 要回 shell script。任何一個回的是網頁，就停下來請使用者聯絡 AI GO 團隊；
   不要從別處找安裝檔，也不要自己編譯。有提供時，把下面的指令給使用者看，同意後才執行：

   ```bash
   curl -fsSL <v2 網址>/install | sh -s -- --api-url <v2 網址>
   aigo --version          # 要等於 /cli/latest 回的版號
   ```

   裝之前先看 §5 的同名 CLI。
2. **密碼（本人）**。v1 的帳號到 v2 通常要重設密碼。判定紀錄裡的 `password_recovery_enabled` 決定走哪一條：

   | 值 | 做法 |
   |---|---|
   | `true` | agent 執行 `aigo --api-url <v2 網址> auth forgot-password --email <信箱>`；本人點信裡的連結，在瀏覽器設新密碼（15 分鐘內有效） |
   | `false` 或沒有這個欄位 | 請租戶的管理員在主控台「成員 → 重設連結」產生連結給本人 |

   只用通行密鑰或 SSO 登入的帳號沒有密碼可用，停下來請使用者問 AI GO 團隊 CLI 要怎麼登入。
3. **登入（本人輸入密碼）**。本人在終端機執行 `aigo --api-url <v2 網址> login --email <信箱>`。
   agent 不代填密碼、不請使用者把密碼貼進對話、不寫進任何檔案。
4. **核對**。agent 執行 `aigo --api-url <v2 網址> auth whoami`，確認登入的是這個租戶
   （線上託管時 `tenant_id` 等於租戶網址的第一段）。`--api-url` 沒帶時 CLI 會連 `http://127.0.0.1:8080`，
   所以每個指令都要帶，或設環境變數 `AIGO_API_URL`。

## 5. 兩代並存的注意事項

- **CLI 同名**。v1 的 Hosted App CLI 和 v2 的 CLI 都叫 `aigo`，預設都裝在 `~/.local/bin`，後裝的會蓋掉先裝的。
  裝 v2 的 CLI 之前先跑 `python scripts/aigo_cli_check.py --json`：
  機器上有 v1 的 CLI，而且還有 v1 租戶的 Hosted App 要部署時，先照該腳本印出的做法把 v1 的 CLI 移到另一個目錄
  （`AIGO_BIN_DIR`＋`AIGO_V1_CLI`）。Windows 加 WSL 的機器不會撞：v1 的是 Windows 這側的 `aigo.exe`，v2 的在 WSL 裡。
- **憑證各自獨立**。v1 在 `~/.aigo/.env` 與 `<工作區>/.aigo/token.json`，v2 在 `~/.config/aigo/credentials.json`。不要互相搬。
- **專案目錄分開**。v2 的 `aigo dev` 預設也把本機狀態放在專案的 `.aigo/`。v2 的專案另開目錄，不要建在 v1 的工作區裡。
- **平台問題的回報**。v2 的問題用 v2 的 `aigo-issue-report` 技能，不用本 skill 的 `report_issue.py`。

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

# x-bookmark-V1 — 雙 Agent 協作系統

## 語言
一律繁體中文。程式碼、指令保持英文。

## 架構（重要）
這是 **2 Agent + 7 角色** 系統，採用 v3.1 雙 Agent 協作模式管理 x-bookmark-V1 開發。

**x-bookmark 技術棧**：Python / tkinter / SQLite
- CLI 入口：`src/cli.py`（argparse）
- GUI：`src/gui/`（tkinter，含虛擬捲動補丁）
- 資料層：`src/db.py`（SQLite + WAL）
- 資料模型：`src/models.py`（Bookmark / Tag / SyncState dataclass）
- 三階段 pipeline：importer → link_fetcher → ai_helper
- 測試：`tests/`（pytest，基線 130/130）

**Agent 角色分工**：
- **Supervisor**（你現在可能就是）：管 kanban、監工、向人類匯報、接插話。不直接做事。
- **Executor**：被 Supervisor 派工後，扮演卡片指定的角色（7 選 1）執行。每張卡一次切一個角色。

## 7 角色（都是 Executor 扮演，不是獨立 session）
| 角色 | 定義檔 | 主要職責 |
|------|--------|---------|
| TeamLead | `roles/teamlead.md` | 架構決策、Sprint 規劃、任務拆分 |
| Auditor | `roles/auditor.md` | 跨角色系統診斷 |
| PromptEngineer | `roles/prompt-engineer.md` | 角色定義維護、prompt 優化 |
| InfraBuilder | `roles/infra-builder.md` | 目錄骨架、資產搬運、基礎建設 |
| Evaluator | `roles/evaluator.md` | 品質評估、Phase 驗收 |
| Researcher | `roles/researcher.md` | 技術調查、文件摘要 |
| IntegrationTester | `roles/integration-tester.md` | 端到端測試、真實資料驗收 |

## 運作模式：拉動式 + 信差 watcher
**沒有任務時系統靜止**。有訊號時 watcher 自動戳對應視窗。
- 人類 → 寫需求給 Supervisor
- Supervisor → 開卡 → 寫 `shared/.pending_executor` → watcher 自動戳 Executor
- Executor → 做完 → 寫 `[DONE]` 到卡片 + 寫 `shared/.pending_supervisor` → watcher 自動戳 Supervisor
- Supervisor → 驗收（比對真實檔案 vs 宣稱）→ 移到 Done 或打回 Review

## 你開始前必讀
1. 讀 `CLAUDE.md`（這份）
2. 讀 `agents/<你的身份>.md`（supervisor.md 或 executor.md）
3. 讀 `context-pack.md`（當前 sprint 焦點）
4. 讀 `shared/.pending_<你的身份>`（如果存在）
5. 讀 `kanban.md`

## 紅線
1. **Executor 做 Supervisor 驗** — 做的人不驗收
2. **宣稱 Done 必附交付物路徑** — 無交付物一律退回
3. **Supervisor 用真實檔案變化驗收**（`git diff` / `ls -la mtime`），不只看文字宣稱
4. **角色扮演要印出來** — Executor 每段輸出前加 `【角色名】` 標頭
5. **失敗 2 次升級人類** — 同問題重試 2 次未解決，停手問人

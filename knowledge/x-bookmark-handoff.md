# x-bookmark 承接包

> 產出者：Researcher（CARD-003）
> 產出時間：2026-04-13
> 原始路徑：`../x-bookmark`
> 目的：供 InfraBuilder 承接、長出 x-bookmark-V1

---

## 專案定位

從 X 平台匯入書籤、展開短連結、抓取外部文章全文，並用 Claude Sonnet 自動摘要與標籤分類的 CLI + GUI 工具，取代舊版 X 書籤整理工具。

---

## 目錄結構盤點

```
x-bookmark/
├── CLAUDE.md              # 團隊規範、技術棧、溝通機制
├── src/                   # 核心邏輯（11 個 .py，共 2060 行）
│   ├── models.py          # Bookmark / Tag / SyncState dataclass（51 行）
│   ├── db.py              # SQLite CRUD + 工廠方法 + WAL（368 行）
│   ├── tweet_parser.py    # X GraphQL 回應解析（225 行）
│   ├── importer.py        # 階段 1：認證 + 分頁 + 去重（319 行）
│   ├── link_fetcher.py    # 階段 2：t.co 展開 + jina 全文（357 行）
│   ├── ai_helper.py       # 階段 3：Claude Sonnet 摘要/標籤（205 行）
│   ├── pipeline.py        # 三階段協調器（127 行）
│   ├── cli.py             # argparse CLI 入口（159 行）
│   ├── exporter.py        # JSON / CSV / Markdown 匯出（188 行）
│   ├── constants.py       # 全域常數配置（60 行）
│   └── gui/               # tkinter GUI（5 個檔案）
│       ├── app.py         # 主視窗
│       ├── card_area.py   # 書籤卡片區（含虛擬捲動）
│       ├── detail_dialog.py # 詳細頁 + 手動抓取觸發
│       ├── sidebar.py     # 側邊欄篩選
│       └── styles.py      # 視覺樣式
├── tests/                 # 130 筆測試（全過）
│   ├── conftest.py        # 記憶體 DB fixture
│   ├── fixtures/          # sample_curl.txt, sample_graphql.json, sample_tweets.json
│   └── test_*.py          # 8 個測試檔（模組各一）
├── docs/                  # 4 個文件
│   ├── architecture.md    # 系統架構、資料流、模組設計
│   ├── implementation-plan.md  # Phase 0-5 任務分解
│   ├── retrospective.md   # 9 項 bug 根因分析
│   └── team-retrospective.md   # 多 Agent 協作經驗總結
├── knowledge/
│   ├── inbox/             # 含 src/ 各檔備份（開發期間複製的快照）
│   └── summaries/         # 空（未使用）
├── roles/                 # 4 個角色定義：TechLead / BackendDev / AIEngineer / Reviewer
├── launchers/             # Launch_XBookmark.command、Run_XBookmark.command
├── data/                  # bookmarks.db（主資料庫）、bookmarks.db.bak_20260407
├── logs/                  # 空
├── plans/                 # 空
└── shared/                # board.md、watcher.sh、shutdown.sh
```

---

## 核心資產

以下檔案是 V1 **必須帶過去**的（直接繼承或重構基礎）：

| 路徑 | 重要度 | 說明 |
|------|--------|------|
| `src/models.py` | ★★★ | Bookmark dataclass，欄位設計已穩定，V1 直接沿用 |
| `src/db.py` | ★★★ | `_bookmark_from_row()` 工廠、WAL、FK、JOIN 查標籤，架構成熟 |
| `src/tweet_parser.py` | ★★★ | X GraphQL 解析重寫版，多層 fallback cursor，不可丟棄 |
| `src/importer.py` | ★★★ | 三種認證方式 + 增量去重 + 429 退避，完整可用 |
| `src/link_fetcher.py` | ★★★ | 防禦性抓取邏輯（登入牆處理、指數退避），歷經真實資料驗證 |
| `src/ai_helper.py` | ★★☆ | Sonnet 整合 + JSON 解析容錯，可直接複用 |
| `src/pipeline.py` | ★★☆ | 三階段協調，結構簡潔 |
| `src/constants.py` | ★★☆ | 統一常數，V1 繼承後按需調整 |
| `tests/fixtures/` | ★★★ | 真實 X GraphQL 回應快照，回歸測試不可少 |
| `tests/conftest.py` | ★★☆ | 記憶體 DB fixture 設計，V1 複用 |
| `docs/architecture.md` | ★★★ | 資料流圖、Schema、模組責任，V1 設計基線 |

---

## 開發經驗萃取

以下 8 條均有原始文件出處，每條附行號或段落。

### 1. 模組接縫是最大風險（不是模組本身）
> 出處：`docs/retrospective.md` §2.1「團隊分工的盲區」

多 Agent 按職責分工後，問題大多出在**模組之間的接縫**，而非各模組內部。具體案例：t.co 短網址問題兩端各自假設對方會處理；手動抓取流程跨三層（detail_dialog → jina → DB + AI）沒有人完整負責。
**V1 對策**：每條端到端使用者路徑必須指定整合負責人。

### 2. 必須用真實規模資料跑完整流程
> 出處：`docs/retrospective.md` §2.2「沒有真實資料的整合測試」

9 個用戶回報問題全部只在 537 筆真實書籤時才暴露（t.co、jina 登入牆兩種變體、tkinter Canvas 32767px 限制）。
**V1 對策**：Phase 驗收標準加入「≥100 筆真實資料全流程」。

### 3. 外部服務用「白名單提取」不用「黑名單過濾」
> 出處：`docs/retrospective.md` §2.3「外部服務的不可預測性」；`docs/team-retrospective.md` §五、「外部內容解析用白名單」

jina 回傳包含 Markdown 元資料、互動數字、UI 按鈕文字。正確做法是**假設格式混亂，主動提取有用內容**，而非假設格式正確再過濾例外。
**V1 對策**：link_fetcher 的 full_text 清洗邏輯維持白名單策略。

### 4. GUI 框架需提前做 Spike（大資料量 + 複雜互動）
> 出處：`docs/retrospective.md` §2.4「GUI 框架的隱性限制」；`docs/team-retrospective.md` §4.3

tkinter Canvas 僅支援 ±32767px（16-bit），537 筆書籤就超限，觸發主頁捲動 46% 停止的 bug（FIX 已處理為虛擬捲動）。bind_all 事件無差別傳播也是踩到才知道。
**V1 對策**：若 GUI 方案不變，保留虛擬捲動設計；若換框架，Phase 0 先做 Spike。

### 5. TechLead「不寫程式碼」規則需要強制約束才有效
> 出處：`docs/team-retrospective.md` §二、2.1「TechLead 角色失控」（第 33-47 行）

實際上 Phase 2-5 全部程式碼由 TechLead 完成，AIEngineer 使用率不到 33%。根因是分派任務的溝通成本高於自己動手。v3.1 的 Supervisor/Executor 分離架構正是針對此問題的直接改良。

### 6. 遇到第二個同類問題就停下來做系統性分析
> 出處：`docs/retrospective.md` §2.5「逐步修補 vs 系統性規劃」（第 68-75 行）

逐個修補（t.co → 登入牆 → 第二種登入牆）效率遠低於一次系統性盤點 full_text 的 5 種邊界案例。
**V1 對策**：Reviewer 在 code review 時需列出「這段程式碼的邊界案例」。

### 7. 角色分工應按「資料流方向」不按「技術概念」
> 出處：`docs/team-retrospective.md` §二、2.2「AIEngineer 嚴重低度利用」（第 48-59 行）

link_fetcher 和 pipeline 在架構上更接近資料處理而非 AI，分給 AIEngineer 不自然，導致 BackendDev 越界完成。
**V1 對策**：角色按端到端流程分工，不按技術領域分工。

### 8. board.md 超過 100 行必須歸檔，.pending 讀取即刪除
> 出處：`docs/team-retrospective.md` §三、3.1-3.2（第 81-112 行）

board.md 膨脹至 274 行（10000+ token），且 .pending_TechLead 累積大量過時訊息，兩者都造成 agent 讀取成本暴增。v3.1 的 kanban + cards 分散架構已解決此問題。

---

## 已知坑 / 未完成項

根據 data/、plans/、logs/、tests/ 現況推論：

| # | 項目 | 來源 | 狀態 |
|---|------|------|------|
| 1 | `data/bookmarks.db` 含真實資料，V1 需要設計遷移方案 | data/ 目錄 | 待決策 |
| 2 | `plans/` 目錄為空，無未來計畫文件 | plans/ 目錄 | — |
| 3 | `logs/` 目錄為空，無執行日誌（無法回溯歷史問題） | logs/ 目錄 | 建議 V1 加 logging |
| 4 | `knowledge/summaries/` 為空（Researcher 角色從未實際運作） | knowledge/ | — |
| 5 | GUI 已完成但**未納入正式測試**（tests/ 無 test_gui.py） | tests/ 目錄 | V1 需補或接受 |
| 6 | `src/gui/` 存在但 implementation-plan.md 沒有 GUI Phase 規劃 | plan vs code | GUI 是事後決策，文件未更新 |
| 7 | jina.ai 為付費服務，V1 需確認 API key 策略 | architecture.md §5 | 待確認 |
| 8 | `data/bookmarks.db.bak_20260407_200101` 存在，表示曾有重大 schema 異動 | data/ 備份 | 遷移時注意 |

---

## V1 承接建議

| # | 建議 | 類別 | 理由 |
|---|------|------|------|
| 1 | **保留** `src/models.py`、`db.py`、`tweet_parser.py` 全部邏輯 | 保留 | 三個模組已通過真實資料驗證，穩定無需重寫 |
| 2 | **保留** `src/link_fetcher.py` 的防禦性抓取邏輯（登入牆處理、白名單清洗） | 保留 | 這些邏輯是踩過真實坑才得到的，重寫會重踩 |
| 3 | **保留** `tests/fixtures/` 所有快照檔案 | 保留 | 真實 X GraphQL 回應難以重新取得，fixtures 是最珍貴的測試資產 |
| 4 | **重構** GUI 層，Phase 0 先做 Spike 確認框架選型 | 重構 | 現有 tkinter 已有多個 workaround（虛擬捲動、事件 unbind），技術債明顯；且無 GUI 測試覆蓋 |
| 5 | **重構** `src/pipeline.py` 加入端到端整合測試（用 ≥100 筆真實資料驗收） | 重構 | 現有 pipeline 測試全部用 mock，真實資料問題無法被發現 |
| 6 | **拋棄** `knowledge/inbox/`（src 快照）與 `knowledge/summaries/`（空） | 拋棄 | 這是舊版 x-bookmark Researcher 角色的殘留，v3.1 系統管理不在此 |
| 7 | **新增** 執行日誌機制（`logs/` 目前空）與資料庫遷移腳本 | 新增 | V1 若承接現有 bookmarks.db，需要 schema diff + 遷移工具；日誌是生產必備 |

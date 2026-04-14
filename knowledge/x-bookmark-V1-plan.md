# x-bookmark-V1 Sprint 計劃

> 產出者：TeamLead（CARD-004）
> 產出時間：2026-04-13
> 基於：`knowledge/x-bookmark-handoff.md`
> 人類已定決策：GUI 維持 tkinter、DB 從原版複製獨立副本

---

## V1 定位與範圍

**一句話差異**：V1 以 v3.1 雙 Agent 協作模式重新管理 x-bookmark，沿用全部已驗證的核心邏輯（src/、tests/），修復已知技術債（無日誌、GUI 無測試、pipeline 缺真實資料驗收），並納入 kanban 可追蹤的開發流程。

**Scope IN**：
- 複製 src/（CLI + GUI）、tests/、docs/ 到 V1 專案
- 複製 bookmarks.db 作為 V1 獨立副本
- 補充 logging 機制
- 補充 GUI 冒煙測試（test_gui_smoke.py）
- 補充端到端真實資料驗收流程

**Scope OUT**：
- 不換 GUI 框架（維持 tkinter）
- 不共用原版 bookmarks.db
- 不重寫 src/models.py、db.py、tweet_parser.py、importer.py、link_fetcher.py
- 不做 Notion 整合（handoff §3.3 為建議，非 V1 範圍）

---

## Phase 分解

### Phase 0：專案骨架建立 + 資產搬運
**目標**：建立 V1 目錄結構、搬入核心資產、確認環境可運行

| 交付物 | 角色 | 驗收標準 |
|--------|------|----------|
| V1 目錄骨架（含 agents/roles/skills/cards/kanban/shared/） | InfraBuilder | `ls` 驗證結構完整 |
| src/ 全部複製到 V1/src/ | InfraBuilder | `python -m py_compile src/*.py` 通過 |
| tests/ + fixtures/ 複製 | InfraBuilder | `pytest` 130/130 |
| bookmarks.db 複製為 V1/data/bookmarks.db | InfraBuilder | 檔案存在且 size > 0 |
| CLAUDE.md（v3.1 模式，含技術棧說明） | InfraBuilder | 含「語言/架構/角色」三段 |
| context-pack.md 初版 | InfraBuilder | 含 Sprint 1 目標 |

**預估卡數**：2 張（骨架 + 資產搬運）

---

### Phase 1：補強測試 + 日誌機制
**目標**：彌補已知測試缺口，建立執行日誌，讓 V1 具備可觀察性

| 交付物 | 角色 | 驗收標準 |
|--------|------|----------|
| `src/logger.py`（統一 logging 模組） | InfraBuilder | import 不報錯，logs/ 有輸出 |
| 各 src/*.py 注入 logger 呼叫 | InfraBuilder | 執行 `python -m src.cli status` 後 logs/ 有記錄 |
| `tests/test_gui_smoke.py`（GUI 冒煙測試） | IntegrationTester | pytest 通過，測試 app 啟動、sidebar、card_area 初始化 |
| Phase 1 驗收 | IntegrationTester | pytest 全過（含 GUI 冒煙）+ py_compile 通過 |

**預估卡數**：2 張（logger + GUI 測試）

---

### Phase 2：端到端真實資料驗收
**目標**：用 V1 複製的 bookmarks.db 跑完整三階段，確認無迴歸

| 交付物 | 角色 | 驗收標準 |
|--------|------|----------|
| 整合測試腳本 `tests/test_e2e_real.py` | IntegrationTester | 測試：importer→link_fetcher→ai_helper 各階段讀 DB 結果正確 |
| 執行 `python -m src.cli status` 回報 V1 DB 現況 | IntegrationTester | 輸出 total_bookmarks > 0 |
| 真實資料壓測報告（≥100 筆跑 fetch + summarize） | IntegrationTester | logs/ 有完整執行記錄，無未處理例外 |
| Phase 2 驗收 | Evaluator | 報告確認：覆蓋 handoff §已知坑 #1、#3、#5 三項 |

**預估卡數**：2 張（整合測試腳本 + 壓測執行）

---

### Phase 3：穩定化 + 上線就緒
**目標**：修復 Phase 2 發現的問題，確認 launcher 可用，Supervisor 做最終驗收

| 交付物 | 角色 | 驗收標準 |
|--------|------|----------|
| FIX 清單（Phase 2 發現問題） | InfraBuilder | 每條 FIX 有 commit 或修改路徑 |
| 更新 launcher（V1 路徑） | InfraBuilder | 雙擊啟動 GUI 無報錯 |
| 最終整合驗收 | IntegrationTester | pytest 全過 + py_compile + GUI 冒煙 + 真實資料全流程 |

**預估卡數**：1-2 張（視 Phase 2 問題數）

---

## 核心資產搬運清單

| 來源路徑（x-bookmark/） | V1 目標路徑 | 處置 | 理由 |
|------------------------|------------|------|------|
| `src/models.py` | `src/models.py` | 原樣複製 | 欄位穩定，已通過真實資料驗證 |
| `src/db.py` | `src/db.py` | 原樣複製 | 工廠方法 + WAL 架構成熟 |
| `src/tweet_parser.py` | `src/tweet_parser.py` | 原樣複製 | X GraphQL fallback 邏輯不可丟棄 |
| `src/importer.py` | `src/importer.py` | 原樣複製 | 三種認證 + 429 退避完整 |
| `src/link_fetcher.py` | `src/link_fetcher.py` | 原樣複製 | 防禦性抓取邏輯歷經真實坑 |
| `src/ai_helper.py` | `src/ai_helper.py` | 原樣複製 | JSON 解析容錯已驗證 |
| `src/pipeline.py` | `src/pipeline.py` | 原樣複製 + 後續補整合測試 | 結構簡潔，Phase 2 補真實資料測試 |
| `src/cli.py` | `src/cli.py` | 原樣複製 | argparse 介面完整 |
| `src/exporter.py` | `src/exporter.py` | 原樣複製 | 三種格式匯出正常 |
| `src/constants.py` | `src/constants.py` | 原樣複製 | 統一常數，視需求微調 |
| `src/gui/` | `src/gui/` | 原樣複製（保留虛擬捲動補丁） | tkinter 不換；虛擬捲動與 unbind 補丁必保留 |
| `tests/conftest.py` | `tests/conftest.py` | 原樣複製 | 記憶體 DB fixture 直接沿用 |
| `tests/fixtures/` | `tests/fixtures/` | 原樣複製 | 真實 X GraphQL 快照最珍貴 |
| `tests/test_*.py`（8 個） | `tests/test_*.py` | 原樣複製 | 130/130 基線保留 |
| `docs/architecture.md` | `docs/architecture.md` | 原樣複製 | V1 設計基線 |
| `docs/implementation-plan.md` | `docs/implementation-plan.md` | 原樣複製（歸檔參考） | 歷史 Phase 紀錄 |
| `docs/retrospective.md` | `docs/retrospective.md` | 原樣複製 | 避免 V1 重踩同樣的坑 |
| `docs/team-retrospective.md` | `docs/team-retrospective.md` | 原樣複製 | 多 Agent 協作教訓 |
| `data/bookmarks.db` | `data/bookmarks.db` | 複製獨立副本 | 人類決策：V1 DB 與原版隔離 |
| `launchers/` | `launchers/` | 重構路徑 | 路徑改為 V1 專案路徑 |
| `knowledge/inbox/` | — | 丟棄 | 舊版 src 快照，v3.1 系統管理不在此 |
| `knowledge/summaries/` | — | 丟棄 | 空目錄，無用 |
| `roles/`（4 角色） | — | 丟棄 | V1 改用 v3.1 的 7 角色體系 |
| `shared/board.md` | — | 丟棄 | V1 改用 v3.1 kanban + cards 架構 |

---

## 目錄骨架

```
x-bookmark-V1/
├── CLAUDE.md                  # v3.1 模式規範
├── context-pack.md            # 當前 Sprint 焦點
├── kanban.md                  # 看板主檔（Backlog/Todo/Doing/Review/Done）
├── agents/
│   ├── supervisor.md          # 複製自 v3.1
│   └── executor.md            # 複製自 v3.1
├── roles/                     # 複製自 v3.1（7 角色）
│   ├── teamlead.md
│   ├── auditor.md
│   ├── prompt-engineer.md
│   ├── infra-builder.md
│   ├── evaluator.md
│   ├── researcher.md
│   └── integration-tester.md
├── skills/                    # 複製自 v3.1
├── cards/                     # 執行中卡片
├── archive/                   # 已關閉卡片
├── knowledge/
│   └── x-bookmark-handoff.md  # 承接包（從 v3.1 複製）
├── src/                       # 從 x-bookmark 複製
│   ├── gui/
│   └── *.py
├── tests/
│   ├── fixtures/
│   ├── conftest.py
│   └── test_*.py
├── docs/                      # 從 x-bookmark 複製
├── data/
│   └── bookmarks.db           # 從 x-bookmark/data/ 複製的獨立副本
├── logs/                      # 空，Phase 1 建立後有輸出
├── shared/
│   ├── .pending_supervisor
│   ├── .pending_executor
│   ├── status.json
│   └── stop-watcher.sh
├── trace/                     # Executor tool-call log
├── bin/                       # 複製自 v3.1
│   └── watcher-status.sh
└── Launch_V1.command          # 啟動腳本（v3.1 模式）
```

---

## 角色對應

| 舊版 x-bookmark 角色 | 主要職責 | v3.1 映射角色 | 說明 |
|---------------------|---------|--------------|------|
| TechLead | 架構決策 + 任務分派 | **TeamLead** | 直接對應；v3.1 強制「不寫程式碼」靠 Supervisor/Executor 分離實現 |
| BackendDev | 資料層 + CLI + 全部實作 | **InfraBuilder** | 對應「建構者」；按端到端流程分工，不按技術概念 |
| AIEngineer | ai_helper + 部分 pipeline | **InfraBuilder**（主）+ **Researcher**（prompt 設計）| 舊版低度利用，V1 合併入 InfraBuilder；prompt 優化交 Researcher |
| Reviewer | code review + Phase 驗收 | **Evaluator** + **IntegrationTester** | 拆分：Evaluator 做品質評估，IntegrationTester 做端到端驗收 |
| —（無此角色） | 系統診斷 | **Auditor** | v3.1 新增，跨角色健康診斷 |
| —（無此角色） | 角色定義維護 | **PromptEngineer** | v3.1 新增，維護 roles/*.md |

---

## 首 3 張執行卡草案

### CARD-V1-001：建立 V1 專案骨架
```
role: InfraBuilder
title: 建立 x-bookmark-V1 目錄骨架與 v3.1 協作設施
目標:
  - mkdir x-bookmark-V1/（完整結構見「目錄骨架」）
  - 複製 v3.1 的 agents/、roles/、skills/、bin/、shared/ 模板
  - 撰寫 CLAUDE.md（v3.1 模式 + x-bookmark 技術棧）
  - 撰寫 context-pack.md Sprint 1 焦點
  - 建立 kanban.md 初版（含 CARD-V1-002、V1-003 進 Backlog）
驗收條件:
  - [ ] 目錄結構存在（ls 驗證）
  - [ ] CLAUDE.md 含語言/架構/角色三段
  - [ ] kanban.md 存在且含初始卡片
  - [ ] shared/.pending_* 空檔存在（系統可運作）
```

### CARD-V1-002：搬運核心資產（src/tests/docs/data）
```
role: InfraBuilder
title: 從 x-bookmark 搬運全部核心資產到 V1
目標:
  - cp -r x-bookmark/src/ x-bookmark-V1/src/
  - cp -r x-bookmark/tests/ x-bookmark-V1/tests/
  - cp -r x-bookmark/docs/ x-bookmark-V1/docs/
  - cp x-bookmark/data/bookmarks.db x-bookmark-V1/data/bookmarks.db（獨立副本）
  - cp -r x-bookmark/launchers/ → 修改路徑後複製
驗收條件:
  - [ ] python -m py_compile src/*.py 全過
  - [ ] pytest 130/130（基線不能降）
  - [ ] data/bookmarks.db 存在且 mtime 晚於卡片 created
  - [ ] 原版 x-bookmark/ 無任何檔案被修改（mtime 不變）
```

### CARD-V1-003：補充 logging + GUI 冒煙測試
```
role: InfraBuilder（logging）+ IntegrationTester（GUI 測試）
title: 補強可觀察性與 GUI 測試覆蓋
目標:
  - 撰寫 src/logger.py，各 src/*.py 注入 logger
  - 撰寫 tests/test_gui_smoke.py（啟動 GUI → 驗證視窗初始化 → 關閉）
驗收條件:
  - [ ] 執行 python -m src.cli status 後 logs/ 有輸出
  - [ ] pytest tests/test_gui_smoke.py 通過
  - [ ] pytest 全過（不低於 130/130）
```

---

## 風險與緩解

| # | 風險 | 來源 | V1 具體預防措施 |
|---|------|------|----------------|
| 1 | **模組接縫問題重現**（handoff 經驗 #1）| 舊版 9 個用戶回報問題大多在接縫 | CARD-V1-003 和 Phase 2 強制要求端到端整合測試，IntegrationTester 負責「手動抓取→DB→AI→GUI 顯示」全路徑驗收 |
| 2 | **mock 測試過關、真實資料失敗**（handoff 經驗 #2）| 537 筆書籤才暴露的問題 | Phase 2 驗收標準強制「≥100 筆真實書籤跑完整三階段」，列為 Evaluator 驗收前提條件 |
| 3 | **外部服務解析失效**（handoff 經驗 #3）| jina 回傳格式不穩定 | link_fetcher.py 原樣複製（不重寫），保留白名單清洗邏輯；tests/fixtures/ 保存真實回傳快照作為回歸測試基線 |
| 4 | **DB 遷移風險**（handoff 已知坑 #1/#8）| bookmarks.db.bak 存在表示曾有 schema 異動 | CARD-V1-002 驗收：複製後立即執行 `python -m src.cli status` 確認 DB schema 可讀，如有欄位差異立即開 FIX 卡 |

# 實作計畫 — Phase 任務分解

> 維護人：TechLead | 最後更新：2026-04-06
> 人類決策記錄：CLI 程式、重寫 extract_tweets、驗證優先、自動認證優先、AI 用 Sonnet

## Phase 0：測試基礎建設 + 假資料
**目標**：建立測試框架和測試用假資料，讓後續開發能邊寫邊驗證

| # | 任務 | 角色 | 檔案 | 驗收標準 |
|---|------|------|------|----------|
| 0.1 | 建立專案結構 + __init__.py | BackendDev | src/, tests/ | 能 `python -m src.cli` |
| 0.2 | 從舊 DB 擷取測試資料 | BackendDev | tests/fixtures/ | sample_graphql.json, sample_tweets.json |
| 0.3 | 建立測試框架 | BackendDev | tests/conftest.py | pytest 能跑，有記憶體 DB fixture |
| 0.4 | Phase 0 驗收 | Reviewer | — | `pytest` 通過，fixtures 資料合理 |

## Phase 1：核心資料層 + 推文解析
**目標**：models + db + tweet_parser 完成並通過測試

| # | 任務 | 角色 | 檔案 | 驗收標準 |
|---|------|------|------|----------|
| 1.1 | 資料模型定義 | BackendDev | src/models.py | Bookmark/Tag/SyncState dataclass，無 UI 欄位 |
| 1.2 | SQLite DB 層 | BackendDev | src/db.py | CRUD 完整，`_bookmark_from_row` 工廠，JOIN 取標籤 |
| 1.3 | DB 單元測試 | BackendDev | tests/test_db.py | 覆蓋 insert/query/update/delete/tags/sync |
| 1.4 | 重寫 tweet_parser | BackendDev | src/tweet_parser.py | extract_tweets + find_bottom_cursor |
| 1.5 | tweet_parser 測試 | BackendDev | tests/test_tweet_parser.py | 用 fixture JSON 驗證解析結果正確 |
| 1.6 | 常數配置 | BackendDev | src/constants.py | 匯入延遲、重試、標籤顏色等 |
| 1.7 | Phase 1 驗收 | Reviewer | — | pytest 全過，py_compile 通過 |

## Phase 2：匯入引擎
**目標**：能透過自動/手動方式匯入 X 書籤

| # | 任務 | 角色 | 檔案 | 驗收標準 |
|---|------|------|------|----------|
| 2.1 | 自動認證（pycookiecheat） | BackendDev | src/importer.py | auto_grab() 讀 Chrome cookies 組裝 request |
| 2.2 | cURL 解析器 | BackendDev | src/importer.py | parse_curl() 支援多行、-H/-b/--data |
| 2.3 | 分頁 + 去重 + rate limit | BackendDev | src/importer.py | cursor 分頁、連續3頁重複停止、429退避 |
| 2.4 | 匯入測試（mock HTTP） | BackendDev | tests/test_importer.py | mock API 回應，驗證 DB 新增/去重正確 |
| 2.5 | CLI import + sync + status | BackendDev | src/cli.py | 三個指令可用 |
| 2.6 | Phase 2 驗收 | Reviewer | — | pytest 全過，mock 流程正確 |

## Phase 3：連結抓取
**目標**：展開短連結、抓取外部文章全文

| # | 任務 | 角色 | 檔案 | 驗收標準 |
|---|------|------|------|----------|
| 3.1 | URL 提取 + t.co 展開 | BackendDev | src/link_fetcher.py | HEAD+GET 雙策略，正確展開 |
| 3.2 | jina.ai 全文抓取 | BackendDev | src/link_fetcher.py | 能抓外部文章，限 10000 字 |
| 3.3 | URL 過濾 + 重試 + 限速 | BackendDev | src/link_fetcher.py | 跳過無效連結，指數退避，3 次重試 |
| 3.4 | 連結抓取測試 | BackendDev | tests/test_link_fetcher.py | mock HTTP，驗證展開/抓取/過濾 |
| 3.5 | CLI fetch 命令 | BackendDev | src/cli.py | `python -m src.cli fetch` 可用 |
| 3.6 | Phase 3 驗收 | Reviewer | — | pytest 全過，mock 流程正確 |

## Phase 4：AI 摘要
**目標**：用 Claude Sonnet 自動摘要、分類、標籤

| # | 任務 | 角色 | 檔案 | 驗收標準 |
|---|------|------|------|----------|
| 4.1 | Claude Sonnet 整合 | AIEngineer | src/ai_helper.py | `claude -p --model sonnet` 單筆可用 |
| 4.2 | Prompt 設計（含外部文章） | AIEngineer | src/ai_helper.py | 推文+linked_content→JSON(summary+tags) |
| 4.3 | 批次摘要 + fallback | AIEngineer | src/ai_helper.py | 10 筆/批，失敗逐筆重試，fallback 截取 |
| 4.4 | AI 測試（mock subprocess） | AIEngineer | tests/test_ai_helper.py | mock claude 輸出，驗證解析+fallback |
| 4.5 | CLI summarize 命令 | AIEngineer | src/cli.py | `python -m src.cli summarize` 可用 |
| 4.6 | Phase 4 驗收 | Reviewer | — | pytest 全過，mock 摘要品質合理 |

## Phase 5：整合 + 匯出
**目標**：完整流程串通、匯出功能

| # | 任務 | 角色 | 檔案 | 驗收標準 |
|---|------|------|------|----------|
| 5.1 | Pipeline 協調器 | BackendDev | src/pipeline.py | 三階段串接，進度回報 |
| 5.2 | 一鍵全流程 CLI | BackendDev | src/cli.py | `python -m src.cli run` 全自動 |
| 5.3 | JSON 匯出 | BackendDev | src/exporter.py | tweet_id 為 key，version=2 |
| 5.4 | CSV + Markdown 匯出 | BackendDev | src/exporter.py | 格式正確可讀 |
| 5.5 | 端到端測試 | BackendDev | tests/test_pipeline.py | 全 mock，三階段正確串接 |
| 5.6 | 最終整合驗收 | Reviewer | — | 全流程端到端通過 |

## 依賴關係

```
Phase 0（測試基礎建設）
  ↓
Phase 1（核心資料層 + 推文解析）
  ↓
Phase 2（匯入引擎）── 依賴 Phase 1 的 DB + tweet_parser
  ↓
Phase 3（連結抓取）── 依賴 Phase 1 的 DB
  ↓
Phase 4（AI 摘要）── 依賴 Phase 3 的 linked_content
  ↓
Phase 5（整合匯出）── 依賴全部
```

## 開工順序

1. **Phase 0** → BackendDev 建基礎，Reviewer 驗收
2. **Phase 1** → BackendDev 主導，Reviewer 驗收
3. **Phase 2** → BackendDev 主導，Reviewer 驗收
4. **Phase 3** → BackendDev 主導，Reviewer 驗收
5. **Phase 4** → AIEngineer 主導，BackendDev 支援 CLI，Reviewer 驗收
6. **Phase 5** → BackendDev 整合，Reviewer 最終驗收

## 驗收檢查清單（每個 Phase）

- [ ] `python -m pytest tests/` 全部通過
- [ ] `python -m py_compile src/*.py` 無語法錯誤
- [ ] Reviewer code review 通過
- [ ] 無未處理的例外（mock 流程完整）
- [ ] 無硬編碼路徑或密碼

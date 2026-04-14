# X 書籤全文抓取工具 — 系統架構

> 維護人：TechLead | 最後更新：2026-04-06

## 設計原則

1. **關注點分離** — 爬蟲、資料、AI、IO 各自獨立模組，不互相耦合
2. **CLI 獨立程式** — 純命令列工具，可獨立執行（不依賴 GUI）
3. **三階段 Pipeline** — 沿用舊版成功設計，每階段可獨立執行、可中斷、可重入
4. **驗證優先** — 每個模組都有測試資料和驗證流程，先驗證再上線
5. **自動認證優先** — pycookiecheat 讀 Chrome cookies 為主，手動 cURL 為備用

## 舊版失敗教訓（必須避免）

| 舊版問題 | 新版對策 |
|---------|---------|
| UI/爬蟲混雜（importer.py 800 行） | 純邏輯模組，零 UI 程式碼 |
| db.py 重複建構 Bookmark（3 處複製貼上） | 統一 `_bookmark_from_row()` 工廠方法 |
| 外部依賴 replay_x_curl.py 路徑寫死 | 重寫 `extract_tweets()` 內建到專案 |
| 連結抓取無重試（單個失敗卡住） | 指數退避 + timeout + 重試 |
| AI 只用推文前 300 字 | 含外部文章全文一起送 Sonnet |
| cursor 解析脆弱（單一策略） | 多層 fallback |
| sidebar.py 第 281 行有 bug（引用未定義的 row） | 不做 GUI，無此問題 |

## 整體架構

```
src/
├── __init__.py
├── models.py          # 資料結構（純資料，無 UI 欄位）
├── db.py              # SQLite 資料層（統一查詢、工廠方法）
├── tweet_parser.py    # X GraphQL 回應解析（重寫自 replay_x_curl.py）
├── importer.py        # 階段 1：認證 + X API 分頁 + 去重
├── link_fetcher.py    # 階段 2：短連結展開 + 全文抓取
├── ai_helper.py       # 階段 3：Claude Sonnet 摘要/分類
├── exporter.py        # 匯出（JSON / CSV / Markdown）
├── pipeline.py        # 三階段協調器
├── cli.py             # CLI 入口（argparse）
└── constants.py       # 常數配置
tests/
├── __init__.py
├── fixtures/          # 測試用假資料
│   ├── sample_curl.txt         # 範例 cURL 指令
│   ├── sample_graphql.json     # 範例 X API 回應
│   └── sample_tweets.json      # 預期解析結果
├── test_models.py
├── test_db.py
├── test_tweet_parser.py
├── test_importer.py
├── test_link_fetcher.py
├── test_ai_helper.py
└── test_pipeline.py
```

## 資料流

```
認證取得（自動讀 Chrome cookies / 手動貼 cURL）
         │
         ▼
┌─ 階段 1：importer ─────────────────────────────────┐
│  auto_grab() → cookies → 組裝 request spec         │
│  或 parse_curl() → request spec                    │
│  分頁迴圈：X GraphQL API → tweet_parser 解析       │
│  去重（tweet_id）+ 增量同步（cursor + 連續重複判定） │
│  → INSERT bookmarks                                │
└────────────────────────────────────────────────────┘
         │
         ▼
┌─ 階段 2：link_fetcher ─────────────────────────────┐
│  SELECT 尚未處理連結的書籤                           │
│  extract_urls() → expand_tco() → 過濾無效連結       │
│  fetch_article_via_jina() → Markdown 全文           │
│  重試機制（指數退避，最多 3 次）                      │
│  → UPDATE linked_urls / linked_content              │
└────────────────────────────────────────────────────┘
         │
         ▼
┌─ 階段 3：ai_helper ──────────────────────────────┐
│  SELECT 尚未摘要的書籤（含 linked_content）         │
│  Claude Sonnet：推文全文 + 外部文章 → 摘要 + 標籤  │
│  批次 10 筆，失敗逐筆重試                           │
│  → UPDATE summary + INSERT tags                    │
└────────────────────────────────────────────────────┘
         │
         ▼
┌─ 匯出 ──────────────────────────────────────────┐
│  export: JSON / CSV / Markdown                    │
│  status: 統計 dashboard                           │
└───────────────────────────────────────────────────┘
```

## 模組設計

### 1. models.py — 資料結構

```python
@dataclass
class Bookmark:
    id: int | None = None
    tweet_id: str = ""
    conversation_id: str = ""
    author_handle: str = ""
    author_name: str = ""
    full_text: str = ""
    summary: str = ""
    created_at: str = ""
    lang: str = ""
    favorite_count: int = 0
    retweet_count: int = 0
    reply_count: int = 0
    quote_count: int = 0
    bookmark_count: int = 0
    view_count: int = 0
    source: str = ""
    canonical_url: str = ""
    media_urls: str = "[]"       # JSON array string
    raw_json: str = ""
    linked_urls: str = "[]"      # JSON array string
    linked_content: str = ""
    imported_at: str = ""
    updated_at: str = ""
    tags: list[str] = field(default_factory=list)  # 運行時載入

@dataclass
class Tag:
    id: int = 0
    name: str = ""
    color: str = "#4a90d9"

@dataclass
class SyncState:
    last_cursor: str = ""
    last_sync_at: str = ""
    total_imported: int = 0
```

**vs 舊版**：移除 canvas_x/y/expanded、Group、Connection（CLI 不需要）。保留全部互動數據欄位。

### 2. db.py — 資料層

**核心改進**：
- 統一 `_bookmark_from_row()` 工廠方法（舊版有 3 處複製貼上）
- 單一 JOIN 查詢取書籤+標籤（消滅 N+1）
- 保留 WAL mode + FK 約束
- 移除 canvas_positions、groups_、connections 表

**Schema**：
```sql
bookmarks (id PK, tweet_id UNIQUE, conversation_id, author_handle,
           author_name, full_text, summary, created_at, lang,
           favorite_count, retweet_count, reply_count, quote_count,
           bookmark_count, view_count, source, canonical_url,
           media_urls TEXT, raw_json TEXT,
           linked_urls TEXT, linked_content TEXT,
           imported_at TEXT, updated_at TEXT)

tags (id PK, name UNIQUE, color TEXT)

bookmark_tags (bookmark_id FK, tag_id FK, PK(bookmark_id, tag_id))

sync_state (id=1, last_cursor, last_sync_at, total_imported, saved_request)
```

### 3. tweet_parser.py — X GraphQL 回應解析（重寫）

重寫自 `replay_x_curl.py` 的核心邏輯，內建到專案：
- `extract_tweets(payload)` — 遞迴走訪 GraphQL response，提取正規化推文
- `normalize_tweet(tweet_obj)` — 統一推文欄位格式
- `extract_user_fields(tweet_obj)` — 提取作者資訊
- `find_bottom_cursor(payload)` — 找分頁 cursor（多層 fallback）

### 4. importer.py — 匯入引擎

**認證方式**（優先序）：
1. `auto_grab()` — pycookiecheat 讀 Chrome cookies，自動組裝 API 請求
2. `parse_curl()` — 手動貼上 DevTools cURL
3. `quick_sync()` — 用 DB 儲存的上次認證

**核心邏輯**：
- 分頁迴圈 + cursor 注入
- 增量去重（連續 3 頁全重複 → 停止）
- 429 rate limit 等 60 秒重試
- 401/403 直接中止並提示
- 純邏輯，用 callback 回報進度

### 5. link_fetcher.py — 連結抓取

- regex 提取 URL + 清理尾巴標點
- HEAD → Location 展開 t.co（失敗用 GET follow_redirects）
- jina.ai reader 抓全文（限 10000 字）
- 過濾：跳過圖片/影片/X 內部連結（但允許 /article/）
- **重試**：指數退避，最多 3 次，單筆 timeout 15 秒
- 批次間延遲 0.5-1 秒

### 6. ai_helper.py — AI 處理

- **模型**：Claude Sonnet（`claude -p --model sonnet`）
- **輸入**：推文全文 + linked_content 外部文章（截取前 5000 字）
- JSON prompt → 解析 summary（30 字內）+ tags（最多 5 個）
- 批次 10 筆，失敗逐筆重試
- fallback：推文前 80 字 + 空標籤
- JSON 解析加強（去 code block、處理尾逗號）

### 7. pipeline.py — 三階段協調器

```python
class Pipeline:
    def run_all(self, auth_method="auto"):
        """一鍵全流程"""
        self.stage1_import(auth_method)
        self.stage2_fetch_links()
        self.stage3_summarize()

    def stage1_import(self, auth_method): ...
    def stage2_fetch_links(self): ...
    def stage3_summarize(self): ...
```

### 8. cli.py — 命令列介面

```
python -m src.cli import   [--auto | --curl FILE]    # 階段 1（預設 --auto）
python -m src.cli fetch    [--limit N]               # 階段 2
python -m src.cli summarize [--limit N]              # 階段 3
python -m src.cli run      [--auto | --curl FILE]    # 全流程 1→2→3
python -m src.cli export   [--format json|csv|md]    # 匯出
python -m src.cli status                             # 統計
python -m src.cli sync                               # 快速同步
```

## 驗證策略

### 每個模組的驗證方式

| 模組 | 驗證方式 | 測試資料 |
|------|---------|---------|
| models | 單元測試：建構、序列化 | 手動建構 |
| db | 單元測試：CRUD、JOIN、工廠方法 | 記憶體 DB + 假資料 |
| tweet_parser | 單元測試：解析真實 API 回應 | fixtures/sample_graphql.json（從舊 DB 擷取） |
| importer | 整合測試：mock HTTP → 驗證 DB 狀態 | mock response |
| link_fetcher | 整合測試：mock HTTP → 驗證展開結果 | mock t.co + jina |
| ai_helper | 整合測試：mock subprocess → 驗證解析 | mock claude output |
| pipeline | 端到端測試：全流程 mock | 全部 mock |
| cli | 冒煙測試：各指令不報錯 | 記憶體 DB |

### 驗證流程（每個 Phase 結束前）

1. `python -m pytest tests/` — 全部測試通過
2. `python -m py_compile src/*.py` — 語法檢查
3. Reviewer 人工 code review
4. 用假資料跑完整流程，驗證 DB 狀態正確

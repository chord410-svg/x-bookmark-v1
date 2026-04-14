# Claude Team 開發經驗總結報告

> 日期：2026-04-09
> 專案：X 書籤全文抓取工具
> 目的：總結多 Agent 協作經驗，供未來 Claude Team 設計參考

---

## 一、專案概述

從零開發 X 書籤全文抓取工具，經歷三個大階段：
1. **CLI 核心開發**（Phase 0-5）：資料層、匯入引擎、連結抓取、AI 摘要、匯出
2. **GUI 轉型**：人類決策改為 tkinter GUI，增加視覺化介面
3. **修補迭代**：用戶回報問題 → 修正 → 審查，共三輪

最終成果：pytest 130/130 通過，py_compile 全過，共處理 19 項 FIX。

---

## 二、角色活躍度分析

### 量化數據（基於 board.md 記錄）

| 角色 | 訊息數 | 接收 [TASK] | 產出 [DONE] | 發起 [REVIEW] | 備註 |
|------|--------|-------------|-------------|---------------|------|
| **TechLead** | 48 | — | 多項（含自己動手） | 2 次 | 應不寫程式碼，但實際大量動手 |
| **BackendDev** | 41 | 6 次 | 8 次 | 8 次 | 主力輸出角色 |
| **Reviewer** | 40 | — | — | — | 非常活躍，品質把關有效 |
| **AIEngineer** | 14 | 3 次 | 4 次 | 3 次 | **嚴重低度利用** |

### 關鍵發現

#### 1. TechLead 角色失控 — 「不寫程式碼」規則被打破

TechLead 的定義是「不寫程式碼」，但實際上：
- Phase 2-5 全部程式碼由 TechLead 完成（board.md 第 26 行：「[DONE] Phase 2-5 全部程式碼完成」）
- GUI Phase 1 的 5 個檔案也是 TechLead 完成
- FIX-12 修正 + 測試由 TechLead 完成
- 補齊 Reviewer 提出的測試缺口也由 TechLead 完成

**根因**：當人類操作者直接扮演 TechLead 時，「分派任務」的成本（寫 .pending、等待回應）高於「自己做」的成本，導致 TechLead 退化為全棧開發者。

**建議**：
- 若人類直接扮演 TechLead，需要嚴格的流程約束（例如 CLAUDE.md 強制檢查）
- 或改為：TechLead 純粹是分派腳本，不開放人類直接操作
- 或承認：在小型專案中，TechLead + BackendDev 合併為一個角色更實際

#### 2. AIEngineer 嚴重低度利用

AIEngineer 被定義負責：ai_helper、link_fetcher、pipeline 三個模組。但實際上：
- Phase 0-3 的 link_fetcher 和 pipeline 由 BackendDev 完成
- AIEngineer 只在 Phase 4（AI 摘要）和少量修補中出場
- 14 條訊息 vs BackendDev 的 41 條，使用率不到 1/3

**根因**：
- link_fetcher 和 pipeline 在架構上更接近「資料處理」而非「AI」，分給 AIEngineer 不自然
- TechLead 自己動手做完了本該分派的工作
- 初始分工按「技術概念」分（AI vs 後端），但實際開發時按「資料流順序」分更合理

**建議**：
- 角色分工應按「端到端流程」而非「技術領域」
- 或簡化為：Developer（核心功能）+ Integrator（整合+外部服務）+ Reviewer

#### 3. Reviewer 是最成功的角色

Reviewer 表現出色：
- 共發現 19 項問題（FIX-1 到 FIX-19），包含 4 個必修 BUG
- FIX-10（batch_fetch_links crash）和 FIX-13（去重失效）是會導致運行時崩潰的嚴重 BUG
- 多次「當場修正」提高效率
- 審查維度完整：正確性、可靠性、安全性、可維護性

**成功因素**：
- 職責清晰、邊界明確（只審不寫，除非當場修更快）
- 「對抗式審查」的定位避免了走過場
- 有具體的檢查方法（py_compile + pytest + 人工讀碼）

---

## 三、溝通機制分析

### 3.1 board.md — 唯一溝通管道

**優點**：
- 完整的時間線紀錄，可追溯所有決策和變更
- TAG 系統（TASK/DONE/REVIEW/PASS/FIX/VERIFY）結構清晰

**問題**：
- **膨脹嚴重**：274 行，超過 10000 token，已經需要分段讀取
- **純時間序排列**：無法按主題/模組查找，要找「某個 FIX 的最終結果」需要掃描全文
- **沒有清理機制**：已完成的任務和通過的審查仍佔據空間

**改善建議**：
```
shared/
├── board.md              # 只保留「進行中」的訊息，已完成的歸檔
├── archive/
│   ├── phase-0-1.md      # 歸檔已完成的 Phase
│   └── phase-2-5.md
├── decisions.md           # 重要決策獨立記錄（如「CLI→GUI 轉型」）
└── fix-tracker.md         # FIX 追蹤表（編號、狀態、負責人）
```

### 3.2 .pending 檔案機制

**問題**：
- `.pending_TechLead` 累積了大量過時訊息，沒有被及時清除
- 內容與 board.md 大量重複
- 沒有明確的「已讀」確認機制

**改善建議**：
- .pending 應該是「一次性通知」，讀取後立即刪除
- 或改用更結構化的方式：每個 .pending 檔案只包含一個任務，用檔名編號

### 3.3 Notion 整合建議

如果要將紀錄納入 Notion：

| Notion 元素 | 對應內容 | 建議 |
|------------|---------|------|
| **任務看板** | board.md 的 [TASK]/[DONE] | Kanban：待做 → 進行中 → 審查中 → 完成 |
| **FIX 追蹤器** | FIX-1 到 FIX-19 | 資料庫：編號、嚴重度、發現者、修復者、狀態 |
| **決策日誌** | 架構決策紀錄 | 時間 + 決策 + 理由 + 影響範圍 |
| **Phase 驗收** | [VERIFY] 紀錄 | 檢查清單模板：pytest/py_compile/review |
| **檢討紀錄** | retrospective.md | 每個 Phase 結束後填寫 |

**Notion 設置流程**：
1. 建立「Claude Team 專案」工作區
2. 建立「任務追蹤」資料庫（Status、Assignee、Phase、Priority）
3. 建立「審查紀錄」資料庫（FIX 編號、嚴重度、修復狀態）
4. 建立「決策日誌」頁面（時間序 + 理由）
5. 每個 Phase 結束時，TechLead 將 board.md 歸檔到 Notion

---

## 四、開發流程問題

### 4.1 「接縫處」問題（最大痛點）

retrospective.md 已記錄此問題。核心是：模組各自正確，但串接時出問題。

**具體案例**：
- app.py 呼叫 insert_bookmark() 但沒呼叫 fetch_single_tweet()（手動新增只存 URL）
- link_fetcher 產出 linked_content，但 ai_helper 的 prompt 沒考慮文章全文
- exporter 輸出真正陣列後，importer 端把 list 直接傳入 SQLite（FIX-12）

**解決方案**：
```markdown
## 角色定義新增：整合測試負責人

每個「端到端使用者操作路徑」指定一個整合負責人：

| 操作路徑 | 涉及模組 | 整合負責人 |
|---------|---------|-----------|
| 匯入→抓連結→AI摘要 | importer→link_fetcher→ai_helper | AIEngineer |
| 手動新增→抓取→AI→顯示 | app→link_fetcher→ai_helper→card | BackendDev |
| 匯出→匯入→驗證一致 | exporter→importer→db | BackendDev |

整合負責人需要：
1. 寫端到端測試（不只是模組測試）
2. 用真實資料規模跑過一次
3. 在 board.md 回報整合測試結果
```

### 4.2 缺少「真實資料」驗證階段

所有問題（t.co 登入牆、Canvas 32767px 限制、Markdown 元資料雜訊）都是在用 537 筆真實書籤時才暴露。

**解決方案**：在 implementation-plan.md 的每個 Phase 驗收標準中新增：
```
- [ ] 用 ≥100 筆真實資料跑完整流程
- [ ] 外部服務（jina、X API）的回傳值存為 fixtures
```

### 4.3 GUI 框架的技術驗證不足

tkinter 的 Canvas 32767px 限制和 bind_all 事件傳播問題，都是「踩到才知道」。

**解決方案**：
```
Phase 0 新增：技術 Spike
- [ ] GUI 框架在 500+ 項目下的渲染測試
- [ ] 事件模型驗證（捲動、焦點、鍵盤）
- [ ] 座標系統上限測試
```

---

## 五、推薦的 Claude Team 架色設計（改進版）

### 小型專案（< 2000 行程式碼）

```
2 角色即可：
├── Developer   — 架構 + 實作 + 測試
└── Reviewer    — 對抗式審查 + 驗收
```

### 中型專案（2000-10000 行）

```
3 角色：
├── TechLead      — 架構決策 + 任務分派（不寫程式碼！嚴格執行）
├── Developer     — 全部實作 + 測試
└── Reviewer      — 對抗式審查 + Phase 驗收
```

### 大型專案（> 10000 行）

```
4 角色：
├── TechLead      — 架構決策 + 任務分派 + 整合測試規劃
├── CoreDev       — 資料層 + 核心邏輯
├── IntegrationDev — 外部服務整合 + 端到端流程
└── Reviewer      — 對抗式審查 + Phase 驗收
```

**關鍵改進**：
- 角色按「資料流方向」分工，不按「技術概念」分工
- 明確指定「端到端路徑」的整合負責人
- TechLead 如果是人類操作，要有機制防止「自己動手做」

---

## 六、CLAUDE.md 模板改進建議

### 新增的必要區塊

```markdown
## 整合測試規則
- 每個端到端操作路徑必須有整合測試
- 整合測試使用真實資料規模（≥100 筆）
- 整合測試由路徑負責人撰寫，Reviewer 驗收

## TechLead 行為約束
- TechLead 的 [DONE] 只能出現在「架構文件」和「任務分派」
- 若 TechLead 產出程式碼，Reviewer 應在 board.md 標記 [WARN]
- Phase 驗收時檢查：是否所有程式碼都由指定開發角色完成

## board.md 管理規則
- 每個 Phase 完成後，TechLead 將已完成內容移至 archive/
- board.md 只保留「進行中」和「本 Phase」的訊息
- 超過 100 行時強制歸檔

## .pending 使用規則
- .pending 檔案只包含「需要該角色下一步行動」的訊息
- 讀取後立即刪除
- 不在 .pending 中放已完成的紀錄
```

---

## 七、本次專案的關鍵數據

| 指標 | 數值 |
|------|------|
| 程式碼檔案 | 11 個 src/ + 7 個 tests/ |
| 測試數量 | 130 筆（全過） |
| 審查輪數 | 4 輪 |
| FIX 項目 | 19 項（4 必修 BUG、15 建議） |
| 必修 BUG | FIX-6、FIX-8、FIX-10、FIX-13 |
| 用戶回報問題 | 9 項（retrospective.md） |
| board.md 行數 | 274 行（過長） |
| 角色使用不均 | AIEngineer 使用率 < 33% |

---

## 八、下次 Claude Team 啟動前的檢查清單

- [ ] 角色數量 ≤ 實際需要（寧少勿多）
- [ ] 每個角色都有明確的、不重疊的檔案負責範圍
- [ ] 定義「端到端操作路徑」及其整合負責人
- [ ] TechLead 行為約束寫入 CLAUDE.md
- [ ] board.md 有歸檔機制（每 Phase 清理）
- [ ] .pending 有「讀取即刪除」的明確規則
- [ ] Phase 驗收標準包含「真實資料量測試」
- [ ] 技術 Spike 列入 Phase 0
- [ ] Notion 任務看板已建立（如使用）
- [ ] 外部服務的回傳值有 fixture 保存

# x-bookmark-V1 Context Pack

> 更新時間：2026-04-13
> 負責人：Supervisor

---

## 當前 Sprint：Sprint 1

**Sprint 目標**：Phase 0 — 專案骨架建立 + 核心資產搬運

**焦點**：
- 完成 V1 目錄骨架與 v3.1 協作設施（CARD-V1-001 → 已由 v3.1 CARD-005 執行）
- 搬運 src/tests/docs/data 核心資產（CARD-V1-002）
- 驗證環境可運行：`python -m py_compile src/*.py`、`pytest 130/130`

---

## 待辦卡片（Backlog）

| 卡片 | 角色 | 目標 |
|------|------|------|
| CARD-V1-002 | InfraBuilder | 從 x-bookmark 搬運全部核心資產（src/tests/docs/data） |
| CARD-V1-003 | InfraBuilder + IntegrationTester | 補充 logging 機制 + GUI 冒煙測試 |

---

## 技術決策備忘

- GUI 框架維持 tkinter（不換），保留虛擬捲動補丁
- bookmarks.db 複製為 V1 獨立副本（不共用原版）
- 測試基線：130/130（不可降）
- Phase 1 再補 logging；logs/ 目前為空是正常的

---

## 重要路徑

| 資源 | 路徑 |
|------|------|
| 原版 x-bookmark | `../x-bookmark/` |
| V1 專案 | `./` |
| v3.1 協作系統 | `../協作功能開發-V/協作功能開發-v3.1/` |
| Sprint 計劃 | `knowledge/x-bookmark-V1-plan.md` |
| 承接包 | `knowledge/x-bookmark-handoff.md` |

# Skill: verify-delivery（Supervisor 驗收）

**核心原則：看檔案，不看嘴砲。**

## 步驟
1. 讀卡片 `[DONE]` 行列出的交付物路徑
2. 對每一條驗收條件逐一比對：
   - 檔案存在？`ls -la <path>`
   - 檔案 mtime 晚於卡片 `created` 時間？（代表這次真的有動）
   - 內容符合條件？（行數、段落、API 回傳...）
3. 全 pass → `/close-card` → 搬到 Done → 歸檔 `archive/CARD-XXX.md`
4. 有一條 fail → 在卡片 `Review 回饋` 區塊寫：
   ```
   [REJECT] HH:MM
   - 驗收條件 2 失敗：roles/auditor.md 行數 87，超過 80
   - 請修正後重新 [DONE]
   ```
   移卡回 **Todo**（或留 Review 等 Executor 修），寫 `shared/.pending_executor` 通知。

## 退回 2 次還不過
停手，告訴人類：
> CARD-XXX 已退回 2 次仍未通過驗收，需要你介入決策。

不要再退第 3 次，那代表需求或角色能力有落差，要人類判斷。

## 檔案 mtime 檢查快捷
```bash
stat -f "%Sm" -t "%Y-%m-%d %H:%M" <file>
```
與卡片 `created:` 比。若更早 → 這個檔案不是這張卡做的，驗收不算數。

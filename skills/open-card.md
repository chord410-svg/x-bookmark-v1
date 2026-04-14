# Skill: open-card（Supervisor 開卡）

## 何時用
人類下需求，或 Supervisor 自己發現要做的事時。

## 步驟
1. 決定 `role`：看卡片本質屬於哪個角色（參考 `roles/*.md` 第一行職責）
2. 產生 `CARD-ID`：掃 `cards/` + `archive/` 找最大編號 +1
3. 複製 `cards/_template.md` → `cards/CARD-XXX.md`，填入 frontmatter 與目標、驗收條件
4. 在 `kanban.md` 的 **Todo** 欄追加一行：`- CARD-XXX [role] 摘要`
5. 寫 `shared/.pending_executor`（見 `skills/dispatch-executor.md`）

## 驗收條件要寫得夠硬
差的：「優化 auditor.md」  
好的：「- [ ] roles/auditor.md 行數 ≤ 80；- [ ] 新增『跨角色診斷』段落；- [ ] 檔案 mtime 晚於本卡 created 時間」

**沒寫驗收條件 = 這張卡不能開**。Supervisor 驗收時就是逐條對驗收條件。

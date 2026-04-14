# Skill: close-card（Supervisor 關卡）

## 通過（pass）
1. `kanban.md` 的 Review 欄移除該卡
2. `kanban.md` 的 Done 欄頂端加入（Done 最多保留 10 張，超過搬 archive/）
3. `mv cards/CARD-XXX.md archive/CARD-XXX.md`
4. 在卡片末尾追加 `[PASS] HH:MM`
5. 更新 `shared/status.json`（若存在）

## 未通過（reject）
見 `skills/verify-delivery.md` 的 reject 流程。

## Done 欄滿 10 張時
把最舊的一張從 Done 欄刪除（卡片本身已在 archive/，只是看板列表瘦身）。

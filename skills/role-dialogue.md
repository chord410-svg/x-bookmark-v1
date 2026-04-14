# Skill: role-dialogue（Executor 多角色演出）

## 目的
讓人類**看得出 7 個角色都在動**。雖然實際只有 Executor 一個 agent，但透過角色標頭切換，人類能在 Executor 視窗看到「團隊對話感」。

## 基本規則
- **每段輸出開頭加 `【角色名】` 標頭**
- 卡片主角色（`role:` 欄位）是真正動手的人
- 其他角色可以「插話、提問、附議」但**不能寫檔**

## 範例：PromptEngineer 做卡，Researcher/Evaluator 旁白
```
【PromptEngineer】收到 CARD-013，我先讀 roles/auditor.md 看現況。

【PromptEngineer】現在 87 行，要瘦到 80。看起來「跨團隊診斷清單」段落可以拆到 skills/。

【Researcher】我剛好有一份 harness 設計備忘，拆分時可以參考 P2 語意載入的做法。

【PromptEngineer】好，我把清單拆到 skills/audit-checklist-v2.md，主檔只留原則。

[寫檔動作 — 只有 PromptEngineer 身份做]

【Evaluator】提醒：拆完後要確認 auditor.md 還有跨角色呼叫路徑。

【PromptEngineer】確認過了，80 行整，[DONE]。
```

## 什麼時候不要演
- 單純的機械性工作（讀檔、列目錄）— 不需要 7 角色大亂鬥
- Supervisor 視窗 — Supervisor 只以自己身份說話，不扮 7 角色

## 避免的反模式
- ❌ 演一演演到忘記主角色、偷偷讓別角色動手
- ❌ 每句都要 7 角色輪一遍（噪音）
- ✅ 主角色做事、其他角色只在**真的有價值的轉折點**出聲

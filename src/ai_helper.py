"""X 書籤工具 — AI 摘要/分類引擎（階段 3，使用 Claude Sonnet）"""
from __future__ import annotations

import json
import re
import subprocess
from typing import Dict, List

from src.logger import get_logger
from src.constants import (
    AI_BATCH_SIZE,
    AI_MAX_INPUT_LENGTH,
    AI_MAX_TAGS,
    AI_MODEL,
    AI_SUMMARY_MAX_LENGTH,
    AI_TIMEOUT_BATCH,
    AI_TIMEOUT_SINGLE,
)


def summarize_and_classify(full_text: str, author: str, linked_content: str = "") -> Dict:
    """
    用 Claude Sonnet 產生摘要和標籤。
    輸入包含推文全文 + 外部文章（如有）。
    回傳 {"summary": "...", "tags": ["...", "..."]}
    """
    # 組裝輸入：推文 + 外部文章
    input_text = full_text
    # 過濾掉標記值，只附加真正有內容的外部文章
    if linked_content and linked_content != "[no_external_content]":
        input_text += f"\n\n--- 連結文章 ---\n{linked_content}"
    input_text = input_text[:AI_MAX_INPUT_LENGTH]

    prompt = (
        f"請用繁體中文，針對以下推文產生摘要和分類標籤。\n"
        f"作者：@{author}\n"
        f"內容：{input_text}\n\n"
        f"請回傳純 JSON（不要 markdown code block）：\n"
        f'{{"summary": "一句話摘要（30字以內）", "tags": ["標籤1", "標籤2", ...]}}\n'
        f"標籤規則：\n"
        f"- 最少 1 個、最多 5 個標籤\n"
        f"- 標籤必須具體反映內容主題，不要用太籠統的分類\n"
        f"- 優先使用描述性主題詞，例如：程式設計、機器學習、深度學習、前端開發、後端開發、"
        f"資料科學、自然語言處理、電腦視覺、產品設計、UX設計、創業、投資理財、"
        f"行銷策略、職涯發展、開源專案、雲端服務、資訊安全、區塊鏈、"
        f"科學新知、醫療健康、教育學習、心理學、哲學思考、政治時事、"
        f"社會議題、環境永續、生活風格、美食旅遊、閱讀書評、寫作技巧 等\n"
        f"- 以上僅為範例，請根據內容自由選擇最貼切的標籤，不限於此清單\n"
        f"- 用簡短的中文或英文詞彙\n"
        f"只回傳 JSON，不要任何其他文字。"
    )

    try:
        result = subprocess.run(
            ["claude", "-p", "--model", AI_MODEL],
            input=prompt,
            capture_output=True, text=True, timeout=AI_TIMEOUT_SINGLE,
        )
        if result.returncode != 0:
            return _fallback(full_text)

        data = _parse_json_response(result.stdout)
        if data is None:
            return _fallback(full_text)

        summary = str(data.get("summary", ""))[:AI_SUMMARY_MAX_LENGTH]
        tags = data.get("tags", [])
        if not isinstance(tags, list):
            tags = []
        tags = [str(t).strip() for t in tags if t][:AI_MAX_TAGS]
        return {"summary": summary, "tags": tags}

    except (subprocess.TimeoutExpired, FileNotFoundError, Exception):
        return _fallback(full_text)


def batch_summarize(tweets: List[Dict]) -> List[Dict]:
    """批次摘要。每批最多 AI_BATCH_SIZE 筆。失敗時逐筆重試。"""
    get_logger(__name__).info("batch_summarize 開始，共 %d 筆", len(tweets))
    if not tweets:
        return []

    results = []
    for i in range(0, len(tweets), AI_BATCH_SIZE):
        batch = tweets[i:i + AI_BATCH_SIZE]
        batch_results = _batch_call(batch)
        if batch_results and len(batch_results) == len(batch):
            results.extend(batch_results)
        else:
            # 批次失敗，逐筆處理
            for t in batch:
                r = summarize_and_classify(
                    t.get("full_text", ""),
                    t.get("author_handle", ""),
                    t.get("linked_content", ""),
                )
                results.append(r)
    return results


def _batch_call(tweets: List[Dict]) -> List[Dict]:
    """一次送多筆推文做摘要+分類"""
    entries = []
    for idx, t in enumerate(tweets):
        text = t.get("full_text", "")[:300]
        linked = t.get("linked_content", "")
        # 過濾掉標記值
        if linked == "[no_external_content]":
            linked = ""
        linked = linked[:500]
        author = t.get("author_handle", "")
        entry = f"[{idx+1}] @{author}: {text}"
        if linked:
            entry += f"\n  [連結文章摘要]: {linked}"
        entries.append(entry)

    numbered = "\n".join(entries)
    prompt = (
        f"請用繁體中文，針對以下 {len(tweets)} 則推文各產生摘要和分類標籤。\n\n"
        f"{numbered}\n\n"
        f"請回傳純 JSON 陣列（不要 markdown code block），格式：\n"
        f'[{{"summary": "一句話摘要（30字以內）", "tags": ["標籤1", "標籤2", ...]}}, ...]\n'
        f"標籤規則：\n"
        f"- 每則最少 1 個、最多 5 個標籤\n"
        f"- 標籤必須具體反映內容主題，不要用太籠統的分類\n"
        f"- 優先使用描述性主題詞，例如：程式設計、機器學習、深度學習、前端開發、後端開發、"
        f"資料科學、自然語言處理、電腦視覺、產品設計、UX設計、創業、投資理財、"
        f"行銷策略、職涯發展、開源專案、雲端服務、資訊安全、區塊鏈、"
        f"科學新知、醫療健康、教育學習、心理學、哲學思考、政治時事、"
        f"社會議題、環境永續、生活風格、美食旅遊、閱讀書評、寫作技巧 等\n"
        f"- 以上僅為範例，請根據內容自由選擇最貼切的標籤，不限於此清單\n"
        f"- 用簡短的中文或英文詞彙\n"
        f"只回傳 JSON 陣列，不要任何其他文字。必須回傳 {len(tweets)} 個結果。"
    )

    try:
        result = subprocess.run(
            ["claude", "-p", "--model", AI_MODEL],
            input=prompt,
            capture_output=True, text=True, timeout=AI_TIMEOUT_BATCH,
        )
        if result.returncode != 0:
            return None

        data = _parse_json_response(result.stdout)
        if not isinstance(data, list) or len(data) != len(tweets):
            return None

        cleaned = []
        for item in data:
            summary = str(item.get("summary", ""))[:AI_SUMMARY_MAX_LENGTH]
            tags = item.get("tags", [])
            if not isinstance(tags, list):
                tags = []
            tags = [str(t).strip() for t in tags if t][:AI_MAX_TAGS]
            cleaned.append({"summary": summary, "tags": tags})
        return cleaned

    except Exception:
        return None


def _parse_json_response(raw: str):
    """解析 Claude 回應的 JSON，處理各種異常格式"""
    raw = raw.strip()

    # 去除 markdown code block
    if raw.startswith("```"):
        lines = raw.split("\n")
        lines = [l for l in lines if not l.startswith("```")]
        raw = "\n".join(lines).strip()

    # 嘗試直接解析
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        pass

    # 嘗試修正尾逗號
    try:
        cleaned = re.sub(r',\s*([}\]])', r'\1', raw)
        return json.loads(cleaned)
    except json.JSONDecodeError:
        pass

    # 嘗試找第一個 { 或 [
    for start_char, end_char in [('{', '}'), ('[', ']')]:
        start = raw.find(start_char)
        end = raw.rfind(end_char)
        if start != -1 and end != -1 and end > start:
            try:
                return json.loads(raw[start:end + 1])
            except json.JSONDecodeError:
                pass

    return None


def _fallback(full_text: str) -> Dict:
    """Claude CLI 不可用時的 fallback"""
    summary = full_text[:80].replace("\n", " ").strip()
    if len(full_text) > 80:
        summary += "..."
    return {"summary": summary, "tags": []}

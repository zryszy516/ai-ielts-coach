import json
import re
from typing import Any, Optional

from sqlalchemy.orm import Session

from app.models.entities import LearningLog, User
from app.services.coach import module_label
from app.services.llm import safe_chat_completion


MODULE_ALIASES = {
    "听力": "Listening",
    "listening": "Listening",
    "阅读": "Reading",
    "reading": "Reading",
    "写作": "Writing",
    "作文": "Writing",
    "writing": "Writing",
    "口语": "Speaking",
    "speaking": "Speaking",
    "词汇": "Vocabulary",
    "单词": "Vocabulary",
    "vocabulary": "Vocabulary",
}


def infer_module(text: str) -> str:
    lower = text.lower()
    for key, value in MODULE_ALIASES.items():
        if key in lower:
            return value
    return "Writing"


def infer_minutes(text: str) -> Optional[int]:
    match = re.search(r"(\d{1,3})\s*(分钟|min|mins|minute)", text, re.IGNORECASE)
    return int(match.group(1)) if match else None


def fallback_extract(note: str) -> dict[str, Any]:
    module = infer_module(note)
    return {
        "title": f"{module_label(module)}学习记录",
        "module": module,
        "actual_minutes": infer_minutes(note),
        "accuracy": None,
        "quality_score": None,
        "error_tags": "",
        "reflection": note,
        "issues": "",
        "raw_note": note,
        "ai_feedback": "已根据你的口述生成学习记录。后续可以补充正确率、错因标签或具体复盘。",
        "source": "coach_extracted",
    }


def _coerce_log_payload(data: dict[str, Any], note: str) -> dict[str, Any]:
    fallback = fallback_extract(note)
    merged = {**fallback, **{key: value for key, value in data.items() if value is not None}}
    merged["module"] = MODULE_ALIASES.get(str(merged.get("module", "")).lower(), merged.get("module") or fallback["module"])
    for key in ["title", "module", "error_tags", "reflection", "issues", "ai_feedback"]:
        value = merged.get(key)
        if isinstance(value, list):
            merged[key] = ",".join(str(item) for item in value if item)
        elif value is None:
            merged[key] = ""
        else:
            merged[key] = str(value)
    merged["raw_note"] = note
    merged["source"] = "coach_extracted"
    return merged


def extract_learning_log(note: str, user: User) -> dict[str, Any]:
    fallback = fallback_extract(note)
    prompt = (
        "你是 IELTS 学习记录整理器。请从用户口述中提取一条学习记录，只返回 JSON，不要解释。\n"
        "字段：title, module, actual_minutes, accuracy, quality_score, error_tags, reflection, issues, ai_feedback。\n"
        "module 只能是 Listening/Reading/Writing/Speaking/Vocabulary。没提到的字段用 null 或空字符串。\n"
        "ai_feedback 用一句中文给出下一步建议。\n\n"
        f"用户目标分：{user.target_score}，薄弱模块：{user.weak_modules}\n"
        f"用户口述：{note}"
    )
    raw = safe_chat_completion(
        [{"role": "user", "content": prompt}],
        fallback=json.dumps(fallback, ensure_ascii=False),
        max_tokens=520,
    )
    try:
        data = json.loads(raw.strip().strip("`").replace("json\n", "", 1))
        if not isinstance(data, dict):
            return fallback
        return _coerce_log_payload(data, note)
    except json.JSONDecodeError:
        return fallback


def create_learning_log(db: Session, user: User, payload: dict[str, Any]) -> LearningLog:
    log = LearningLog(user_id=user.id, **payload)
    db.add(log)
    db.commit()
    db.refresh(log)
    return log

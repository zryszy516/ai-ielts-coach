import json
import re
from datetime import date, datetime
from typing import Any, Optional

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models.entities import User, VocabularyItem, VocabularyLog
from app.services.llm import safe_chat_completion


SUGGESTED_REPLACEMENTS = ["coherent", "substantial", "allocate", "undermine", "feasible", "notion", "whereas"]


def extract_word_count(text: str) -> Optional[int]:
    patterns = [
        r"(\d+)\s*(?:个)?(?:单词|词汇|词)",
        r"(?:背了|记了|复习了)\s*(\d+)",
    ]
    for pattern in patterns:
        match = re.search(pattern, text)
        if match:
            return int(match.group(1))
    return None


def extract_english_words(text: str) -> list[str]:
    words = re.findall(r"\b[a-zA-Z][a-zA-Z-]{1,}\b", text)
    ignored = {"ielts", "ai", "part", "task", "today"}
    clean: list[str] = []
    for word in words:
        lower = word.lower()
        if lower not in ignored and lower not in clean:
            clean.append(lower)
    return clean


def _json_from_text(text: str) -> dict[str, Any]:
    start = text.find("{")
    end = text.rfind("}")
    if start == -1 or end == -1 or end <= start:
        return {}
    try:
        parsed = json.loads(text[start : end + 1])
        return parsed if isinstance(parsed, dict) else {}
    except json.JSONDecodeError:
        return {}


def generate_word_card(word: str) -> dict[str, str]:
    messages = [
        {
            "role": "system",
            "content": "你是雅思词汇助手。只返回 JSON：{\"meaning\":\"中文释义和常见用法\", \"example\":\"适合 IELTS 的英文例句\"}。",
        },
        {"role": "user", "content": f"为单词 {word} 生成简洁释义和例句。"},
    ]
    raw = safe_chat_completion(
        messages,
        fallback=f'{{"meaning":"{word}：待补充释义，可先按原文语境记忆。","example":"I will review the word {word} in context."}}',
        max_tokens=180,
    )
    data = _json_from_text(raw)
    return {
        "meaning": str(data.get("meaning") or f"{word}：待补充释义，可先按原文语境记忆。")[:500],
        "example": str(data.get("example") or f"I will review the word {word} in context.")[:500],
    }


def add_vocabulary_count(db: Session, user: User, count: int, note: str = "", log_date: Optional[date] = None) -> VocabularyLog:
    target_date = log_date or date.today()
    log = (
        db.query(VocabularyLog)
        .filter(VocabularyLog.user_id == user.id, VocabularyLog.log_date == target_date)
        .order_by(VocabularyLog.id.desc())
        .first()
    )
    if log:
        log.word_count += count
        if note:
            log.note = f"{log.note}\n{note}".strip()
    else:
        log = VocabularyLog(user_id=user.id, word_count=count, note=note, log_date=target_date)
        db.add(log)
    db.commit()
    db.refresh(log)
    return log


def add_difficult_word(
    db: Session,
    user: User,
    word: str,
    source_note: str = "",
    meaning: str = "",
    example: str = "",
) -> VocabularyItem:
    normalized = word.strip().lower()
    existing = (
        db.query(VocabularyItem)
        .filter(VocabularyItem.user_id == user.id, func.lower(VocabularyItem.word) == normalized)
        .order_by(VocabularyItem.id.desc())
        .first()
    )
    card = {"meaning": meaning, "example": example}
    if not card["meaning"] or not card["example"]:
        generated = generate_word_card(normalized)
        card["meaning"] = card["meaning"] or generated["meaning"]
        card["example"] = card["example"] or generated["example"]

    if existing:
        existing.status = "active"
        existing.meaning = card["meaning"]
        existing.example = card["example"]
        existing.source_note = source_note or existing.source_note
        existing.mastered_at = None
        item = existing
    else:
        item = VocabularyItem(
            user_id=user.id,
            word=normalized,
            meaning=card["meaning"],
            example=card["example"],
            status="active",
            source_note=source_note,
        )
        db.add(item)
    db.commit()
    db.refresh(item)
    return item


def choose_replacement_word(db: Session, user: User, excluded: str) -> str:
    active = {
        item.word.lower()
        for item in db.query(VocabularyItem).filter(VocabularyItem.user_id == user.id, VocabularyItem.status == "active").all()
    }
    for word in SUGGESTED_REPLACEMENTS:
        if word != excluded.lower() and word not in active:
            return word
    return "nuance"


def mark_word_mastered(db: Session, user: User, word: str, replacement_word: Optional[str] = None) -> tuple[Optional[VocabularyItem], Optional[VocabularyItem]]:
    normalized = word.strip().lower()
    item = (
        db.query(VocabularyItem)
        .filter(VocabularyItem.user_id == user.id, func.lower(VocabularyItem.word) == normalized)
        .order_by(VocabularyItem.id.desc())
        .first()
    )
    if not item:
        return None, None
    item.status = "mastered"
    item.mastered_at = datetime.now()
    db.commit()
    db.refresh(item)

    replacement = replacement_word or choose_replacement_word(db, user, normalized)
    new_item = add_difficult_word(db, user, replacement, source_note=f"替换已背熟单词 {item.word}")
    return item, new_item


def get_vocabulary_overview(db: Session, user: User) -> dict[str, Any]:
    total_words = (
        db.query(func.coalesce(func.sum(VocabularyLog.word_count), 0))
        .filter(VocabularyLog.user_id == user.id)
        .scalar()
        or 0
    )
    daily_logs = (
        db.query(VocabularyLog)
        .filter(VocabularyLog.user_id == user.id)
        .order_by(VocabularyLog.log_date.desc(), VocabularyLog.id.desc())
        .limit(14)
        .all()
    )
    active_items = (
        db.query(VocabularyItem)
        .filter(VocabularyItem.user_id == user.id, VocabularyItem.status == "active")
        .order_by(VocabularyItem.created_at.desc(), VocabularyItem.id.desc())
        .limit(5)
        .all()
    )
    return {"total_words": int(total_words), "daily_logs": daily_logs, "active_items": active_items}

from datetime import datetime, timedelta
from typing import Any

from sqlalchemy.orm import Session

from app.models.entities import LearningLog, User, VocabularyLog, WritingCorrection
from app.services.writing import count_words


MODULE_SCORE_FIELDS = {
    "Listening": "listening_score",
    "Reading": "reading_score",
    "Writing": "writing_score",
    "Speaking": "speaking_score",
}


def _round_half(value: float) -> float:
    return max(0, min(9, round(value * 2) / 2))


def _score_delta(current: float, evidence_score: float) -> float:
    if evidence_score >= current + 0.4:
        return 0.5
    if evidence_score <= current - 0.6:
        return -0.5
    return 0.0


def assess_user_progress(db: Session, user: User) -> dict[str, Any]:
    since = datetime.now() - timedelta(days=30)
    suggestions = []

    writing_records = (
        db.query(WritingCorrection)
        .filter(WritingCorrection.user_id == user.id, WritingCorrection.created_at >= since)
        .order_by(WritingCorrection.created_at.desc())
        .limit(5)
        .all()
    )
    writing_scores = [record.estimated_band for record in writing_records if record.estimated_band is not None]
    if len(writing_scores) >= 2:
        avg = sum(writing_scores) / len(writing_scores)
        word_ok = 0
        for record in writing_records:
            min_words = 150 if record.task_type == "Task 1" else 250
            if count_words(record.essay) >= min_words:
                word_ok += 1
        word_rate = word_ok / len(writing_records)
        evidence_score = avg + (0.2 if word_rate >= 0.6 else -0.2)
        delta = _score_delta(user.writing_score, evidence_score)
        suggestions.append(
            {
                "module": "Writing",
                "label": "写作",
                "current_score": user.writing_score,
                "suggested_score": _round_half(user.writing_score + delta),
                "should_update": delta != 0,
                "confidence": "medium" if len(writing_scores) < 3 else "high",
                "evidence": f"近 30 天 {len(writing_records)} 篇批改，平均预估分 {avg:.1f}，字数达标 {word_ok}/{len(writing_records)}。",
                "reason": "写作画像建议基于最近批改分、字数达标情况和任务完成质量，不由单篇作文直接决定。",
            }
        )

    logs = (
        db.query(LearningLog)
        .filter(LearningLog.user_id == user.id, LearningLog.created_at >= since)
        .order_by(LearningLog.created_at.desc())
        .all()
    )
    for module, field in MODULE_SCORE_FIELDS.items():
        if module == "Writing" and any(item["module"] == "Writing" for item in suggestions):
            continue
        module_logs = [log for log in logs if log.module == module]
        scored_logs = [log for log in module_logs if log.accuracy is not None or log.quality_score is not None]
        if len(scored_logs) < 3:
            continue
        current = float(getattr(user, field))
        if module in {"Listening", "Reading"}:
            accuracies = [log.accuracy for log in scored_logs if log.accuracy is not None]
            if len(accuracies) < 3:
                continue
            avg_accuracy = sum(accuracies) / len(accuracies)
            evidence_score = 5.0 + (avg_accuracy - 60) / 10
            evidence = f"近 30 天 {len(accuracies)} 次{module}记录，平均正确率 {avg_accuracy:.1f}%。"
        else:
            qualities = [log.quality_score for log in scored_logs if log.quality_score is not None]
            if len(qualities) < 3:
                continue
            avg_quality = sum(qualities) / len(qualities)
            evidence_score = 4.0 + avg_quality / 2
            evidence = f"近 30 天 {len(qualities)} 次{module}记录，平均质量评分 {avg_quality:.1f}/10。"
        delta = _score_delta(current, evidence_score)
        suggestions.append(
            {
                "module": module,
                "label": {"Listening": "听力", "Reading": "阅读", "Speaking": "口语"}[module],
                "current_score": current,
                "suggested_score": _round_half(current + delta),
                "should_update": delta != 0,
                "confidence": "medium",
                "evidence": evidence,
                "reason": "建议基于多次记录的平均表现；记录不足或波动较大时不建议更新画像。",
            }
        )

    vocab_logs = db.query(VocabularyLog).filter(VocabularyLog.user_id == user.id, VocabularyLog.created_at >= since).all()
    total_words = sum(log.word_count for log in vocab_logs)
    if total_words:
        suggestions.append(
            {
                "module": "Vocabulary",
                "label": "词汇",
                "current_score": None,
                "suggested_score": None,
                "should_update": False,
                "confidence": "low",
                "evidence": f"近 30 天累计记录背词 {total_words} 个。",
                "reason": "词汇量会支持阅读和写作，但目前不直接折算成雅思单项分；建议继续观察错因和写作词汇评价变化。",
            }
        )

    return {"suggestions": suggestions}


def apply_progress_suggestions(db: Session, user: User, modules: list[str]) -> User:
    assessment = assess_user_progress(db, user)
    by_module = {item["module"]: item for item in assessment["suggestions"]}
    applied = False
    for module in modules:
        if module not in MODULE_SCORE_FIELDS:
            continue
        suggestion = by_module.get(module)
        if suggestion and suggestion.get("should_update") and suggestion.get("suggested_score") is not None:
            setattr(user, MODULE_SCORE_FIELDS[module], suggestion["suggested_score"])
            applied = True
    if applied:
        user.current_score = _round_half(
            (user.listening_score + user.reading_score + user.writing_score + user.speaking_score) / 4
        )
        db.commit()
        db.refresh(user)
    return user

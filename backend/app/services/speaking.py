import re
from datetime import datetime
from typing import Optional

from sqlalchemy.orm import Session

from app.models.entities import LearningLog, SpeakingPracticeSession, SpeakingQuestion, User
from app.services.llm import safe_chat_completion


PART_PATTERN = re.compile(r"\bpart\s*([123])\b|第\s*([一二三123])\s*部分", re.IGNORECASE)


def _normalize_part(value: str) -> str:
    match = PART_PATTERN.search(value)
    if not match:
        return "Part 2"
    raw = next((item for item in match.groups() if item), "2")
    mapping = {"一": "1", "二": "2", "三": "3"}
    return f"Part {mapping.get(raw, raw)}"


def _clean_line(line: str) -> str:
    return re.sub(r"^[\s\-*•\d.)、]+", "", line).strip()


def _title_from_prompt(prompt: str) -> str:
    title = re.sub(r"\s+", " ", prompt).strip()
    return title[:120] or "口语题目"


def _infer_topic(text: str, fallback: str = "未分类") -> str:
    topic_match = re.search(r"(?:topic|话题)\s*[:：]\s*(.+)", text, flags=re.IGNORECASE)
    if topic_match:
        return topic_match.group(1).strip()[:80]
    words = re.findall(r"\b[a-zA-Z]{4,}\b", text)
    return " ".join(words[:3])[:80] or fallback


def _question_exists(db: Session, user: User, prompt: str) -> bool:
    normalized = re.sub(r"\s+", " ", prompt).strip().lower()
    existing = db.query(SpeakingQuestion).filter(SpeakingQuestion.user_id == user.id).all()
    for question in existing:
        if re.sub(r"\s+", " ", question.prompt).strip().lower() == normalized:
            return True
    return False


def slice_speaking_questions(content: str, source_title: str) -> list[dict[str, str]]:
    lines = [line.rstrip() for line in content.replace("\r\n", "\n").split("\n")]
    questions: list[dict[str, str]] = []
    current_part = "Part 2"
    current_topic = "未分类"
    index = 0

    while index < len(lines):
        raw = lines[index].strip()
        clean = _clean_line(raw)
        if not clean:
            index += 1
            continue
        if PART_PATTERN.search(clean):
            current_part = _normalize_part(clean)
            index += 1
            continue
        if re.match(r"^(topic|话题)\s*[:：]", clean, flags=re.IGNORECASE):
            current_topic = _infer_topic(clean)
            index += 1
            continue

        if clean.lower().startswith("describe "):
            prompt = clean
            cue_points = []
            cursor = index + 1
            while cursor < len(lines):
                next_clean = _clean_line(lines[cursor])
                if not next_clean:
                    cursor += 1
                    continue
                lower = next_clean.lower()
                if lower.startswith("describe ") or PART_PATTERN.search(next_clean):
                    break
                if lower.startswith("you should say"):
                    cursor += 1
                    continue
                cue_points.append(next_clean)
                cursor += 1
            full_text = "\n".join([prompt, *cue_points])
            questions.append(
                {
                    "part": "Part 2",
                    "topic": _infer_topic(full_text, current_topic),
                    "title": _title_from_prompt(prompt),
                    "prompt": prompt,
                    "cue_points": "\n".join(cue_points),
                    "source_title": source_title,
                }
            )
            index = cursor
            continue

        if clean.endswith("?") or clean.startswith(("Do you", "Have you", "What ", "When ", "Where ", "Why ", "How ")):
            questions.append(
                {
                    "part": current_part if current_part in {"Part 1", "Part 3"} else "Part 1",
                    "topic": current_topic,
                    "title": _title_from_prompt(clean),
                    "prompt": clean,
                    "cue_points": "",
                    "source_title": source_title,
                }
            )
        index += 1

    return questions


def import_speaking_questions(db: Session, user: User, source_title: str, content: str) -> list[SpeakingQuestion]:
    payloads = slice_speaking_questions(content, source_title)
    created = []
    for payload in payloads:
        if _question_exists(db, user, payload["prompt"]):
            continue
        question = SpeakingQuestion(user_id=user.id, **payload)
        db.add(question)
        created.append(question)
    db.commit()
    for question in created:
        db.refresh(question)
    return created


def recommend_speaking_question(db: Session, user: User, part: Optional[str] = "Part 2") -> Optional[SpeakingQuestion]:
    query = db.query(SpeakingQuestion).filter(SpeakingQuestion.user_id == user.id)
    if part:
        query = query.filter(SpeakingQuestion.part == part)
    return (
        query.order_by(
            SpeakingQuestion.practice_count.asc(),
            SpeakingQuestion.last_practiced_at.asc().nullsfirst(),
            SpeakingQuestion.created_at.desc(),
        )
        .first()
    )


def _fallback_feedback(question: SpeakingQuestion, transcript: str, duration_seconds: int) -> str:
    word_count = len(re.findall(r"\b[a-zA-Z']+\b", transcript))
    duration_text = f"{duration_seconds} 秒" if duration_seconds else "未记录时长"
    return (
        f"本次口语训练已保存。题目：{question.prompt}\n"
        f"时长：{duration_text}；转写词数：{word_count}。\n\n"
        "内容反馈：先确认你是否覆盖了题目要求，再补充一个具体例子。"
        "如果答案少于 90 秒，下一次优先练习展开细节；如果超过 2 分钟，下一次优先练习结尾收束。\n\n"
        "下一次训练：同一道题重练 90 秒，只做一件事：每个观点后补一个具体细节。"
    )


def _issue_tags(transcript: str, duration_seconds: int) -> str:
    tags = []
    word_count = len(re.findall(r"\b[a-zA-Z']+\b", transcript))
    if duration_seconds and duration_seconds < 70:
        tags.append("回答过短")
    if word_count < 90:
        tags.append("展开不足")
    if len(set(re.findall(r"\b[a-zA-Z]{4,}\b", transcript.lower()))) < 25 and word_count > 80:
        tags.append("词汇重复")
    return ",".join(tags)


def create_speaking_session(
    db: Session,
    user: User,
    question: SpeakingQuestion,
    transcript: str,
    duration_seconds: int = 0,
    audio_url: str = "",
) -> SpeakingPracticeSession:
    fallback = _fallback_feedback(question, transcript, duration_seconds)
    prompt = (
        "你是 IELTS Speaking 教练。请根据公开雅思口语评分维度，对这次练习做结构化反馈。"
        "只基于转写文本评价内容、流利连贯、词汇和语法；如果没有专业发音评分模型，不要假装能准确评分发音。\n\n"
        f"题目：{question.prompt}\n提示点：{question.cue_points or '无'}\n"
        f"练习时长：{duration_seconds} 秒\n转写文本：\n{transcript}\n\n"
        "输出格式：\n本次表现：...\n主要问题：...\n可提升表达：...\n下一次训练：..."
    )
    feedback = safe_chat_completion(
        [
            {"role": "system", "content": "你给出具体、简洁、可执行的雅思口语训练反馈。"},
            {"role": "user", "content": prompt},
        ],
        fallback=fallback,
        max_tokens=650,
    )
    tags = _issue_tags(transcript, duration_seconds)
    next_drill = "同一道题重练 90 秒：每个观点后补一个具体例子，并用一句话收束。"
    session = SpeakingPracticeSession(
        user_id=user.id,
        question_id=question.id,
        audio_url=audio_url,
        transcript=transcript,
        duration_seconds=duration_seconds,
        feedback=feedback,
        pronunciation_note="当前版本只保存录音，不做专业发音评分；后续可接入 STT/语音评分模型。",
        issue_tags=tags,
        next_drill=next_drill,
    )
    question.practice_count += 1
    question.status = "practiced"
    question.last_practiced_at = datetime.now()
    db.add(session)
    db.add(
        LearningLog(
            user_id=user.id,
            title=f"口语训练：{question.title}",
            module="Speaking",
            actual_minutes=max(1, round(duration_seconds / 60)) if duration_seconds else None,
            error_tags=tags,
            reflection=next_drill,
            issues=feedback[:800],
            raw_note=transcript,
            ai_feedback=feedback,
            source="speaking_practice",
        )
    )
    db.commit()
    db.refresh(session)
    db.refresh(question)
    return session

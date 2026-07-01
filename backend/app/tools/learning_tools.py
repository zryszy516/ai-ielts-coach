import re
from datetime import datetime, timedelta
from typing import Optional

from sqlalchemy.orm import Session

from app.models.entities import CoachChatMessage, LearningLog, StudyRecord, StudyTask, User
from app.services.assessment import apply_progress_suggestions, assess_user_progress
from app.services.coach import _record_context, _task_context, _user_context, module_label
from app.services.learning_logs import MODULE_ALIASES, create_learning_log, extract_learning_log, infer_minutes
from app.services.materials import format_retrieved_context, search_material_chunks
from app.services.vocabulary import (
    add_difficult_word,
    add_vocabulary_count,
    extract_english_words,
    extract_word_count,
    get_vocabulary_overview,
    mark_word_mastered,
)
from app.services.writing import correct_writing
from app.tools.registry import ToolResult, register_tool


PROFILE_UPDATE_MODULES = {"Listening", "Reading", "Writing", "Speaking"}


def _format_score(value: Optional[float]) -> str:
    return "无" if value is None else f"{value:.1f}"


def _format_profile_assessment(assessment: dict) -> str:
    suggestions = assessment.get("suggestions", [])
    if not suggestions:
        return "能力评估建议：最近 30 天记录不足，暂时无法可靠判断水平变化。建议先积累 3 次以上带正确率/质量评分的学习记录，或 2 篇以上作文批改后再评估。"

    lines = ["能力评估建议："]
    pending_modules = []
    for item in suggestions:
        score_text = ""
        if item.get("current_score") is not None:
            score_text = f" 当前 {_format_score(item.get('current_score'))}"
            if item.get("suggested_score") is not None:
                score_text += f" -> 建议 {_format_score(item.get('suggested_score'))}"
        status = "建议更新" if item.get("should_update") else "仅观察"
        score_sentence = f"{score_text}。" if score_text else ""
        lines.append(
            f"- {item['label']}：{status}。{score_sentence}置信度：{item['confidence']}。"
            f"证据：{item['evidence']}原因：{item['reason']}"
        )
        if item.get("should_update") and item.get("module") in PROFILE_UPDATE_MODULES:
            pending_modules.append(item["module"])

    if pending_modules:
        lines.append(f"待确认更新模块：{','.join(pending_modules)}")
        lines.append("如果你同意，可以直接回复“好的”“可以”或“确认更新”，我会把这些建议写回用户画像。")
    else:
        lines.append("当前没有建议直接修改用户画像的单项分，先继续积累记录。")
    return "\n".join(lines)


def _extract_pending_profile_modules(content: str) -> list[str]:
    match = re.search(r"待确认更新模块[:：]\s*([A-Za-z,\s]+)", content)
    if not match:
        return []
    modules = [item.strip() for item in match.group(1).split(",") if item.strip()]
    return [module for module in modules if module in PROFILE_UPDATE_MODULES]


def _extract_writing_submission(message: str) -> tuple[str, str, str, str, list[str]]:
    task_type = "Task 2"
    if re.search(r"task\s*1|小作文", message, flags=re.IGNORECASE):
        task_type = "Task 1"
    image_match = re.search(r"\[写作图片附件\]\s*(\S+)", message)
    image_url = image_match.group(1).strip() if image_match else ""

    prompt_match = re.search(
        r"(?:作文题目|题目|prompt|question)\s*[:：]\s*(.+?)(?=\n\s*(?:我的作文|作文内容|作文|essay)\s*[:：]|$)",
        message,
        flags=re.IGNORECASE | re.DOTALL,
    )
    essay_match = re.search(
        r"(?:我的作文|作文内容|作文|essay)\s*[:：]\s*(.+)$",
        message,
        flags=re.IGNORECASE | re.DOTALL,
    )
    prompt = prompt_match.group(1).strip() if prompt_match else ""
    essay = essay_match.group(1).strip() if essay_match else ""

    missing = []
    if not prompt:
        missing.append("作文题目")
    if not essay:
        missing.append("作文正文")
    return task_type, prompt, essay, image_url, missing


@register_tool("get_user_profile")
def get_user_profile_tool(db: Session, user: User, message: str) -> ToolResult:
    return ToolResult(name="get_user_profile", content=_user_context(user))


@register_tool("get_recent_tasks")
def get_recent_tasks_tool(db: Session, user: User, message: str) -> ToolResult:
    tasks = db.query(StudyTask).filter(StudyTask.user_id == user.id).order_by(StudyTask.created_at).all()
    return ToolResult(name="get_recent_tasks", content=_task_context(tasks))


@register_tool("get_recent_records")
def get_recent_records_tool(db: Session, user: User, message: str) -> ToolResult:
    logs = db.query(LearningLog).filter(LearningLog.user_id == user.id).order_by(LearningLog.created_at).all()
    if logs:
        lines = []
        for log in logs[-8:]:
            minutes = "未记录" if log.actual_minutes is None else f"{log.actual_minutes} 分钟"
            accuracy = "未记录" if log.accuracy is None else f"{log.accuracy:.0f}%"
            lines.append(
                f"- {log.created_at.date().isoformat()} {module_label(log.module)}《{log.title}》："
                f"{minutes}，正确率 {accuracy}，错因：{log.error_tags or '未填写'}，复盘：{log.reflection or '未填写'}"
            )
        return ToolResult(name="get_recent_records", content="\n".join(lines))
    records = db.query(StudyRecord).filter(StudyRecord.user_id == user.id).order_by(StudyRecord.completed_at).all()
    return ToolResult(name="get_recent_records", content=_record_context(records))


@register_tool("search_materials")
def search_materials_tool(db: Session, user: User, message: str) -> ToolResult:
    weak_modules = [item.strip() for item in (user.weak_modules or "").split(",") if item.strip()]
    chunks = search_material_chunks(db, message, modules=weak_modules)
    return ToolResult(name="search_materials", content=format_retrieved_context(chunks))


@register_tool("analyze_progress")
def analyze_progress_tool(db: Session, user: User, message: str) -> ToolResult:
    since = datetime.now() - timedelta(days=30)
    logs = (
        db.query(LearningLog)
        .filter(LearningLog.user_id == user.id, LearningLog.created_at >= since)
        .order_by(LearningLog.created_at)
        .all()
    )
    if logs:
        minutes = sum(log.actual_minutes or 0 for log in logs)
        by_module: dict[str, int] = {}
        accuracy: dict[str, list[float]] = {}
        tags: dict[str, int] = {}
        for log in logs:
            by_module[log.module] = by_module.get(log.module, 0) + 1
            if log.accuracy is not None:
                accuracy.setdefault(log.module, []).append(log.accuracy)
            for tag in (log.error_tags or "").split(","):
                clean = tag.strip()
                if clean:
                    tags[clean] = tags.get(clean, 0) + 1
        module_lines = [f"{module_label(module)} {count} 次" for module, count in sorted(by_module.items())]
        accuracy_lines = [
            f"{module_label(module)} 平均正确率 {sum(values) / len(values):.1f}%"
            for module, values in sorted(accuracy.items())
        ]
        tag_lines = [f"{tag} {count} 次" for tag, count in sorted(tags.items(), key=lambda item: item[1], reverse=True)[:5]]
        content = (
            f"近 30 天自由学习记录 {len(logs)} 条，累计 {minutes} 分钟。\n"
            f"模块覆盖：{'；'.join(module_lines) or '暂无'}。\n"
            f"正确率：{'；'.join(accuracy_lines) or '暂无'}。\n"
            f"高频错因：{'；'.join(tag_lines) or '暂无'}。"
        )
        return ToolResult(name="analyze_progress", content=content)

    records = (
        db.query(StudyRecord)
        .filter(StudyRecord.user_id == user.id, StudyRecord.completed_at >= since)
        .order_by(StudyRecord.completed_at)
        .all()
    )
    if not records:
        return ToolResult(name="analyze_progress", content="近 30 天暂无完成记录，暂时无法做趋势归因。")

    minutes = sum(record.actual_minutes for record in records)
    by_module: dict[str, int] = {}
    accuracy: dict[str, list[float]] = {}
    tags: dict[str, int] = {}
    for record in records:
        by_module[record.module] = by_module.get(record.module, 0) + 1
        if record.accuracy is not None:
            accuracy.setdefault(record.module, []).append(record.accuracy)
        for tag in (record.error_tags or "").split(","):
            clean = tag.strip()
            if clean:
                tags[clean] = tags.get(clean, 0) + 1

    module_lines = [f"{module_label(module)} {count} 次" for module, count in sorted(by_module.items())]
    accuracy_lines = [
        f"{module_label(module)} 平均正确率 {sum(values) / len(values):.1f}%"
        for module, values in sorted(accuracy.items())
    ]
    tag_lines = [f"{tag} {count} 次" for tag, count in sorted(tags.items(), key=lambda item: item[1], reverse=True)[:5]]
    content = (
        f"近 30 天完成 {len(records)} 条记录，累计 {minutes} 分钟。\n"
        f"模块覆盖：{'；'.join(module_lines) or '暂无'}。\n"
        f"正确率：{'；'.join(accuracy_lines) or '暂无'}。\n"
        f"高频错因：{'；'.join(tag_lines) or '暂无'}。"
    )
    return ToolResult(name="analyze_progress", content=content)


@register_tool("assess_profile_progress")
def assess_profile_progress_tool(db: Session, user: User, message: str) -> ToolResult:
    assessment = assess_user_progress(db, user)
    return ToolResult(name="assess_profile_progress", content=_format_profile_assessment(assessment))


@register_tool("apply_profile_progress_suggestions")
def apply_profile_progress_suggestions_tool(db: Session, user: User, message: str) -> ToolResult:
    since = datetime.now() - timedelta(hours=24)
    recent_coach_messages = (
        db.query(CoachChatMessage)
        .filter(
            CoachChatMessage.user_id == user.id,
            CoachChatMessage.role == "coach",
            CoachChatMessage.created_at >= since,
        )
        .order_by(CoachChatMessage.created_at.desc(), CoachChatMessage.id.desc())
        .limit(6)
        .all()
    )
    modules: list[str] = []
    for chat_message in recent_coach_messages:
        modules = _extract_pending_profile_modules(chat_message.content)
        if modules:
            break
    if not modules:
        return ToolResult(
            name="apply_profile_progress_suggestions",
            content="没有找到最近 24 小时内待确认的能力评估建议。你可以先说“对我能力评估一下”。",
        )

    updated = apply_progress_suggestions(db, user, modules)
    labels = "、".join(module_label(module) for module in modules)
    return ToolResult(
        name="apply_profile_progress_suggestions",
        content=(
            f"已确认并更新用户画像：{labels}。"
            f"当前总分 {updated.current_score:.1f}；听力 {updated.listening_score:.1f}，阅读 {updated.reading_score:.1f}，"
            f"写作 {updated.writing_score:.1f}，口语 {updated.speaking_score:.1f}。"
        ),
    )


@register_tool("create_learning_log")
def create_learning_log_tool(db: Session, user: User, message: str) -> ToolResult:
    data = extract_learning_log(message, user)
    log = create_learning_log(db, user, data)
    content = (
        f"已创建学习记录 #{log.id}：{module_label(log.module)}《{log.title}》。"
        f"时长：{log.actual_minutes or '未记录'}；错因：{log.error_tags or '未填写'}；"
        f"反馈：{log.ai_feedback or '未生成'}"
    )
    return ToolResult(name="create_learning_log", content=content)


@register_tool("update_recent_learning_log")
def update_recent_learning_log_tool(db: Session, user: User, message: str) -> ToolResult:
    log = db.query(LearningLog).filter(LearningLog.user_id == user.id).order_by(LearningLog.created_at.desc()).first()
    if not log:
        return ToolResult(name="update_recent_learning_log", content="暂无可修改的学习记录。")

    minutes = infer_minutes(message)
    if minutes is not None:
        log.actual_minutes = minutes
    if "错因" in message or "加上" in message:
        fragment = message.split("错因", 1)[-1] if "错因" in message else message.split("加上", 1)[-1]
        clean = fragment.replace("。", "").replace("，", ",").strip(" :：")
        if clean:
            existing = [item.strip() for item in (log.error_tags or "").split(",") if item.strip()]
            for item in [part.strip() for part in clean.split(",") if part.strip()]:
                if item not in existing:
                    existing.append(item)
            log.error_tags = ",".join(existing)
    db.commit()
    db.refresh(log)
    return ToolResult(
        name="update_recent_learning_log",
        content=f"已更新最近学习记录 #{log.id}：时长 {log.actual_minutes or '未记录'}；错因 {log.error_tags or '未填写'}。",
    )


@register_tool("delete_learning_logs")
def delete_learning_logs_tool(db: Session, user: User, message: str) -> ToolResult:
    lower = message.lower()
    query = db.query(LearningLog).filter(LearningLog.user_id == user.id)

    if "最近" in message or "刚才" in message or "上一条" in message:
        log = query.order_by(LearningLog.created_at.desc()).first()
        if not log:
            return ToolResult(name="delete_learning_logs", content="暂无可删除的学习记录。")
        deleted = f"#{log.id}：{log.created_at.date().isoformat()} {module_label(log.module)}《{log.title}》"
        db.delete(log)
        db.commit()
        return ToolResult(name="delete_learning_logs", content=f"已删除最近一条学习记录：{deleted}。")

    if "今天" in message or "今日" in message:
        today = datetime.now().date()
        query = query.filter(
            LearningLog.created_at >= datetime.combine(today, datetime.min.time()),
            LearningLog.created_at <= datetime.combine(today, datetime.max.time()),
        )
    else:
        return ToolResult(name="delete_learning_logs", content="为避免误删，目前只支持删除今日记录或最近一条记录。")

    for alias, module in MODULE_ALIASES.items():
        if alias in lower:
            query = query.filter(LearningLog.module == module)
            break

    logs = query.all()
    count = len(logs)
    deleted_titles = [f"#{log.id} {module_label(log.module)}《{log.title}》" for log in logs[:5]]
    for log in logs:
        db.delete(log)
    db.commit()
    detail = f" 删除内容：{'；'.join(deleted_titles)}。" if deleted_titles else ""
    return ToolResult(name="delete_learning_logs", content=f"已删除 {count} 条学习记录。{detail}")


@register_tool("record_vocabulary_count")
def record_vocabulary_count_tool(db: Session, user: User, message: str) -> ToolResult:
    count = extract_word_count(message)
    if count is None:
        return ToolResult(name="record_vocabulary_count", content="未识别到背单词数量，请用户补充数量。")
    log = add_vocabulary_count(db, user, count, note=message)
    return ToolResult(
        name="record_vocabulary_count",
        content=f"已记录 {log.log_date.isoformat()} 背单词 {count} 个；当天累计 {log.word_count} 个。",
    )


@register_tool("add_vocabulary_item")
def add_vocabulary_item_tool(db: Session, user: User, message: str) -> ToolResult:
    words = extract_english_words(message)
    if not words:
        return ToolResult(name="add_vocabulary_item", content="未识别到英文单词，请用户直接提供要记录的单词。")
    item = add_difficult_word(db, user, words[0], source_note=message)
    return ToolResult(
        name="add_vocabulary_item",
        content=f"已加入生词卡 #{item.id}：{item.word}。释义：{item.meaning} 例句：{item.example}",
    )


@register_tool("master_vocabulary_item")
def master_vocabulary_item_tool(db: Session, user: User, message: str) -> ToolResult:
    words = extract_english_words(message)
    if not words:
        return ToolResult(name="master_vocabulary_item", content="未识别到要标记背熟的英文单词。")
    mastered_word = words[0]
    replacement = words[1] if len(words) > 1 else None
    mastered, new_item = mark_word_mastered(db, user, mastered_word, replacement)
    if not mastered:
        return ToolResult(name="master_vocabulary_item", content=f"没有找到 active 状态的单词 {mastered_word}。")
    return ToolResult(
        name="master_vocabulary_item",
        content=f"已将 {mastered.word} 标记为背熟，并用 {new_item.word if new_item else '新词'} 替换展示。",
    )


@register_tool("get_vocabulary_overview")
def get_vocabulary_overview_tool(db: Session, user: User, message: str) -> ToolResult:
    overview = get_vocabulary_overview(db, user)
    words = "；".join(f"{item.word}：{item.meaning}" for item in overview["active_items"]) or "暂无"
    return ToolResult(
        name="get_vocabulary_overview",
        content=f"累计背词 {overview['total_words']} 个。当前展示生词：{words}",
    )


@register_tool("correct_writing_from_chat")
def correct_writing_from_chat_tool(db: Session, user: User, message: str) -> ToolResult:
    task_type, prompt, essay, image_url, missing = _extract_writing_submission(message)
    if missing:
        return ToolResult(
            name="correct_writing_from_chat",
            content=f"缺少{'、'.join(missing)}，无法批改和保存。请按格式发送：题目：... 作文：...",
        )
    correction = correct_writing(db, user, task_type, prompt, essay, image_url=image_url)
    band = "未估分" if correction.estimated_band is None else f"{correction.estimated_band:.1f}"
    return ToolResult(
        name="correct_writing_from_chat",
        content=(
            f"已完成写作批改并保存为记录 #{correction.id}。"
            f"标签：{correction.task_category} / {correction.question_type}；题型：{correction.task_type}；预估分：{band}。"
            f"{' 已保存图片附件。' if correction.image_url else ''}\n"
            f"主要问题：{correction.issues or '未识别'}\n"
            f"提升建议：{correction.improvement_plan or '未生成'}"
        ),
    )

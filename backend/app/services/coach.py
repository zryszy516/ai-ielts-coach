from typing import List

from app.models.entities import StudyRecord, StudyTask, User
from app.services.llm import safe_chat_completion, stream_chat_completion
from app.services.prompt_loader import load_prompt


MODULE_LABELS = {
    "Listening": "听力",
    "Reading": "阅读",
    "Writing": "写作",
    "Speaking": "口语",
    "Vocabulary": "词汇",
    "听力": "听力",
    "阅读": "阅读",
    "写作": "写作",
    "口语": "口语",
    "词汇": "词汇",
}


def module_label(value: str) -> str:
    return MODULE_LABELS.get(value, value)


def module_list_label(value: str) -> str:
    return "、".join(module_label(item.strip()) for item in value.split(",") if item.strip())


def _user_context(user: User) -> str:
    return (
        f"昵称：{user.nickname}\n"
        f"目标总分：{user.target_score:.1f}；当前总分：{user.current_score:.1f}\n"
        f"单项分：听力 {user.listening_score:.1f}，阅读 {user.reading_score:.1f}，"
        f"写作 {user.writing_score:.1f}，口语 {user.speaking_score:.1f}\n"
        f"每日可学习时间：{user.daily_study_minutes} 分钟\n"
        f"考试日期：{user.exam_date or '未填写'}\n"
        f"薄弱模块：{module_list_label(user.weak_modules) or '未填写'}\n"
        f"学习偏好：{user.preferences or '未填写'}"
    )


def _record_context(records: List[StudyRecord], limit: int = 6) -> str:
    if not records:
        return "暂无学习记录。"
    lines = []
    for record in records[-limit:]:
        accuracy = "未记录" if record.accuracy is None else f"{record.accuracy:.0f}%"
        quality = "未评分" if record.quality_score is None else f"{record.quality_score:.1f}/10"
        lines.append(
            f"- {record.completed_at.date().isoformat()} {module_label(record.module)}："
            f"{record.actual_minutes} 分钟，正确率 {accuracy}，质量 {quality}，错因：{record.error_tags or '未填写'}，"
            f"复盘：{record.reflection or '未填写'}"
        )
    return "\n".join(lines)


def _task_context(tasks: List[StudyTask], limit: int = 8) -> str:
    if not tasks:
        return "暂无任务。"
    lines = []
    for task in tasks[-limit:]:
        lines.append(
            f"- {task.planned_date.isoformat()} {module_label(task.module)}《{task.title}》："
            f"{task.status}，预计 {task.estimated_minutes} 分钟，难度 {task.difficulty}"
        )
    return "\n".join(lines)


def _fallback_task_feedback(user: User, task: StudyTask, payload) -> str:
    tags = payload.error_tags or "暂未填写"
    accuracy = "未记录" if payload.accuracy is None else f"{payload.accuracy:.0f}%"
    quality = "未评分" if payload.quality_score is None else f"{payload.quality_score:.1f}/10"
    return (
        f"{user.nickname}，这次完成得不错。你在{module_label(task.module)}模块完成了“{task.title}”，"
        f"实际投入 {payload.actual_minutes} 分钟。正确率：{accuracy}；完成质量：{quality}。"
        f"主要错因标签：{tags}。下一次建议先复盘错因模式，再做一轮更短的限时训练。"
    )


def generate_task_feedback(user: User, task: StudyTask, payload) -> str:
    fallback = _fallback_task_feedback(user, task, payload)
    accuracy = "未记录" if payload.accuracy is None else f"{payload.accuracy:.0f}%"
    quality = "未评分" if payload.quality_score is None else f"{payload.quality_score:.1f}/10"
    user_message = (
        f"用户画像：\n{_user_context(user)}\n\n"
        f"任务信息：{module_label(task.module)}《{task.title}》，{task.description}，"
        f"推荐材料：{task.recommended_material}，预计 {task.estimated_minutes} 分钟，难度 {task.difficulty}\n\n"
        f"完成记录：实际 {payload.actual_minutes} 分钟，正确率 {accuracy}，质量 {quality}，"
        f"错因标签：{payload.error_tags or '未填写'}，自我复盘：{payload.reflection or '未填写'}，"
        f"遇到的问题：{payload.issues or '未填写'}"
    )
    return safe_chat_completion(
        [
            {"role": "system", "content": load_prompt("task_feedback.md")},
            {"role": "user", "content": user_message},
        ],
        fallback=fallback,
        max_tokens=450,
    )


def _fallback_daily_suggestion(user: User, records: List[StudyRecord]) -> str:
    weak = user.weak_modules or "写作,口语"
    if not records:
        first_weak = weak.split(",")[0].strip()
        return f"今天建议先做一个{module_label(first_weak)}小练习，完成后写下 3 条错因复盘。"
    recent_modules = "、".join(module_label(record.module) for record in records[-3:])
    return f"最近练习集中在{recent_modules}。今天保持节奏：一个薄弱项训练、一个错题复盘块、一个可衡量输出。"


def generate_fast_daily_suggestion(user: User, records: List[StudyRecord]) -> str:
    return _fallback_daily_suggestion(user, records)


def generate_daily_suggestion(user: User, records: List[StudyRecord]) -> str:
    fallback = _fallback_daily_suggestion(user, records)
    user_message = f"用户画像：\n{_user_context(user)}\n\n近期学习记录：\n{_record_context(records)}"
    return safe_chat_completion(
        [
            {"role": "system", "content": load_prompt("analytics_summary.md")},
            {"role": "user", "content": user_message},
        ],
        fallback=fallback,
        max_tokens=520,
    )


def _fallback_chat_reply(user: User, records: List[StudyRecord], tasks: List[StudyTask], message: str) -> str:
    weak = module_list_label(user.weak_modules) or "当前薄弱模块"
    completed = len([task for task in tasks if task.status == "completed"])
    minutes = sum(record.actual_minutes for record in records[-7:])
    return (
        f"根据你的用户画像，你的目标分数是雅思 {user.target_score:.1f}，当前薄弱模块是{weak}。"
        f"系统记录中已有 {completed} 个已完成任务，最近 7 条记录累计学习 {minutes} 分钟。"
        f"针对你的问题“{message}”，MVP 阶段的教练建议是：先选一个最薄弱模块，完成一次限时模板训练，"
        f"记录错因标签，并在 48 小时内重复同类型任务做二次巩固。后续可以用 LangChain、RAG 和 LangGraph 升级为更真实的 AI 教练。"
    )


def chat_reply(
    user: User, records: List[StudyRecord], tasks: List[StudyTask], message: str, retrieved_context: str = "未检索到相关资料。"
) -> str:
    if len(message.strip()) <= 4:
        return "我不太确定你想问什么。你可以直接说：今天该学什么、某个任务怎么做，或者最近哪里需要提高。"

    fallback = _fallback_chat_reply(user, records, tasks, message)
    return safe_chat_completion(
        _coach_messages(user, records, tasks, message, retrieved_context),
        fallback=fallback,
        max_tokens=360,
    )


def _coach_messages(
    user: User,
    records: List[StudyRecord],
    tasks: List[StudyTask],
    message: str,
    retrieved_context: str,
    tool_results: str = "未调用工具。",
    conversation_context: str = "暂无近期聊天。",
) -> list[dict[str, str]]:
    user_message = (
        f"用户画像：\n{_user_context(user)}\n\n"
        f"最近任务：\n{_task_context(tasks)}\n\n"
        f"最近学习记录：\n{_record_context(records)}\n\n"
        f"近期教练聊天：\n{conversation_context}\n\n"
        f"资料库检索结果：\n{retrieved_context}\n\n"
        f"多 Agent 协作结果：\n{tool_results}\n\n"
        f"用户问题：{message}"
    )
    return [
        {"role": "system", "content": load_prompt("coach_chat.md")},
        {"role": "user", "content": user_message},
    ]


def stream_chat_reply(
    user: User, records: List[StudyRecord], tasks: List[StudyTask], message: str, retrieved_context: str = "未检索到相关资料。"
):
    if len(message.strip()) <= 4:
        yield "我不太确定你想问什么。你可以直接说：今天该学什么、某个任务怎么做，或者最近哪里需要提高。"
        return

    fallback = _fallback_chat_reply(user, records, tasks, message)
    yield from stream_chat_completion(
        _coach_messages(user, records, tasks, message, retrieved_context),
        fallback=fallback,
        max_tokens=360,
    )

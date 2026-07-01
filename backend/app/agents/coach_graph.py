import re
from typing import Any, List, TypedDict

from langgraph.graph import END, StateGraph
from sqlalchemy.orm import Session

from app.models.entities import CoachChatMessage, StudyRecord, StudyTask, User
from app.services.coach import (
    _coach_messages,
    _fallback_chat_reply,
    _record_context,
    _task_context,
    _user_context,
)
from app.services.llm import safe_chat_completion, stream_chat_completion
from app.tools.learning_tools import (  # noqa: F401 - importing registers learning tools
    analyze_progress_tool,
    add_vocabulary_item_tool,
    apply_profile_progress_suggestions_tool,
    assess_profile_progress_tool,
    create_learning_log_tool,
    correct_writing_from_chat_tool,
    delete_learning_logs_tool,
    get_recent_records_tool,
    get_recent_tasks_tool,
    get_user_profile_tool,
    get_vocabulary_overview_tool,
    master_vocabulary_item_tool,
    record_vocabulary_count_tool,
    search_materials_tool,
    update_recent_learning_log_tool,
)
from app.tools.registry import execute_tools, format_tool_results


CONFIRMATION_WORDS = ["好的", "可以", "确认", "确认更新", "更新吧", "同意", "行", "好"]


def _clean_direct_tool_reply(report: str) -> str:
    return (
        report.replace("Analyzer Agent 分析结果：\n", "")
        .replace("工具：assess_profile_progress\n", "")
        .replace("工具：apply_profile_progress_suggestions\n", "")
        .strip()
    )


class CoachState(TypedDict, total=False):
    db: Session
    user: User
    message: str
    intent: str
    tasks: List[StudyTask]
    records: List[StudyRecord]
    user_context: str
    task_context: str
    record_context: str
    conversation_context: str
    retrieved_context: str
    tool_names: list[str]
    tool_results: str
    planner_report: str
    retriever_report: str
    analyzer_report: str
    agent_reports: str
    messages: list[dict[str, str]]
    fallback: str
    answer: str
    trace: list[str]


def _append_trace(state: CoachState, node: str) -> list[str]:
    return [*(state.get("trace") or []), node]


def classify_intent(state: CoachState) -> dict[str, Any]:
    message = state["message"].lower()
    has_vocab_word = any(keyword in message for keyword in ["单词", "词汇", "背词"]) or bool(re.search(r"\b[a-zA-Z][a-zA-Z-]{1,}\b", message))
    if any(keyword in message for keyword in CONFIRMATION_WORDS) and len(message.strip()) <= 8:
        intent = "profile_update_confirm"
    elif any(keyword in message for keyword in ["能力评估", "水平评估", "画像评估", "评估一下", "评估我", "我进步", "有没有进步", "水平有没有变化"]):
        intent = "profile_assessment"
    elif "[写作批改模式]" in message or any(keyword in message for keyword in ["批改作文", "作文批改", "改一下作文", "雅思作文"]) or (
        any(keyword in message for keyword in ["题目", "prompt", "question"]) and any(keyword in message for keyword in ["作文", "essay"])
    ):
        intent = "writing_correction"
    elif has_vocab_word and any(keyword in message for keyword in ["背熟", "记住了", "掌握了", "换掉", "替换"]):
        intent = "vocab_mastered"
    elif has_vocab_word and any(keyword in message for keyword in ["不太会", "不会", "记不住", "不熟", "生词"]):
        intent = "vocab_add"
    elif any(keyword in message for keyword in ["背了", "背单词", "背词", "记了"]) and any(keyword in message for keyword in ["单词", "词", "词汇"]):
        intent = "vocab_count"
    elif any(keyword in message for keyword in ["删除记录", "删掉记录", "删除今日", "删除今天", "清空今日", "清空今天", "删除最近", "删除上一条", "删最近", "删掉最近"]):
        intent = "record_delete"
    elif any(keyword in message for keyword in ["修改记录", "改成", "刚才记录", "最近记录改", "记录加"]):
        intent = "record_update"
    elif any(keyword in message for keyword in ["我今天学", "今天学了", "今天做了", "今天练了", "刚刚学", "刚才做了"]):
        intent = "record_create"
    elif any(keyword in message for keyword in ["今天", "计划", "安排", "学多久", "怎么学"]):
        intent = "plan"
    elif any(keyword in message for keyword in ["资料", "标准", "评分", "怎么判断", "false", "not given", "题型"]):
        intent = "material_qa"
    elif any(keyword in message for keyword in ["任务", "开始", "跳过", "完成", "复盘"]):
        intent = "task_help"
    elif any(keyword in message for keyword in ["为什么", "问题", "薄弱", "提高", "错"]):
        intent = "feedback"
    else:
        intent = "general"
    return {"intent": intent, "trace": _append_trace(state, "classify_intent")}


def load_user_context(state: CoachState) -> dict[str, Any]:
    db = state["db"]
    user = state["user"]
    records = db.query(StudyRecord).filter(StudyRecord.user_id == user.id).order_by(StudyRecord.completed_at).all()
    tasks = db.query(StudyTask).filter(StudyTask.user_id == user.id).order_by(StudyTask.created_at).all()
    chat_messages = (
        db.query(CoachChatMessage)
        .filter(CoachChatMessage.user_id == user.id)
        .order_by(CoachChatMessage.created_at.desc(), CoachChatMessage.id.desc())
        .limit(8)
        .all()
    )
    conversation_lines = [
        f"- {'用户' if item.role == 'user' else '教练'}：{item.content[:180]}" for item in reversed(chat_messages)
    ]
    return {
        "records": records,
        "tasks": tasks,
        "user_context": _user_context(user),
        "record_context": _record_context(records),
        "task_context": _task_context(tasks),
        "conversation_context": "\n".join(conversation_lines) or "暂无近期聊天。",
        "fallback": _fallback_chat_reply(user, records, tasks, state["message"]),
        "trace": _append_trace(state, "load_user_context"),
    }


def planner_agent(state: CoachState) -> dict[str, Any]:
    intent = state["intent"]
    results = execute_tools(state["db"], state["user"], state["message"], ["get_user_profile", "get_recent_tasks"])
    base = format_tool_results(results)
    if intent == "plan":
        guidance = "Planner Agent 判断：用户在询问学习安排，应优先结合每日可学习时间、薄弱模块和近期任务，给出短时可执行计划。"
    elif intent == "task_help":
        guidance = "Planner Agent 判断：用户在询问任务执行，应优先解释当前任务如何开始、拆解或复盘。"
    else:
        guidance = "Planner Agent 判断：当前问题不需要生成完整计划，只提供与问题相关的轻量学习动作。"
    report = f"{guidance}\n{base}"
    return {"planner_report": report, "trace": _append_trace(state, "planner_agent")}


def retriever_agent(state: CoachState) -> dict[str, Any]:
    results = execute_tools(state["db"], state["user"], state["message"], ["search_materials"])
    retrieved_context = next((result.content for result in results if result.name == "search_materials"), "未检索到相关资料。")
    return {
        "retrieved_context": retrieved_context,
        "retriever_report": f"Retriever Agent 检索结果：\n{format_tool_results(results)}",
        "trace": _append_trace(state, "retriever_agent"),
    }


def analyzer_agent(state: CoachState) -> dict[str, Any]:
    intent = state["intent"]
    if intent == "profile_assessment":
        tool_names = ["assess_profile_progress"]
    elif intent == "profile_update_confirm":
        tool_names = ["apply_profile_progress_suggestions"]
    elif intent == "record_create":
        tool_names = ["create_learning_log", "get_recent_records", "analyze_progress"]
    elif intent == "record_update":
        tool_names = ["update_recent_learning_log", "get_recent_records", "analyze_progress"]
    elif intent == "record_delete":
        tool_names = ["delete_learning_logs", "get_recent_records", "analyze_progress"]
    elif intent == "vocab_count":
        tool_names = ["record_vocabulary_count", "get_vocabulary_overview"]
    elif intent == "vocab_add":
        tool_names = ["add_vocabulary_item", "get_vocabulary_overview"]
    elif intent == "vocab_mastered":
        tool_names = ["master_vocabulary_item", "get_vocabulary_overview"]
    elif intent == "writing_correction":
        tool_names = ["correct_writing_from_chat"]
    elif intent in {"feedback", "plan", "general"}:
        tool_names = ["get_recent_records", "analyze_progress"]
    else:
        tool_names = ["get_recent_records"]
    results = execute_tools(state["db"], state["user"], state["message"], tool_names)
    return {
        "analyzer_report": f"Analyzer Agent 分析结果：\n{format_tool_results(results)}",
        "trace": _append_trace(state, "analyzer_agent"),
    }


def synthesize_agent_reports(state: CoachState) -> dict[str, Any]:
    reports = [
        state.get("planner_report", ""),
        state.get("retriever_report", ""),
        state.get("analyzer_report", ""),
    ]
    agent_reports = "\n\n".join(report for report in reports if report)
    return {
        "agent_reports": agent_reports or "暂无多 Agent 报告。",
        "tool_results": agent_reports or "暂无工具调用结果。",
        "trace": _append_trace(state, "coach_agent_synthesize"),
    }


def compose_prompt(state: CoachState) -> dict[str, Any]:
    messages = _coach_messages(
        state["user"],
        state.get("records", []),
        state.get("tasks", []),
        state["message"],
        state.get("retrieved_context", "未检索到相关资料。"),
        state.get("agent_reports", state.get("tool_results", "未调用工具。")),
        state.get("conversation_context", "暂无近期聊天。"),
    )
    return {"messages": messages, "trace": _append_trace(state, "coach_agent_compose_prompt")}


def generate_answer(state: CoachState) -> dict[str, Any]:
    analyzer_report = state.get("analyzer_report", "")
    if state.get("intent") == "writing_correction" and "缺少" in analyzer_report and "无法批改和保存" in analyzer_report:
        return {
            "answer": "请补充作文题目和作文正文后再发送。推荐格式：题目：... 作文：...。如果有题目图片，可以先上传图片附件，但仍需要填写文字版题目或图表描述。",
            "trace": _append_trace(state, "generate_answer"),
        }
    if state.get("intent") in {"profile_assessment", "profile_update_confirm"}:
        return {"answer": _clean_direct_tool_reply(analyzer_report), "trace": _append_trace(state, "generate_answer")}
    answer = safe_chat_completion(state["messages"], fallback=state["fallback"], max_tokens=360)
    return {"answer": answer, "trace": _append_trace(state, "generate_answer")}


def _build_context_graph():
    graph = StateGraph(CoachState)
    graph.add_node("classify_intent", classify_intent)
    graph.add_node("load_user_context", load_user_context)
    graph.add_node("planner_agent", planner_agent)
    graph.add_node("retriever_agent", retriever_agent)
    graph.add_node("analyzer_agent", analyzer_agent)
    graph.add_node("coach_agent_synthesize", synthesize_agent_reports)
    graph.add_node("compose_prompt", compose_prompt)
    graph.set_entry_point("classify_intent")
    graph.add_edge("classify_intent", "load_user_context")
    graph.add_edge("load_user_context", "planner_agent")
    graph.add_edge("planner_agent", "retriever_agent")
    graph.add_edge("retriever_agent", "analyzer_agent")
    graph.add_edge("analyzer_agent", "coach_agent_synthesize")
    graph.add_edge("coach_agent_synthesize", "compose_prompt")
    graph.add_edge("compose_prompt", END)
    return graph.compile()


def _build_answer_graph():
    graph = StateGraph(CoachState)
    graph.add_node("classify_intent", classify_intent)
    graph.add_node("load_user_context", load_user_context)
    graph.add_node("planner_agent", planner_agent)
    graph.add_node("retriever_agent", retriever_agent)
    graph.add_node("analyzer_agent", analyzer_agent)
    graph.add_node("coach_agent_synthesize", synthesize_agent_reports)
    graph.add_node("compose_prompt", compose_prompt)
    graph.add_node("generate_answer", generate_answer)
    graph.set_entry_point("classify_intent")
    graph.add_edge("classify_intent", "load_user_context")
    graph.add_edge("load_user_context", "planner_agent")
    graph.add_edge("planner_agent", "retriever_agent")
    graph.add_edge("retriever_agent", "analyzer_agent")
    graph.add_edge("analyzer_agent", "coach_agent_synthesize")
    graph.add_edge("coach_agent_synthesize", "compose_prompt")
    graph.add_edge("compose_prompt", "generate_answer")
    graph.add_edge("generate_answer", END)
    return graph.compile()


context_graph = _build_context_graph()
answer_graph = _build_answer_graph()


def run_coach_graph(db: Session, user: User, message: str) -> str:
    if len(message.strip()) <= 4 and not any(keyword in message.lower() for keyword in CONFIRMATION_WORDS):
        return "我不太确定你想问什么。你可以直接说：今天该学什么、某个任务怎么做，或者最近哪里需要提高。"
    state = answer_graph.invoke({"db": db, "user": user, "message": message, "trace": []})
    return state["answer"]


def stream_coach_graph(db: Session, user: User, message: str):
    if len(message.strip()) <= 4 and not any(keyword in message.lower() for keyword in CONFIRMATION_WORDS):
        yield "我不太确定你想问什么。你可以直接说：今天该学什么、某个任务怎么做，或者最近哪里需要提高。"
        return
    state = context_graph.invoke({"db": db, "user": user, "message": message, "trace": []})
    analyzer_report = state.get("analyzer_report", "")
    if state.get("intent") == "writing_correction" and "缺少" in analyzer_report and "无法批改和保存" in analyzer_report:
        yield "请补充作文题目和作文正文后再发送。推荐格式：题目：... 作文：...。如果有题目图片，可以先上传图片附件，但仍需要填写文字版题目或图表描述。"
        return
    if state.get("intent") in {"profile_assessment", "profile_update_confirm"}:
        yield _clean_direct_tool_reply(analyzer_report)
        return
    yield from stream_chat_completion(state["messages"], fallback=state["fallback"], max_tokens=360)

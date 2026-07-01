import json
import re
from typing import Any

from sqlalchemy.orm import Session

from app.models.entities import User, WritingCorrection
from app.services.llm import safe_chat_completion


def _extract_json(text: str) -> dict[str, Any]:
    start = text.find("{")
    end = text.rfind("}")
    if start == -1 or end == -1 or end <= start:
        return {}
    try:
        parsed = json.loads(text[start : end + 1])
        return parsed if isinstance(parsed, dict) else {}
    except json.JSONDecodeError:
        return {}


def _fallback_result() -> dict[str, Any]:
    return {
        "estimated_band": None,
        "task_response": "暂未能稳定生成任务回应评价，请重点检查是否完整回应题目、观点是否明确、论证是否充分。",
        "coherence_cohesion": "暂未能稳定生成连贯与衔接评价，请检查段落结构、句间逻辑和连接词使用是否自然。",
        "lexical_resource": "暂未能稳定生成词汇评价，请检查重复词、搭配准确性和学术表达多样性。",
        "grammar_range_accuracy": "暂未能稳定生成语法评价，请检查主谓一致、从句结构、冠词和句子边界。",
        "strengths": "作文已提交并保存，可继续补充人工复盘。",
        "issues": "需要重新批改或补充更完整的作文内容。",
        "improvement_plan": "下一步先选 1 个主体段，重写主题句、解释句和例证句，再提交给教练继续修改。",
        "rewrite_sample": "",
    }


def _to_text(value: Any) -> str:
    if isinstance(value, list):
        return "\n".join(str(item) for item in value)
    return str(value or "")


def count_words(text: str) -> int:
    return len(re.findall(r"\b[A-Za-z]+(?:[-'][A-Za-z]+)?\b", text))


TASK2_TYPES = [
    ("利弊类", ["advantages", "disadvantages", "benefits", "drawbacks", "利弊", "优缺点"]),
    ("问题解决类", ["problem", "solution", "cause", "causes", "solve", "解决", "原因"]),
    ("讨论双方观点类", ["discuss both views", "both views", "讨论双方", "双方观点"]),
    ("双问题类", ["two questions", "why", "what", "reasons", "measures", "双问题"]),
    ("积极消极发展类", ["positive or negative", "positive development", "negative development", "积极", "消极"]),
    ("观点同意类", ["agree or disagree", "to what extent", "opinion", "同意", "观点"]),
]

TASK1_TYPES = [
    ("折线图", ["line graph", "line chart", "折线"]),
    ("柱状图", ["bar chart", "bar graph", "柱状"]),
    ("饼图", ["pie chart", "饼图"]),
    ("表格", ["table", "表格"]),
    ("地图", ["map", "地图"]),
    ("流程图", ["process", "diagram", "流程"]),
    ("混合图表", ["charts", "mixed", "combined", "混合"]),
    ("告知信", ["inform", "information", "告知", "通知"]),
    ("邀请函", ["invite", "invitation", "邀请"]),
    ("投诉信", ["complain", "complaint", "投诉"]),
    ("请求信", ["request", "ask for", "请求"]),
    ("道歉信", ["apologize", "apology", "道歉"]),
    ("建议信", ["advice", "suggest", "recommend", "建议"]),
    ("申请信", ["apply", "application", "申请"]),
]


def task_category_for(task_type: str) -> str:
    return "小作文" if task_type == "Task 1" else "大作文"


def infer_question_type(task_type: str, prompt: str) -> str:
    text = prompt.lower()
    candidates = TASK1_TYPES if task_type == "Task 1" else TASK2_TYPES
    for label, keywords in candidates:
        if any(keyword.lower() in text for keyword in keywords):
            return label
    return "图表/书信综合" if task_type == "Task 1" else "观点同意类"


def correct_writing(
    db: Session,
    user: User,
    task_type: str,
    prompt: str,
    essay: str,
    task_category: str = "",
    question_type: str = "",
    image_url: str = "",
) -> WritingCorrection:
    category = task_category or task_category_for(task_type)
    inferred_type = question_type or infer_question_type(task_type, prompt)
    min_words = 150 if task_type == "Task 1" else 250
    recommended_minutes = 20 if task_type == "Task 1" else 40
    first_criterion = "Task Achievement" if task_type == "Task 1" else "Task Response"
    word_count = count_words(essay)
    word_count_issue = ""
    if word_count < min_words:
        word_count_issue = (
            f"官方字数要求未达标：{task_type} 至少 {min_words} 词，当前约 {word_count} 词，"
            f"少 {min_words - word_count} 词。原因通常是观点展开、例证、解释链不足；这会限制 {first_criterion} "
            "以及 Coherence and Cohesion 的表现。"
        )
    messages = [
        {
            "role": "system",
            "content": (
                "你是 IELTS 写作批改老师，必须依据 IELTS 官方 Writing Band Descriptors 和 key assessment criteria 批改。"
                "评分框架：Task 1 首项为 Task Achievement，Task 2 首项为 Task Response；另外三项都是 "
                "Coherence and Cohesion、Lexical Resource、Grammatical Range and Accuracy。四项标准等权形成任务分，"
                "Writing 总分中 Task 2 权重高于 Task 1。Task 1 至少 150 词、建议 20 分钟；Task 2 至少 250 词、建议 40 分钟。"
                "批改时必须检查：是否回应题目全部要求、观点/概述是否清楚、信息选择/论证是否充分、段落与衔接是否自然、"
                "词汇范围与搭配是否准确、语法结构范围/准确性/标点是否影响理解。"
                "如果字数低于最低要求，必须在 issues 和 improvement_plan 第一条明确指出：当前词数、最低要求、差多少词、原因出在哪里。"
                "只返回 JSON，不要 Markdown。字段：estimated_band 数字或 null，task_response，"
                "coherence_cohesion，lexical_resource，grammar_range_accuracy，strengths，issues，"
                "improvement_plan，rewrite_sample。每个评价都要具体引用作文中的问题，提升建议要能转化为下一次训练。"
            ),
        },
        {
            "role": "user",
            "content": (
                f"用户当前写作分：{user.writing_score}，目标分：{user.target_score}。\n"
                f"题型：{task_type}\n作文标签：{category}\n具体类型标签：{inferred_type}\n"
                f"首项评分标准：{first_criterion}\n最低字数：{min_words}\n建议用时：{recommended_minutes} 分钟\n"
                f"程序统计词数：{word_count}\n"
                f"题目图片附件：{image_url or '无'}。如果有图片附件，当前阶段只作为记录附件，不进行视觉识别；批改必须基于用户填写的题目/图表文字描述。\n"
                f"题目：{prompt}\n\n作文：\n{essay}"
            ),
        },
    ]
    raw = safe_chat_completion(messages, fallback=json.dumps(_fallback_result(), ensure_ascii=False), max_tokens=900)
    data = {**_fallback_result(), **_extract_json(raw)}
    issues = _to_text(data.get("issues"))
    improvement_plan = _to_text(data.get("improvement_plan"))
    if word_count_issue and word_count_issue not in issues:
        issues = f"{word_count_issue}\n{issues}".strip()
    if word_count_issue and "扩写" not in improvement_plan:
        improvement_plan = (
            f"先补足字数：为每个主体观点增加 1 句解释、1 个具体例子、1 句结果分析，使文章达到至少 {min_words} 词。\n"
            f"{improvement_plan}"
        ).strip()
    correction = WritingCorrection(
        user_id=user.id,
        task_type=task_type,
        task_category=category,
        question_type=inferred_type,
        prompt=prompt,
        image_url=image_url,
        essay=essay,
        estimated_band=data.get("estimated_band"),
        task_response=_to_text(data.get("task_response")),
        coherence_cohesion=_to_text(data.get("coherence_cohesion")),
        lexical_resource=_to_text(data.get("lexical_resource")),
        grammar_range_accuracy=_to_text(data.get("grammar_range_accuracy")),
        strengths=_to_text(data.get("strengths")),
        issues=issues,
        improvement_plan=improvement_plan,
        rewrite_sample=_to_text(data.get("rewrite_sample")),
    )
    db.add(correction)
    db.commit()
    db.refresh(correction)
    return correction

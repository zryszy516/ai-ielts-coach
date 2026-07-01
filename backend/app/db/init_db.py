from sqlalchemy import text

from app.db.session import Base, SessionLocal, engine
from app.models.entities import ActionTemplate, LearningMaterial, StudyRecord, StudyTask, User
from app.services.materials import create_material


TEMPLATES = [
    ("地图题定位训练", "Listening", "限时训练", "练习地图题和方位题，完成后标记漏听的地点线索。", "中等", 30, "剑桥雅思听力片段"),
    ("阅读判断题正确率冲刺", "Reading", "题型专项", "完成一组判断题（对 / 错 / 未提及），并为每道题写出原文证据句。", "中等", 35, "雅思阅读文章"),
    ("大作文观点搭建", "Writing", "作文规划", "围绕一个大作文题目搭建双边论证框架，补充主题词汇和段落例子。", "中等", 40, "雅思大作文题目"),
    ("口语第二部分流利度循环", "Speaking", "口语训练", "录制 2 分钟答案，标记停顿位置，并用更清晰的结构复述一遍。", "简单", 25, "雅思口语话题卡"),
    ("学术搭配复习", "Vocabulary", "词汇复盘", "从阅读材料中整理 10 个高频学术搭配，并写出雅思场景例句。", "简单", 25, "词汇笔记"),
    ("听力干扰项复盘", "Listening", "错题复盘", "复盘干扰项较多的听力题，写出每个错误选项为什么具有迷惑性。", "较难", 30, "听力原文 transcript"),
    ("小作文趋势表达训练", "Writing", "微技能训练", "用准确的比较、上升下降和变化表达描述 5 个图表趋势。", "简单", 30, "小作文图表样题"),
]

SEED_MATERIALS = [
    (
        "IELTS Writing Task 2 评分维度速记",
        "Writing",
        "评分标准",
        "Based on public IELTS writing assessment criteria",
        """Task Response：Task 2 需要回应题目所有部分，给出清楚立场，并用相关观点、解释和例子充分展开。常见扣分点是只表态不展开、遗漏题目条件、例子过于空泛。

Coherence and Cohesion：文章需要有清楚段落结构。每个主体段最好只有一个核心观点，并用解释、例子和回扣句推进。连接词要服务逻辑，不要机械堆砌。

Lexical Resource：词汇评价更重视准确和自然，而不是生硬高级词。搭配错误、重复用词和不合语境的替换都会影响表达质量。

Grammatical Range and Accuracy：需要展示一定句型范围，同时保持准确。为了复杂而写长句，如果主谓一致、从句结构和标点频繁出错，反而会拉低表现。""",
    ),
    (
        "IELTS Writing Task 1 图表表达策略",
        "Writing",
        "题型策略",
        "Self-authored IELTS strategy notes",
        """Task 1 的核心不是堆数据，而是概括主要趋势和关键对比。开头改写题目，Overview 用 1-2 句概括最明显趋势、最高最低点或主要变化，不要在 Overview 里塞细节数字。

主体段按逻辑分组，例如上升的一组、下降的一组、稳定的一组，或按时间阶段分组。描述趋势时优先保证动词和副词搭配准确，例如 increased steadily、fell sharply、remained stable、fluctuated slightly。

训练时可以只练 5 个趋势句：同一个变化分别用动词结构、名词结构和比较结构表达。""",
    ),
    (
        "IELTS Speaking 评分维度速记",
        "Speaking",
        "评分标准",
        "Based on public IELTS speaking assessment criteria",
        """Fluency and Coherence：口语不是越快越好，而是能持续表达、少长时间停顿，并且回答结构清楚。Part 2 可以用时间线、人物-事件-感受、问题-行动-结果等框架组织。

Lexical Resource：词汇要贴合话题并能解释细节。比起背复杂词，更重要的是会用具体表达替代 vague words，例如把 good 改成 practical、memorable、cost-effective。

Grammatical Range and Accuracy：需要自然使用不同句型，例如原因句、让步句、对比句。错误可以有，但不能频繁影响理解。

Pronunciation：重点是清晰、重音、语调和可理解度，不是模仿某种口音。""",
    ),
    (
        "IELTS Speaking Part 2 流利度训练法",
        "Speaking",
        "训练策略",
        "Self-authored IELTS strategy notes",
        """Part 2 的常见问题是例子前停顿太久。训练时不要先写完整稿，而是准备 4 个关键词：背景、核心事件、细节、感受。每个关键词只负责引出一小段。

一次训练可以分三轮：第一轮 60 秒粗讲，允许简单词；第二轮补充连接词，例如 first of all、what happened next、as a result；第三轮录音并标记停顿位置。

复盘时不要重写整篇口语稿，只改 1-2 个停顿点，把停顿前后的句子改成更自然的衔接。""",
    ),
    (
        "IELTS Reading 判断题策略",
        "Reading",
        "题型策略",
        "Self-authored IELTS strategy notes",
        """True / False / Not Given 的核心是证据边界。True 表示题干信息与原文证据一致；False 表示原文明确给出相反信息；Not Given 表示原文没有足够信息判断。

做题步骤：先划题干限定词，例如时间、范围、比较对象、程度词；再定位原文证据句；最后判断原文是否直接支持题干。不要用常识补信息。

常见错因：把同义替换看漏，把范围扩大或缩小，把没有提到的信息误判成 False。复盘时每道题都要写出原文证据句。""",
    ),
    (
        "IELTS Listening 干扰项复盘法",
        "Listening",
        "题型策略",
        "Self-authored IELTS strategy notes",
        """听力选择题和填空题经常通过改口、否定、对比和相似信息制造干扰。听到第一个看似匹配的词不要立刻确定答案，要继续听后面的转折和修正。

复盘时不要只看正确答案，要标出三个点：错误选项为什么像答案，原文哪里否定或修正了它，真正答案出现前有什么信号词。

地图题训练重点是方向词、参照物和移动路径，例如 opposite、next to、on the left、past the entrance。建议边听边画箭头，而不是只盯选项。""",
    ),
]

MODULE_LABELS = {
    "Listening": "听力",
    "Reading": "阅读",
    "Writing": "写作",
    "Speaking": "口语",
    "Vocabulary": "词汇",
}


def _ensure_column(db, table: str, column: str, definition: str) -> None:
    existing = {row[1] for row in db.execute(text(f"PRAGMA table_info({table})")).fetchall()}
    if column not in existing:
        db.execute(text(f"ALTER TABLE {table} ADD COLUMN {column} {definition}"))


def init_db() -> None:
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        _ensure_column(db, "speaking_practice_sessions", "transcript_timestamps", "TEXT DEFAULT ''")
        _ensure_column(db, "speaking_practice_sessions", "speech_rate_wpm", "FLOAT")
        _ensure_column(db, "speaking_practice_sessions", "pause_count", "INTEGER DEFAULT 0")
        _ensure_column(db, "speaking_practice_sessions", "max_pause_ms", "INTEGER DEFAULT 0")
        if db.query(User).count() == 0:
            db.add(User(nickname="示例学习者"))
        if db.query(ActionTemplate).count() == 0:
            for title, module, action_type, description, difficulty, minutes, material in TEMPLATES:
                db.add(
                    ActionTemplate(
                        title=title,
                        module=module,
                        action_type=action_type,
                        description=description,
                        difficulty=difficulty,
                        estimated_minutes=minutes,
                        material_type=material,
                    )
                )
        else:
            for index, (title, module, action_type, description, difficulty, minutes, material) in enumerate(TEMPLATES, start=1):
                template = db.get(ActionTemplate, index)
                if template:
                    template.title = title
                    template.module = module
                    template.action_type = action_type
                    template.description = description
                    template.difficulty = difficulty
                    template.estimated_minutes = minutes
                    template.material_type = material
                    for task in db.query(StudyTask).filter(StudyTask.template_id == template.id).all():
                        task.title = title
                        task.module = module
                        task.description = description
                        task.difficulty = difficulty
                        task.estimated_minutes = minutes
                        task.recommended_material = material
        if db.query(LearningMaterial).count() == 0:
            for title, module, material_type, source, content in SEED_MATERIALS:
                create_material(
                    db,
                    title=title,
                    module=module,
                    material_type=material_type,
                    source=source,
                    content=content,
                )
        for user in db.query(User).filter(User.nickname == "Demo Learner").all():
            user.nickname = "示例学习者"
        for user in db.query(User).filter(User.weak_modules == "Writing,Speaking").all():
            user.weak_modules = "写作,口语"
        for user in db.query(User).filter(User.preferences == "Prefer focused daily drills with actionable feedback.").all():
            user.preferences = "偏好短时高专注训练，并希望获得可执行的反馈。"
        for record in db.query(StudyRecord).filter(StudyRecord.ai_feedback.like("Nice work,%")).all():
            task = db.get(StudyTask, record.task_id)
            if task:
                record.ai_feedback = (
                    f"{record.user.nickname}，这次完成得不错。你在{MODULE_LABELS.get(task.module, task.module)}模块完成了“{task.title}”，"
                    f"实际投入 {record.actual_minutes} 分钟。下一次建议先复盘错因模式，再做一轮更短的限时训练。"
                )
        for record in db.query(StudyRecord).all():
            task = db.get(StudyTask, record.task_id)
            if task:
                task.status = "completed"
        db.commit()
    finally:
        db.close()

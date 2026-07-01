from datetime import date
from typing import List

from sqlalchemy.orm import Session

from app.models.entities import ActionTemplate, StudyTask, User


MODULE_PRIORITY = ["Listening", "Reading", "Writing", "Speaking", "Vocabulary"]
MODULE_ALIASES = {
    "听力": "Listening",
    "阅读": "Reading",
    "写作": "Writing",
    "口语": "Speaking",
    "词汇": "Vocabulary",
    "listening": "Listening",
    "reading": "Reading",
    "writing": "Writing",
    "speaking": "Speaking",
    "vocabulary": "Vocabulary",
}


def _weak_modules(user: User) -> List[str]:
    modules = []
    for item in (user.weak_modules or "").split(","):
        value = item.strip()
        if value:
            modules.append(MODULE_ALIASES.get(value, MODULE_ALIASES.get(value.lower(), value.title())))
    return modules or ["Writing", "Speaking"]


def generate_daily_tasks(db: Session, user: User, planned_date: date) -> List[StudyTask]:
    existing = (
        db.query(StudyTask)
        .filter(StudyTask.user_id == user.id, StudyTask.planned_date == planned_date)
        .order_by(StudyTask.id)
        .all()
    )
    if existing:
        return existing

    weak_modules = _weak_modules(user)
    target_modules = []
    for module in weak_modules + MODULE_PRIORITY:
        if module not in target_modules:
            target_modules.append(module)
        if len(target_modules) >= 3:
            break

    minutes_budget = max(user.daily_study_minutes, 30)
    templates = (
        db.query(ActionTemplate)
        .filter(ActionTemplate.is_active.is_(True), ActionTemplate.module.in_(target_modules))
        .order_by(ActionTemplate.estimated_minutes)
        .all()
    )

    tasks: List[StudyTask] = []
    used_minutes = 0
    used_modules: set[str] = set()
    for template in templates:
        if template.module in used_modules and len(tasks) >= 2:
            continue
        if used_minutes + template.estimated_minutes > minutes_budget + 20:
            continue
        task = StudyTask(
            user_id=user.id,
            template_id=template.id,
            title=template.title,
            module=template.module,
            description=template.description,
            recommended_material=template.material_type,
            estimated_minutes=template.estimated_minutes,
            difficulty=template.difficulty,
            planned_date=planned_date,
        )
        tasks.append(task)
        used_minutes += template.estimated_minutes
        used_modules.add(template.module)
        if len(tasks) >= 3:
            break

    for task in tasks:
        db.add(task)
    db.commit()
    for task in tasks:
        db.refresh(task)
    return tasks

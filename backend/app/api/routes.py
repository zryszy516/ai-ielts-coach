import json
import shutil
import uuid
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from fastapi.responses import StreamingResponse
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.db.session import SessionLocal, get_db
from app.agents.coach_graph import run_coach_graph, stream_coach_graph
from app.models.entities import (
    ActionTemplate,
    CoachChatMessage,
    DailyFocusSession,
    LearningLog,
    LearningMaterial,
    MaterialChunk,
    SpeakingPracticeSession,
    SpeakingQuestion,
    StudyRecord,
    StudyTask,
    TaskStatus,
    User,
    VocabularyItem,
    VocabularyLog,
    WritingCorrection,
)
from app.schemas.schemas import (
    ActionTemplateRead,
    AnalyticsRead,
    CoachMessage,
    CoachChatMessageRead,
    CoachReply,
    DashboardRead,
    DailyFocusRead,
    LearningMaterialCreate,
    LearningMaterialRead,
    LearningLogCreate,
    LearningLogExtractRequest,
    LearningLogRead,
    LearningLogUpdate,
    MaterialChunkRead,
    ProgressAssessmentApply,
    ProgressAssessmentRead,
    SpeakingQuestionImport,
    SpeakingQuestionImportPreview,
    SpeakingQuestionPageRead,
    SpeakingQuestionPreviewItem,
    SpeakingQuestionPreviewRequest,
    SpeakingQuestionRead,
    SpeakingSessionCreate,
    SpeakingSessionRead,
    SpeakingTranscriptionRead,
    SpeakingTranscriptionRequest,
    StudyRecordRead,
    StudyTaskRead,
    TaskCompleteRequest,
    TaskStatusUpdate,
    UserCreate,
    UserRead,
    UserUpdate,
    VocabularyItemCreate,
    VocabularyItemRead,
    VocabularyLogCreate,
    VocabularyLogRead,
    VocabularyOverviewRead,
    WritingCorrectionCreate,
    WritingCorrectionRead,
)
from app.services.assessment import apply_progress_suggestions, assess_user_progress
from app.services.coach import generate_daily_suggestion, generate_fast_daily_suggestion, generate_task_feedback
from app.services.learning_logs import create_learning_log, extract_learning_log
from app.services.materials import create_material
from app.services.planner import generate_daily_tasks
from app.services.speaking import (
    create_speaking_questions_from_payloads,
    create_speaking_session,
    import_speaking_questions,
    recommend_speaking_question,
    slice_speaking_questions,
)
from app.services.stt import STTError, transcribe_with_timestamps
from app.services.vocabulary import add_difficult_word, add_vocabulary_count, get_vocabulary_overview
from app.services.writing import correct_writing

router = APIRouter(prefix="/api")
UPLOAD_DIR = Path("uploads/writing")
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
SPEAKING_UPLOAD_DIR = Path("uploads/speaking")
SPEAKING_UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
ALLOWED_IMAGE_TYPES = {"image/jpeg", "image/png", "image/webp", "image/gif"}
ALLOWED_AUDIO_TYPES = {"audio/webm", "audio/mpeg", "audio/mp4", "audio/wav", "audio/x-wav", "audio/ogg"}


def get_default_user(db: Session) -> User:
    user = db.query(User).order_by(User.id).first()
    if not user:
        user = User(nickname="示例学习者")
        db.add(user)
        db.commit()
        db.refresh(user)
    return user


@router.get("/health")
def health_check():
    return {"status": "ok"}


@router.get("/profile", response_model=UserRead)
def read_profile(db: Session = Depends(get_db)):
    return get_default_user(db)


@router.post("/profile", response_model=UserRead)
def create_profile(payload: UserCreate, db: Session = Depends(get_db)):
    user = User(**payload.model_dump())
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@router.get("/profile/assessment", response_model=ProgressAssessmentRead)
def read_profile_assessment(db: Session = Depends(get_db)):
    user = get_default_user(db)
    return assess_user_progress(db, user)


@router.post("/profile/assessment/apply", response_model=UserRead)
def apply_profile_assessment(payload: ProgressAssessmentApply, db: Session = Depends(get_db)):
    user = get_default_user(db)
    return apply_progress_suggestions(db, user, payload.modules)


@router.put("/profile/{user_id}", response_model=UserRead)
def update_profile(user_id: int, payload: UserUpdate, db: Session = Depends(get_db)):
    user = db.get(User, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="用户不存在")
    for key, value in payload.model_dump().items():
        setattr(user, key, value)
    db.commit()
    db.refresh(user)
    return user


@router.get("/templates", response_model=list[ActionTemplateRead])
def list_templates(db: Session = Depends(get_db)):
    return db.query(ActionTemplate).filter(ActionTemplate.is_active.is_(True)).order_by(ActionTemplate.id).all()


@router.get("/materials", response_model=list[LearningMaterialRead])
def list_materials(module: Optional[str] = None, db: Session = Depends(get_db)):
    query = db.query(LearningMaterial)
    if module:
        query = query.filter(LearningMaterial.module == module)
    return query.order_by(LearningMaterial.created_at.desc(), LearningMaterial.id.desc()).all()


@router.post("/materials", response_model=LearningMaterialRead)
def add_material(payload: LearningMaterialCreate, db: Session = Depends(get_db)):
    if not payload.content.strip():
        raise HTTPException(status_code=400, detail="资料内容不能为空")
    return create_material(
        db,
        title=payload.title,
        module=payload.module,
        material_type=payload.material_type,
        source=payload.source,
        content=payload.content,
        is_active=payload.is_active,
    )


@router.get("/materials/{material_id}/chunks", response_model=list[MaterialChunkRead])
def list_material_chunks(material_id: int, db: Session = Depends(get_db)):
    material = db.get(LearningMaterial, material_id)
    if not material:
        raise HTTPException(status_code=404, detail="资料不存在")
    return db.query(MaterialChunk).filter(MaterialChunk.material_id == material_id).order_by(MaterialChunk.chunk_index).all()


def get_or_create_daily_focus(db: Session, user: User, focus_date: date = None) -> DailyFocusSession:
    target_date = focus_date or date.today()
    focus = (
        db.query(DailyFocusSession)
        .filter(DailyFocusSession.user_id == user.id, DailyFocusSession.focus_date == target_date)
        .first()
    )
    if not focus:
        focus = DailyFocusSession(
            user_id=user.id,
            focus_date=target_date,
            module="Speaking",
            title="今日 15 分钟口语训练",
            status="not_started",
            planned_minutes=15,
        )
        db.add(focus)
        db.commit()
        db.refresh(focus)
    return focus


def focus_stats(db: Session, user: User) -> dict:
    streak = 0
    day = date.today()
    while True:
        completed = (
            db.query(DailyFocusSession)
            .filter(
                DailyFocusSession.user_id == user.id,
                DailyFocusSession.focus_date == day,
                DailyFocusSession.status == "completed",
            )
            .first()
        )
        if not completed:
            break
        streak += 1
        day = day - timedelta(days=1)
    week_start = date.today() - timedelta(days=date.today().weekday())
    week_completed = (
        db.query(DailyFocusSession)
        .filter(
            DailyFocusSession.user_id == user.id,
            DailyFocusSession.focus_date >= week_start,
            DailyFocusSession.status == "completed",
        )
        .count()
    )
    return {"streak_days": streak, "week_completed_count": week_completed}


def focus_payload(db: Session, user: User, focus: DailyFocusSession) -> dict:
    return {
        "id": focus.id,
        "user_id": focus.user_id,
        "focus_date": focus.focus_date,
        "module": focus.module,
        "title": focus.title,
        "status": focus.status,
        "planned_minutes": focus.planned_minutes,
        "started_at": focus.started_at,
        "completed_at": focus.completed_at,
        "interrupted_at": focus.interrupted_at,
        **focus_stats(db, user),
    }


def ensure_daily_focus_learning_log(db: Session, user: User, focus: DailyFocusSession) -> None:
    day_start = datetime.combine(focus.focus_date, datetime.min.time())
    day_end = datetime.combine(focus.focus_date, datetime.max.time())
    already_logged = (
        db.query(LearningLog)
        .filter(
            LearningLog.user_id == user.id,
            LearningLog.source == "daily_focus",
            LearningLog.created_at >= day_start,
            LearningLog.created_at <= day_end,
        )
        .first()
    )
    if already_logged:
        return

    speaking_practice_logged = (
        db.query(LearningLog)
        .filter(
            LearningLog.user_id == user.id,
            LearningLog.module == focus.module,
            LearningLog.source == "speaking_practice",
            LearningLog.created_at >= day_start,
            LearningLog.created_at <= day_end,
        )
        .first()
    )
    if speaking_practice_logged:
        return

    db.add(
        LearningLog(
            user_id=user.id,
            title=f"今日任务：{focus.title}",
            module=focus.module,
            actual_minutes=focus.planned_minutes,
            reflection="完成今日最小学习闭环。",
            issues="",
            raw_note=f"系统自动记录：{focus.focus_date} 完成 {focus.title}",
            ai_feedback="今天已经完成最小学习任务。下一次优先保持启动，不追求一次学很多。",
            source="daily_focus",
        )
    )


@router.get("/dashboard", response_model=DashboardRead)
def dashboard(db: Session = Depends(get_db)):
    user = get_default_user(db)
    focus = get_or_create_daily_focus(db, user)
    today = date.today()
    today_logs = db.query(LearningLog).filter(
        LearningLog.user_id == user.id,
        LearningLog.created_at >= datetime.combine(today, datetime.min.time()),
        LearningLog.created_at <= datetime.combine(today, datetime.max.time()),
    ).all()
    since = datetime.now() - timedelta(days=7)
    logs = (
        db.query(LearningLog)
        .filter(LearningLog.user_id == user.id, LearningLog.created_at >= since)
        .order_by(LearningLog.created_at)
        .all()
    )
    return DashboardRead(
        user=user,
        today_task_count=len(today_logs),
        completed_today_count=len(today_logs),
        recent_minutes=sum(log.actual_minutes or 0 for log in logs),
        weak_modules=[item.strip() for item in user.weak_modules.split(",") if item.strip()],
        ai_suggestion=generate_fast_daily_suggestion(user, []),
        daily_focus=focus_payload(db, user, focus),
    )


@router.get("/daily-focus/today", response_model=DailyFocusRead)
def read_today_focus(db: Session = Depends(get_db)):
    user = get_default_user(db)
    return focus_payload(db, user, get_or_create_daily_focus(db, user))


@router.post("/daily-focus/start", response_model=DailyFocusRead)
def start_today_focus(db: Session = Depends(get_db)):
    user = get_default_user(db)
    focus = get_or_create_daily_focus(db, user)
    if focus.status != "completed":
        focus.status = "in_progress"
        focus.started_at = focus.started_at or datetime.now()
        focus.interrupted_at = None
        db.commit()
        db.refresh(focus)
    return focus_payload(db, user, focus)


@router.post("/daily-focus/complete", response_model=DailyFocusRead)
def complete_today_focus(db: Session = Depends(get_db)):
    user = get_default_user(db)
    focus = get_or_create_daily_focus(db, user)
    focus.status = "completed"
    focus.completed_at = datetime.now()
    ensure_daily_focus_learning_log(db, user, focus)
    db.commit()
    db.refresh(focus)
    return focus_payload(db, user, focus)


@router.post("/daily-focus/interrupt", response_model=DailyFocusRead)
def interrupt_today_focus(db: Session = Depends(get_db)):
    user = get_default_user(db)
    focus = get_or_create_daily_focus(db, user)
    if focus.status != "completed":
        focus.status = "interrupted"
        focus.interrupted_at = datetime.now()
        db.commit()
        db.refresh(focus)
    return focus_payload(db, user, focus)


@router.post("/tasks/generate", response_model=list[StudyTaskRead])
def generate_tasks(planned_date: date = Query(default_factory=date.today), db: Session = Depends(get_db)):
    user = get_default_user(db)
    return generate_daily_tasks(db, user, planned_date)


@router.get("/tasks", response_model=list[StudyTaskRead])
def list_tasks(planned_date: Optional[date] = None, db: Session = Depends(get_db)):
    user = get_default_user(db)
    query = db.query(StudyTask).filter(StudyTask.user_id == user.id)
    if planned_date:
        query = query.filter(StudyTask.planned_date == planned_date)
    return query.order_by(StudyTask.planned_date.desc(), StudyTask.id.desc()).all()


@router.get("/tasks/{task_id}", response_model=StudyTaskRead)
def read_task(task_id: int, db: Session = Depends(get_db)):
    task = db.get(StudyTask, task_id)
    if not task:
        raise HTTPException(status_code=404, detail="任务不存在")
    return task


@router.patch("/tasks/{task_id}/status", response_model=StudyTaskRead)
def update_task_status(task_id: int, payload: TaskStatusUpdate, db: Session = Depends(get_db)):
    task = db.get(StudyTask, task_id)
    if not task:
        raise HTTPException(status_code=404, detail="任务不存在")
    if payload.status not in {status.value for status in TaskStatus}:
        raise HTTPException(status_code=400, detail="任务状态无效")
    task.status = payload.status
    now = datetime.now()
    if payload.status == TaskStatus.in_progress.value:
        task.started_at = task.started_at or now
    elif payload.status == TaskStatus.skipped.value:
        task.skipped_at = now
    db.commit()
    db.refresh(task)
    return task


@router.post("/tasks/{task_id}/complete", response_model=StudyRecordRead)
def complete_task(task_id: int, payload: TaskCompleteRequest, db: Session = Depends(get_db)):
    task = db.get(StudyTask, task_id)
    if not task:
        raise HTTPException(status_code=404, detail="任务不存在")
    user = db.get(User, task.user_id)
    if not user:
        raise HTTPException(status_code=404, detail="用户不存在")

    task.status = TaskStatus.completed.value
    task.completed_at = datetime.now()
    feedback = generate_task_feedback(user, task, payload)
    record = task.record or StudyRecord(user_id=user.id, task_id=task.id, module=task.module, ai_feedback=feedback)
    record.actual_minutes = payload.actual_minutes
    record.accuracy = payload.accuracy
    record.quality_score = payload.quality_score
    record.error_tags = payload.error_tags
    record.reflection = payload.reflection
    record.issues = payload.issues
    record.ai_feedback = feedback
    db.add(record)
    db.commit()
    db.refresh(record)
    return record


@router.get("/records", response_model=list[StudyRecordRead])
def list_records(
    module: Optional[str] = None,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    db: Session = Depends(get_db),
):
    user = get_default_user(db)
    query = db.query(StudyRecord).filter(StudyRecord.user_id == user.id)
    if module:
        query = query.filter(StudyRecord.module == module)
    if start_date:
        query = query.filter(StudyRecord.completed_at >= datetime.combine(start_date, datetime.min.time()))
    if end_date:
        query = query.filter(StudyRecord.completed_at <= datetime.combine(end_date, datetime.max.time()))
    return query.order_by(StudyRecord.completed_at.desc()).all()


@router.get("/learning-logs", response_model=list[LearningLogRead])
def list_learning_logs(module: Optional[str] = None, log_date: Optional[date] = None, db: Session = Depends(get_db)):
    user = get_default_user(db)
    query = db.query(LearningLog).filter(LearningLog.user_id == user.id)
    if module:
        query = query.filter(LearningLog.module == module)
    if log_date:
        query = query.filter(
            LearningLog.created_at >= datetime.combine(log_date, datetime.min.time()),
            LearningLog.created_at <= datetime.combine(log_date, datetime.max.time()),
        )
    return query.order_by(LearningLog.created_at.desc(), LearningLog.id.desc()).all()


@router.get("/learning-logs/dates", response_model=list[str])
def list_learning_log_dates(module: Optional[str] = None, db: Session = Depends(get_db)):
    user = get_default_user(db)
    query = db.query(LearningLog).filter(LearningLog.user_id == user.id)
    if module:
        query = query.filter(LearningLog.module == module)
    dates = {log.created_at.date().isoformat() for log in query.all()}
    return sorted(dates, reverse=True)


@router.post("/learning-logs", response_model=LearningLogRead)
def add_learning_log(payload: LearningLogCreate, db: Session = Depends(get_db)):
    user = get_default_user(db)
    return create_learning_log(db, user, payload.model_dump())


@router.put("/learning-logs/{log_id}", response_model=LearningLogRead)
def update_learning_log(log_id: int, payload: LearningLogUpdate, db: Session = Depends(get_db)):
    user = get_default_user(db)
    log = db.get(LearningLog, log_id)
    if not log or log.user_id != user.id:
        raise HTTPException(status_code=404, detail="学习记录不存在")
    for key, value in payload.model_dump().items():
        setattr(log, key, value)
    db.commit()
    db.refresh(log)
    return log


@router.delete("/learning-logs/{log_id}")
def delete_learning_log(log_id: int, db: Session = Depends(get_db)):
    user = get_default_user(db)
    log = db.get(LearningLog, log_id)
    if not log or log.user_id != user.id:
        raise HTTPException(status_code=404, detail="学习记录不存在")
    db.delete(log)
    db.commit()
    return {"deleted": 1}


@router.delete("/learning-logs")
def delete_learning_logs(scope: str = "today", module: Optional[str] = None, db: Session = Depends(get_db)):
    user = get_default_user(db)
    query = db.query(LearningLog).filter(LearningLog.user_id == user.id)
    if scope == "today":
        today = date.today()
        query = query.filter(
            LearningLog.created_at >= datetime.combine(today, datetime.min.time()),
            LearningLog.created_at <= datetime.combine(today, datetime.max.time()),
        )
    if module:
        query = query.filter(LearningLog.module == module)
    logs = query.all()
    count = len(logs)
    for log in logs:
        db.delete(log)
    db.commit()
    return {"deleted": count}


@router.post("/learning-logs/extract", response_model=LearningLogRead)
def extract_learning_log_from_note(payload: LearningLogExtractRequest, db: Session = Depends(get_db)):
    if not payload.note.strip():
        raise HTTPException(status_code=400, detail="学习描述不能为空")
    user = get_default_user(db)
    data = extract_learning_log(payload.note, user)
    return create_learning_log(db, user, data)


@router.get("/vocabulary/overview", response_model=VocabularyOverviewRead)
def vocabulary_overview(db: Session = Depends(get_db)):
    user = get_default_user(db)
    return get_vocabulary_overview(db, user)


@router.get("/vocabulary/logs", response_model=list[VocabularyLogRead])
def list_vocabulary_logs(db: Session = Depends(get_db)):
    user = get_default_user(db)
    return (
        db.query(VocabularyLog)
        .filter(VocabularyLog.user_id == user.id)
        .order_by(VocabularyLog.log_date.desc(), VocabularyLog.id.desc())
        .all()
    )


@router.post("/vocabulary/logs", response_model=VocabularyLogRead)
def create_vocabulary_log(payload: VocabularyLogCreate, db: Session = Depends(get_db)):
    user = get_default_user(db)
    return add_vocabulary_count(db, user, payload.word_count, payload.note, payload.log_date)


@router.delete("/vocabulary/logs/{log_id}")
def delete_vocabulary_log(log_id: int, db: Session = Depends(get_db)):
    user = get_default_user(db)
    log = db.get(VocabularyLog, log_id)
    if not log or log.user_id != user.id:
        raise HTTPException(status_code=404, detail="背词记录不存在")
    deleted_words = log.word_count
    db.delete(log)
    db.commit()
    return {"deleted": 1, "deleted_words": deleted_words}


@router.get("/vocabulary/items", response_model=list[VocabularyItemRead])
def list_vocabulary_items(status: str = "active", db: Session = Depends(get_db)):
    user = get_default_user(db)
    return (
        db.query(VocabularyItem)
        .filter(VocabularyItem.user_id == user.id, VocabularyItem.status == status)
        .order_by(VocabularyItem.created_at.desc(), VocabularyItem.id.desc())
        .all()
    )


@router.post("/vocabulary/items", response_model=VocabularyItemRead)
def create_vocabulary_item(payload: VocabularyItemCreate, db: Session = Depends(get_db)):
    if not payload.word.strip():
        raise HTTPException(status_code=400, detail="单词不能为空")
    user = get_default_user(db)
    return add_difficult_word(db, user, payload.word, payload.source_note, payload.meaning, payload.example)


@router.patch("/vocabulary/items/{item_id}/mastered", response_model=VocabularyItemRead)
def master_vocabulary_item(item_id: int, db: Session = Depends(get_db)):
    user = get_default_user(db)
    item = db.get(VocabularyItem, item_id)
    if not item or item.user_id != user.id:
        raise HTTPException(status_code=404, detail="单词不存在")
    item.status = "mastered"
    item.mastered_at = datetime.now()
    db.commit()
    db.refresh(item)
    return item


@router.get("/writing-corrections", response_model=list[WritingCorrectionRead])
def list_writing_corrections(
    task_category: Optional[str] = None,
    question_type: Optional[str] = None,
    db: Session = Depends(get_db),
):
    user = get_default_user(db)
    query = db.query(WritingCorrection).filter(WritingCorrection.user_id == user.id)
    if task_category:
        query = query.filter(WritingCorrection.task_category == task_category)
    if question_type:
        query = query.filter(WritingCorrection.question_type == question_type)
    return query.order_by(WritingCorrection.created_at.desc(), WritingCorrection.id.desc()).all()


@router.get("/writing-corrections/{correction_id}", response_model=WritingCorrectionRead)
def read_writing_correction(correction_id: int, db: Session = Depends(get_db)):
    user = get_default_user(db)
    correction = db.get(WritingCorrection, correction_id)
    if not correction or correction.user_id != user.id:
        raise HTTPException(status_code=404, detail="写作批改记录不存在")
    return correction


@router.post("/writing-corrections", response_model=WritingCorrectionRead)
def create_writing_correction(payload: WritingCorrectionCreate, db: Session = Depends(get_db)):
    if not payload.prompt.strip():
        raise HTTPException(status_code=400, detail="作文题目不能为空")
    if not payload.essay.strip():
        raise HTTPException(status_code=400, detail="作文内容不能为空")
    user = get_default_user(db)
    return correct_writing(
        db,
        user,
        payload.task_type,
        payload.prompt,
        payload.essay,
        payload.task_category,
        payload.question_type,
        payload.image_url,
    )


@router.post("/writing-corrections/upload-image")
def upload_writing_image(file: UploadFile = File(...)):
    if file.content_type not in ALLOWED_IMAGE_TYPES:
        raise HTTPException(status_code=400, detail="只支持 JPG、PNG、WEBP 或 GIF 图片")
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in {".jpg", ".jpeg", ".png", ".webp", ".gif"}:
        suffix = ".jpg"
    filename = f"{uuid.uuid4().hex}{suffix}"
    target = UPLOAD_DIR / filename
    with target.open("wb") as buffer:
        shutil.copyfileobj(file.file, buffer)
    return {"image_url": f"/uploads/writing/{filename}"}


@router.delete("/writing-corrections/{correction_id}")
def delete_writing_correction(correction_id: int, db: Session = Depends(get_db)):
    user = get_default_user(db)
    correction = db.get(WritingCorrection, correction_id)
    if not correction or correction.user_id != user.id:
        raise HTTPException(status_code=404, detail="写作批改记录不存在")
    db.delete(correction)
    db.commit()
    return {"deleted": 1}


@router.get("/analytics", response_model=AnalyticsRead)
def analytics(db: Session = Depends(get_db)):
    user = get_default_user(db)
    since = datetime.now() - timedelta(days=30)
    records = db.query(LearningLog).filter(LearningLog.user_id == user.id, LearningLog.created_at >= since).all()
    by_day: dict[str, int] = {}
    by_module: dict[str, int] = {}
    accuracy: dict[str, list[float]] = {}
    for record in records:
        day = record.created_at.date().isoformat()
        by_day[day] = by_day.get(day, 0) + (record.actual_minutes or 0)
        by_module[record.module] = by_module.get(record.module, 0) + 1
        if record.accuracy is not None:
            accuracy.setdefault(record.module, []).append(record.accuracy)

    seven_days = []
    for index in range(6, -1, -1):
        day = (date.today() - timedelta(days=index)).isoformat()
        seven_days.append({"date": day, "minutes": by_day.get(day, 0)})

    return AnalyticsRead(
        daily_minutes=[{"date": key, "minutes": value} for key, value in sorted(by_day.items())],
        module_completion=[{"module": key, "count": value} for key, value in sorted(by_module.items())],
        module_accuracy=[
            {"module": key, "accuracy": round(sum(values) / len(values), 1)} for key, values in sorted(accuracy.items())
        ],
        seven_day_activity=seven_days,
        ai_summary=generate_daily_suggestion(user, records),
    )


@router.post("/coach/chat", response_model=CoachReply)
def coach_chat(payload: CoachMessage, db: Session = Depends(get_db)):
    user = get_default_user(db)
    user_message = payload.message.strip()
    mode_marker = "[写作批改模式]\n" if payload.mode == "writing_correction" else ""
    image_marker = f"\n[写作图片附件] {payload.image_url}" if payload.image_url else ""
    agent_message = f"{mode_marker}{user_message}{image_marker}"
    if user_message:
        history_content = f"{user_message}\n[图片附件] {payload.image_url}" if payload.image_url else user_message
        db.add(CoachChatMessage(user_id=user.id, role="user", content=history_content))
        db.commit()
    reply = run_coach_graph(db, user, agent_message)
    db.add(CoachChatMessage(user_id=user.id, role="coach", content=reply))
    db.commit()
    return CoachReply(reply=reply)


@router.get("/coach/messages", response_model=list[CoachChatMessageRead])
def list_coach_messages(chat_date: Optional[date] = None, db: Session = Depends(get_db)):
    user = get_default_user(db)
    target_date = chat_date or date.today()
    return (
        db.query(CoachChatMessage)
        .filter(
            CoachChatMessage.user_id == user.id,
            CoachChatMessage.created_at >= datetime.combine(target_date, datetime.min.time()),
            CoachChatMessage.created_at <= datetime.combine(target_date, datetime.max.time()),
        )
        .order_by(CoachChatMessage.created_at.asc(), CoachChatMessage.id.asc())
        .all()
    )


@router.get("/coach/messages/dates", response_model=list[str])
def list_coach_message_dates(db: Session = Depends(get_db)):
    user = get_default_user(db)
    dates = {message.created_at.date().isoformat() for message in db.query(CoachChatMessage).filter(CoachChatMessage.user_id == user.id).all()}
    return sorted(dates, reverse=True)


@router.post("/speaking/questions/import", response_model=list[SpeakingQuestionRead])
def import_speaking_question_bank(payload: SpeakingQuestionImport, db: Session = Depends(get_db)):
    if not payload.content.strip():
        raise HTTPException(status_code=400, detail="口语题库内容不能为空")
    user = get_default_user(db)
    return import_speaking_questions(db, user, payload.source_title, payload.content)


@router.post("/speaking/questions/preview", response_model=list[SpeakingQuestionPreviewItem])
def preview_speaking_question_bank(payload: SpeakingQuestionPreviewRequest):
    if not payload.content.strip():
        raise HTTPException(status_code=400, detail="口语题库内容不能为空")
    return slice_speaking_questions(payload.content, payload.source_title)


@router.post("/speaking/questions/import-preview", response_model=list[SpeakingQuestionRead])
def import_speaking_question_preview(payload: SpeakingQuestionImportPreview, db: Session = Depends(get_db)):
    cleaned = [item.model_dump() for item in payload.questions if item.prompt.strip()]
    if not cleaned:
        raise HTTPException(status_code=400, detail="没有可导入的口语题")
    user = get_default_user(db)
    return create_speaking_questions_from_payloads(db, user, cleaned)


@router.get("/speaking/questions", response_model=SpeakingQuestionPageRead)
def list_speaking_questions(
    part: Optional[str] = None,
    status: Optional[str] = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=10, ge=1, le=100),
    db: Session = Depends(get_db),
):
    user = get_default_user(db)
    query = db.query(SpeakingQuestion).filter(SpeakingQuestion.user_id == user.id)
    if part:
        query = query.filter(SpeakingQuestion.part == part)
    if status:
        query = query.filter(SpeakingQuestion.status == status)
    total = query.count()
    items = (
        query.order_by(SpeakingQuestion.practice_count.asc(), SpeakingQuestion.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return {"items": items, "total": total, "page": page, "page_size": page_size}


@router.get("/speaking/questions/recommend", response_model=SpeakingQuestionRead)
def recommend_speaking_training_question(part: Optional[str] = None, db: Session = Depends(get_db)):
    user = get_default_user(db)
    question = recommend_speaking_question(db, user, part)
    if not question:
        raise HTTPException(status_code=404, detail="暂无可训练的口语题，请先导入口语题库")
    return question


@router.post("/speaking/audio")
def upload_speaking_audio(file: UploadFile = File(...)):
    if file.content_type not in ALLOWED_AUDIO_TYPES:
        raise HTTPException(status_code=400, detail="只支持 WEBM、MP3、MP4、WAV 或 OGG 音频")
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in {".webm", ".mp3", ".mp4", ".wav", ".ogg"}:
        suffix = ".webm"
    filename = f"{uuid.uuid4().hex}{suffix}"
    target = SPEAKING_UPLOAD_DIR / filename
    with target.open("wb") as buffer:
        shutil.copyfileobj(file.file, buffer)
    return {"audio_url": f"/uploads/speaking/{filename}"}


def _speaking_audio_path(audio_url: str) -> Path:
    prefix = "/uploads/speaking/"
    if not audio_url.startswith(prefix):
        raise HTTPException(status_code=400, detail="音频路径无效")
    filename = Path(audio_url.removeprefix(prefix)).name
    return SPEAKING_UPLOAD_DIR / filename


def _transcribe_audio(audio_url: str, duration_seconds: int = 0) -> dict:
    try:
        result = transcribe_with_timestamps(_speaking_audio_path(audio_url), duration_seconds)
    except STTError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    return {
        "transcript": result.transcript,
        "transcript_timestamps": json.dumps(result.timestamps, ensure_ascii=False),
        "speech_rate_wpm": result.speech_rate_wpm,
        "pause_count": result.pause_count,
        "max_pause_ms": result.max_pause_ms,
    }


@router.post("/speaking/audio/transcribe", response_model=SpeakingTranscriptionRead)
def transcribe_speaking_audio(payload: SpeakingTranscriptionRequest):
    if not payload.audio_url:
        raise HTTPException(status_code=400, detail="请先上传音频")
    return _transcribe_audio(payload.audio_url, payload.duration_seconds)


@router.post("/speaking/sessions", response_model=SpeakingSessionRead)
def create_speaking_practice_session(payload: SpeakingSessionCreate, db: Session = Depends(get_db)):
    user = get_default_user(db)
    question = db.get(SpeakingQuestion, payload.question_id)
    if not question or question.user_id != user.id:
        raise HTTPException(status_code=404, detail="口语题目不存在")
    transcript = payload.transcript.strip()
    stt_data = {
        "transcript_timestamps": payload.transcript_timestamps,
        "speech_rate_wpm": payload.speech_rate_wpm,
        "pause_count": payload.pause_count,
        "max_pause_ms": payload.max_pause_ms,
    }
    if payload.audio_url and not payload.transcript_timestamps:
        stt_data = _transcribe_audio(payload.audio_url, payload.duration_seconds)
        transcript = transcript or stt_data["transcript"]
    if not transcript:
        raise HTTPException(status_code=400, detail="未识别到转写文本，请检查录音或手动填写转写")
    return create_speaking_session(
        db,
        user,
        question,
        transcript,
        payload.duration_seconds,
        payload.audio_url,
        stt_data["transcript_timestamps"],
        stt_data["speech_rate_wpm"],
        stt_data["pause_count"],
        stt_data["max_pause_ms"],
    )


@router.get("/speaking/sessions", response_model=list[SpeakingSessionRead])
def list_speaking_practice_sessions(question_id: Optional[int] = None, db: Session = Depends(get_db)):
    user = get_default_user(db)
    query = db.query(SpeakingPracticeSession).filter(SpeakingPracticeSession.user_id == user.id)
    if question_id:
        query = query.filter(SpeakingPracticeSession.question_id == question_id)
    return query.order_by(SpeakingPracticeSession.created_at.desc(), SpeakingPracticeSession.id.desc()).limit(30).all()


@router.post("/coach/chat/stream")
def coach_chat_stream(payload: CoachMessage, db: Session = Depends(get_db)):
    user = get_default_user(db)
    user_id = user.id
    user_message = payload.message.strip()
    mode_marker = "[写作批改模式]\n" if payload.mode == "writing_correction" else ""
    image_marker = f"\n[写作图片附件] {payload.image_url}" if payload.image_url else ""
    agent_message = f"{mode_marker}{user_message}{image_marker}"
    if user_message:
        history_content = f"{user_message}\n[图片附件] {payload.image_url}" if payload.image_url else user_message
        db.add(CoachChatMessage(user_id=user_id, role="user", content=history_content))
        db.commit()

    def event_stream():
        stream_db = SessionLocal()
        chunks = []
        try:
            stream_user = stream_db.get(User, user_id)
            if not stream_user:
                yield f"data: {json.dumps({'delta': '用户不存在，请刷新页面后重试。'}, ensure_ascii=False)}\n\n"
                yield "data: [DONE]\n\n"
                return
            for chunk in stream_coach_graph(stream_db, stream_user, agent_message):
                chunks.append(chunk)
                yield f"data: {json.dumps({'delta': chunk}, ensure_ascii=False)}\n\n"
            reply = "".join(chunks).strip()
            if reply:
                stream_db.add(CoachChatMessage(user_id=user_id, role="coach", content=reply))
                stream_db.commit()
            yield "data: [DONE]\n\n"
        except Exception:
            stream_db.rollback()
            yield f"data: {json.dumps({'delta': 'AI 教练生成时出现异常，请稍后再试。'}, ensure_ascii=False)}\n\n"
            yield "data: [DONE]\n\n"
        finally:
            stream_db.close()

    return StreamingResponse(event_stream(), media_type="text/event-stream")

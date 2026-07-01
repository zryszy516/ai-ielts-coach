from datetime import date, datetime
from typing import List, Optional

from pydantic import BaseModel, Field


class UserBase(BaseModel):
    nickname: str = "雅思学习者"
    current_score: float = Field(default=5.5, ge=0, le=9)
    target_score: float = Field(default=7.0, ge=0, le=9)
    listening_score: float = Field(default=5.5, ge=0, le=9)
    reading_score: float = Field(default=5.5, ge=0, le=9)
    writing_score: float = Field(default=5.0, ge=0, le=9)
    speaking_score: float = Field(default=5.0, ge=0, le=9)
    daily_study_minutes: int = Field(default=90, ge=15, le=600)
    exam_date: Optional[date] = None
    weak_modules: str = "写作,口语"
    preferences: str = "偏好短时高专注训练，并希望获得可执行的反馈。"


class UserCreate(UserBase):
    pass


class UserUpdate(UserBase):
    pass


class UserRead(UserBase):
    id: int
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class ProgressSuggestionRead(BaseModel):
    module: str
    label: str
    current_score: Optional[float] = None
    suggested_score: Optional[float] = None
    should_update: bool
    confidence: str
    evidence: str
    reason: str


class ProgressAssessmentRead(BaseModel):
    suggestions: List[ProgressSuggestionRead]


class ProgressAssessmentApply(BaseModel):
    modules: List[str]


class ActionTemplateRead(BaseModel):
    id: int
    title: str
    module: str
    action_type: str
    description: str
    difficulty: str
    estimated_minutes: int
    material_type: str
    is_active: bool

    model_config = {"from_attributes": True}


class LearningMaterialCreate(BaseModel):
    title: str
    module: str
    material_type: str = "自定义资料"
    source: str = ""
    content: str
    is_active: bool = True


class MaterialChunkRead(BaseModel):
    id: int
    material_id: int
    chunk_index: int
    module: str
    title: str
    content: str
    keywords: str

    model_config = {"from_attributes": True}


class LearningMaterialRead(BaseModel):
    id: int
    title: str
    module: str
    material_type: str
    source: str
    content: str
    is_active: bool
    created_at: datetime
    chunks: List[MaterialChunkRead] = []

    model_config = {"from_attributes": True}


class StudyTaskRead(BaseModel):
    id: int
    user_id: int
    template_id: int
    title: str
    module: str
    description: str
    recommended_material: str
    estimated_minutes: int
    difficulty: str
    status: str
    planned_date: date
    started_at: Optional[datetime]
    completed_at: Optional[datetime]
    skipped_at: Optional[datetime]
    created_at: datetime

    model_config = {"from_attributes": True}


class TaskStatusUpdate(BaseModel):
    status: str


class TaskCompleteRequest(BaseModel):
    actual_minutes: int = Field(ge=1, le=600)
    accuracy: Optional[float] = Field(default=None, ge=0, le=100)
    quality_score: Optional[float] = Field(default=None, ge=0, le=10)
    error_tags: str = ""
    reflection: str = ""
    issues: str = ""


class StudyRecordRead(BaseModel):
    id: int
    user_id: int
    task_id: int
    module: str
    actual_minutes: int
    accuracy: Optional[float]
    quality_score: Optional[float]
    error_tags: str
    reflection: str
    issues: str
    ai_feedback: str
    completed_at: datetime

    model_config = {"from_attributes": True}


class LearningLogBase(BaseModel):
    title: str = "学习记录"
    module: str = "Writing"
    actual_minutes: Optional[int] = Field(default=None, ge=1, le=600)
    accuracy: Optional[float] = Field(default=None, ge=0, le=100)
    quality_score: Optional[float] = Field(default=None, ge=0, le=10)
    error_tags: str = ""
    reflection: str = ""
    issues: str = ""
    raw_note: str = ""
    ai_feedback: str = ""
    source: str = "manual"


class LearningLogCreate(LearningLogBase):
    pass


class LearningLogUpdate(LearningLogBase):
    pass


class LearningLogRead(LearningLogBase):
    id: int
    user_id: int
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class LearningLogExtractRequest(BaseModel):
    note: str


class VocabularyLogCreate(BaseModel):
    word_count: int = Field(default=0, ge=0, le=5000)
    note: str = ""
    log_date: Optional[date] = None


class VocabularyLogRead(BaseModel):
    id: int
    user_id: int
    word_count: int
    note: str
    log_date: date
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class VocabularyItemCreate(BaseModel):
    word: str
    meaning: str = ""
    example: str = ""
    source_note: str = ""


class VocabularyItemRead(BaseModel):
    id: int
    user_id: int
    word: str
    meaning: str
    example: str
    status: str
    source_note: str
    created_at: datetime
    mastered_at: Optional[datetime]

    model_config = {"from_attributes": True}


class VocabularyOverviewRead(BaseModel):
    total_words: int
    daily_logs: List[VocabularyLogRead]
    active_items: List[VocabularyItemRead]


class DashboardRead(BaseModel):
    user: UserRead
    today_task_count: int
    completed_today_count: int
    recent_minutes: int
    weak_modules: List[str]
    ai_suggestion: str
    daily_focus: dict


class AnalyticsRead(BaseModel):
    daily_minutes: List[dict]
    module_completion: List[dict]
    module_accuracy: List[dict]
    seven_day_activity: List[dict]
    ai_summary: str


class DailyFocusRead(BaseModel):
    id: int
    user_id: int
    focus_date: date
    module: str
    title: str
    status: str
    planned_minutes: int
    started_at: Optional[datetime]
    completed_at: Optional[datetime]
    interrupted_at: Optional[datetime]
    streak_days: int = 0
    week_completed_count: int = 0

    model_config = {"from_attributes": True}


class CoachMessage(BaseModel):
    message: str
    image_url: str = ""
    mode: str = "coach"


class CoachReply(BaseModel):
    reply: str


class CoachChatMessageRead(BaseModel):
    id: int
    user_id: int
    role: str
    content: str
    created_at: datetime

    model_config = {"from_attributes": True}


class SpeakingQuestionImport(BaseModel):
    source_title: str = "口语题库"
    content: str


class SpeakingQuestionPreviewItem(BaseModel):
    part: str = "Part 2"
    topic: str = "未分类"
    title: str = ""
    prompt: str
    cue_points: str = ""
    source_title: str = "口语题库"


class SpeakingQuestionPreviewRequest(SpeakingQuestionImport):
    pass


class SpeakingQuestionImportPreview(BaseModel):
    questions: List[SpeakingQuestionPreviewItem]


class SpeakingQuestionRead(BaseModel):
    id: int
    user_id: int
    part: str
    topic: str
    title: str
    prompt: str
    cue_points: str
    source_title: str
    status: str
    practice_count: int
    last_practiced_at: Optional[datetime]
    created_at: datetime

    model_config = {"from_attributes": True}


class SpeakingQuestionPageRead(BaseModel):
    items: List[SpeakingQuestionRead]
    total: int
    page: int
    page_size: int


class SpeakingSessionCreate(BaseModel):
    question_id: int
    transcript: str = ""
    transcript_timestamps: str = ""
    duration_seconds: int = Field(default=0, ge=0, le=1200)
    audio_url: str = ""
    speech_rate_wpm: Optional[float] = None
    pause_count: int = 0
    max_pause_ms: int = 0


class SpeakingTranscriptionRequest(BaseModel):
    audio_url: str
    duration_seconds: int = Field(default=0, ge=0, le=1200)


class SpeakingTranscriptionRead(BaseModel):
    transcript: str
    transcript_timestamps: str
    speech_rate_wpm: Optional[float]
    pause_count: int
    max_pause_ms: int


class SpeakingSessionRead(BaseModel):
    id: int
    user_id: int
    question_id: int
    audio_url: str
    transcript: str
    transcript_timestamps: str
    duration_seconds: int
    feedback: str
    fluency_score: Optional[float]
    coherence_score: Optional[float]
    lexical_score: Optional[float]
    grammar_score: Optional[float]
    speech_rate_wpm: Optional[float]
    pause_count: int
    max_pause_ms: int
    pronunciation_note: str
    issue_tags: str
    next_drill: str
    created_at: datetime
    question: SpeakingQuestionRead

    model_config = {"from_attributes": True}


class WritingCorrectionCreate(BaseModel):
    task_type: str = "Task 2"
    task_category: str = ""
    question_type: str = ""
    prompt: str
    image_url: str = ""
    essay: str


class WritingCorrectionRead(BaseModel):
    id: int
    user_id: int
    task_type: str
    task_category: str
    question_type: str
    prompt: str
    image_url: str
    essay: str
    estimated_band: Optional[float]
    task_response: str
    coherence_cohesion: str
    lexical_resource: str
    grammar_range_accuracy: str
    strengths: str
    issues: str
    improvement_plan: str
    rewrite_sample: str
    created_at: datetime

    model_config = {"from_attributes": True}

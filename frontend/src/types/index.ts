export type User = {
  id: number;
  nickname: string;
  current_score: number;
  target_score: number;
  listening_score: number;
  reading_score: number;
  writing_score: number;
  speaking_score: number;
  daily_study_minutes: number;
  exam_date?: string | null;
  weak_modules: string;
  preferences: string;
  created_at: string;
  updated_at: string;
};

export type ProgressSuggestion = {
  module: string;
  label: string;
  current_score?: number | null;
  suggested_score?: number | null;
  should_update: boolean;
  confidence: string;
  evidence: string;
  reason: string;
};

export type ProgressAssessment = {
  suggestions: ProgressSuggestion[];
};

export type DailyFocus = {
  id: number;
  user_id: number;
  focus_date: string;
  module: string;
  title: string;
  status: "not_started" | "in_progress" | "completed" | "interrupted";
  planned_minutes: number;
  started_at?: string | null;
  completed_at?: string | null;
  interrupted_at?: string | null;
  streak_days: number;
  week_completed_count: number;
};

export type StudyTask = {
  id: number;
  user_id: number;
  template_id: number;
  title: string;
  module: string;
  description: string;
  recommended_material: string;
  estimated_minutes: number;
  difficulty: string;
  status: "not_started" | "in_progress" | "completed" | "skipped";
  planned_date: string;
  started_at?: string | null;
  completed_at?: string | null;
  skipped_at?: string | null;
  created_at: string;
};

export type StudyRecord = {
  id: number;
  user_id: number;
  task_id: number;
  module: string;
  actual_minutes: number;
  accuracy?: number | null;
  quality_score?: number | null;
  error_tags: string;
  reflection: string;
  issues: string;
  ai_feedback: string;
  completed_at: string;
};

export type LearningLog = {
  id: number;
  user_id: number;
  title: string;
  module: string;
  actual_minutes?: number | null;
  accuracy?: number | null;
  quality_score?: number | null;
  error_tags: string;
  reflection: string;
  issues: string;
  raw_note: string;
  ai_feedback: string;
  source: string;
  created_at: string;
  updated_at: string;
};

export type MaterialChunk = {
  id: number;
  material_id: number;
  chunk_index: number;
  module: string;
  title: string;
  content: string;
  keywords: string;
};

export type LearningMaterial = {
  id: number;
  title: string;
  module: string;
  material_type: string;
  source: string;
  content: string;
  is_active: boolean;
  created_at: string;
  chunks: MaterialChunk[];
};

export type VocabularyLog = {
  id: number;
  user_id: number;
  word_count: number;
  note: string;
  log_date: string;
  created_at: string;
  updated_at: string;
};

export type VocabularyItem = {
  id: number;
  user_id: number;
  word: string;
  meaning: string;
  example: string;
  status: "active" | "mastered";
  source_note: string;
  created_at: string;
  mastered_at?: string | null;
};

export type VocabularyOverview = {
  total_words: number;
  daily_logs: VocabularyLog[];
  active_items: VocabularyItem[];
};

export type CoachChatMessage = {
  id: number;
  user_id: number;
  role: "user" | "coach";
  content: string;
  created_at: string;
};

export type SpeakingQuestion = {
  id: number;
  user_id: number;
  part: string;
  topic: string;
  title: string;
  prompt: string;
  cue_points: string;
  source_title: string;
  status: "not_practiced" | "practiced" | "needs_retry" | "mastered";
  practice_count: number;
  last_practiced_at?: string | null;
  created_at: string;
};

export type SpeakingQuestionPage = {
  items: SpeakingQuestion[];
  total: number;
  page: number;
  page_size: number;
};

export type SpeakingQuestionPreviewItem = {
  part: string;
  topic: string;
  title: string;
  prompt: string;
  cue_points: string;
  source_title: string;
};

export type SpeakingSession = {
  id: number;
  user_id: number;
  question_id: number;
  audio_url: string;
  transcript: string;
  transcript_timestamps: string;
  duration_seconds: number;
  feedback: string;
  fluency_score?: number | null;
  coherence_score?: number | null;
  lexical_score?: number | null;
  grammar_score?: number | null;
  speech_rate_wpm?: number | null;
  pause_count: number;
  max_pause_ms: number;
  pronunciation_note: string;
  issue_tags: string;
  next_drill: string;
  created_at: string;
  question: SpeakingQuestion;
};

export type SpeakingTranscription = {
  transcript: string;
  transcript_timestamps: string;
  speech_rate_wpm?: number | null;
  pause_count: number;
  max_pause_ms: number;
};

export type WritingCorrection = {
  id: number;
  user_id: number;
  task_type: string;
  task_category: string;
  question_type: string;
  prompt: string;
  image_url: string;
  essay: string;
  estimated_band?: number | null;
  task_response: string;
  coherence_cohesion: string;
  lexical_resource: string;
  grammar_range_accuracy: string;
  strengths: string;
  issues: string;
  improvement_plan: string;
  rewrite_sample: string;
  created_at: string;
};

export type Dashboard = {
  user: User;
  today_task_count: number;
  completed_today_count: number;
  recent_minutes: number;
  weak_modules: string[];
  ai_suggestion: string;
  daily_focus: DailyFocus;
};

export type Analytics = {
  daily_minutes: { date: string; minutes: number }[];
  module_completion: { module: string; count: number }[];
  module_accuracy: { module: string; accuracy: number }[];
  seven_day_activity: { date: string; minutes: number }[];
  ai_summary: string;
};

import axios from "axios";
import type {
  Analytics,
  CoachChatMessage,
  Dashboard,
  DailyFocus,
  LearningLog,
  LearningMaterial,
  ProgressAssessment,
  SpeakingQuestion,
  SpeakingQuestionPage,
  SpeakingQuestionPreviewItem,
  SpeakingSession,
  SpeakingTranscription,
  StudyRecord,
  StudyTask,
  User,
  VocabularyItem,
  VocabularyLog,
  VocabularyOverview,
  WritingCorrection
} from "../types";

export const API_BASE_URL = import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000/api";

const api = axios.create({
  baseURL: API_BASE_URL
});

export const client = {
  getDashboard: async () => (await api.get<Dashboard>("/dashboard")).data,
  getDailyFocus: async () => (await api.get<DailyFocus>("/daily-focus/today")).data,
  startDailyFocus: async () => (await api.post<DailyFocus>("/daily-focus/start")).data,
  completeDailyFocus: async () => (await api.post<DailyFocus>("/daily-focus/complete")).data,
  interruptDailyFocus: async () => (await api.post<DailyFocus>("/daily-focus/interrupt")).data,
  getProfile: async () => (await api.get<User>("/profile")).data,
  updateProfile: async (user: User) => (await api.put<User>(`/profile/${user.id}`, user)).data,
  getProfileAssessment: async () => (await api.get<ProgressAssessment>("/profile/assessment")).data,
  applyProfileAssessment: async (modules: string[]) =>
    (await api.post<User>("/profile/assessment/apply", { modules })).data,
  generateTasks: async () => (await api.post<StudyTask[]>("/tasks/generate")).data,
  getTasks: async () => (await api.get<StudyTask[]>("/tasks")).data,
  getTask: async (id: string) => (await api.get<StudyTask>(`/tasks/${id}`)).data,
  updateTaskStatus: async (id: number, status: StudyTask["status"]) =>
    (await api.patch<StudyTask>(`/tasks/${id}/status`, { status })).data,
  completeTask: async (
    id: number,
    payload: {
      actual_minutes: number;
      accuracy?: number;
      quality_score?: number;
      error_tags: string;
      reflection: string;
      issues: string;
    }
  ) => (await api.post<StudyRecord>(`/tasks/${id}/complete`, payload)).data,
  getRecords: async (params?: { module?: string; start_date?: string; end_date?: string }) =>
    (await api.get<StudyRecord[]>("/records", { params })).data,
  getLearningLogs: async (params?: { module?: string; log_date?: string }) =>
    (await api.get<LearningLog[]>("/learning-logs", { params })).data,
  getLearningLogDates: async (params?: { module?: string }) => (await api.get<string[]>("/learning-logs/dates", { params })).data,
  updateLearningLog: async (id: number, payload: Omit<LearningLog, "id" | "user_id" | "created_at" | "updated_at">) =>
    (await api.put<LearningLog>(`/learning-logs/${id}`, payload)).data,
  deleteLearningLog: async (id: number) => (await api.delete<{ deleted: number }>(`/learning-logs/${id}`)).data,
  deleteLearningLogs: async (params?: { scope?: string; module?: string }) =>
    (await api.delete<{ deleted: number }>("/learning-logs", { params })).data,
  extractLearningLog: async (note: string) => (await api.post<LearningLog>("/learning-logs/extract", { note })).data,
  getAnalytics: async () => (await api.get<Analytics>("/analytics")).data,
  askCoach: async (message: string) => (await api.post<{ reply: string }>("/coach/chat", { message })).data,
  getCoachMessages: async (params?: { chat_date?: string }) =>
    (await api.get<CoachChatMessage[]>("/coach/messages", { params })).data,
  getCoachMessageDates: async () => (await api.get<string[]>("/coach/messages/dates")).data,
  importSpeakingQuestions: async (payload: { source_title: string; content: string }) =>
    (await api.post<SpeakingQuestion[]>("/speaking/questions/import", payload)).data,
  previewSpeakingQuestions: async (payload: { source_title: string; content: string }) =>
    (await api.post<SpeakingQuestionPreviewItem[]>("/speaking/questions/preview", payload)).data,
  importSpeakingQuestionPreview: async (questions: SpeakingQuestionPreviewItem[]) =>
    (await api.post<SpeakingQuestion[]>("/speaking/questions/import-preview", { questions })).data,
  getSpeakingQuestions: async (params?: { part?: string; status?: string; page?: number; page_size?: number }) =>
    (await api.get<SpeakingQuestionPage>("/speaking/questions", { params })).data,
  recommendSpeakingQuestion: async (part?: string) =>
    (await api.get<SpeakingQuestion>("/speaking/questions/recommend", { params: part ? { part } : undefined })).data,
  uploadSpeakingAudio: async (file: Blob) => {
    const formData = new FormData();
    formData.append("file", file, "speaking.wav");
    return (await api.post<{ audio_url: string }>("/speaking/audio", formData)).data;
  },
  transcribeSpeakingAudio: async (payload: { audio_url: string; duration_seconds: number }) =>
    (await api.post<SpeakingTranscription>("/speaking/audio/transcribe", payload)).data,
  createSpeakingSession: async (payload: {
    question_id: number;
    transcript: string;
    transcript_timestamps?: string;
    duration_seconds: number;
    audio_url?: string;
    speech_rate_wpm?: number | null;
    pause_count?: number;
    max_pause_ms?: number;
  }) =>
    (await api.post<SpeakingSession>("/speaking/sessions", payload)).data,
  getSpeakingSessions: async (params?: { question_id?: number }) =>
    (await api.get<SpeakingSession[]>("/speaking/sessions", { params })).data,
  getMaterials: async (params?: { module?: string }) => (await api.get<LearningMaterial[]>("/materials", { params })).data,
  createMaterial: async (payload: {
    title: string;
    module: string;
    material_type: string;
    source: string;
    content: string;
    is_active?: boolean;
  }) => (await api.post<LearningMaterial>("/materials", payload)).data,
  getVocabularyOverview: async () => (await api.get<VocabularyOverview>("/vocabulary/overview")).data,
  addVocabularyLog: async (payload: { word_count: number; note?: string; log_date?: string }) =>
    (await api.post<VocabularyLog>("/vocabulary/logs", payload)).data,
  deleteVocabularyLog: async (id: number) =>
    (await api.delete<{ deleted: number; deleted_words: number }>(`/vocabulary/logs/${id}`)).data,
  addVocabularyItem: async (payload: { word: string; meaning?: string; example?: string; source_note?: string }) =>
    (await api.post<VocabularyItem>("/vocabulary/items", payload)).data,
  masterVocabularyItem: async (id: number) => (await api.patch<VocabularyItem>(`/vocabulary/items/${id}/mastered`)).data,
  getWritingCorrections: async (params?: { task_category?: string; question_type?: string }) =>
    (await api.get<WritingCorrection[]>("/writing-corrections", { params })).data,
  uploadWritingImage: async (file: File) => {
    const formData = new FormData();
    formData.append("file", file);
    return (await api.post<{ image_url: string }>("/writing-corrections/upload-image", formData)).data;
  },
  createWritingCorrection: async (payload: { task_type: string; task_category?: string; question_type?: string; prompt: string; image_url?: string; essay: string }) =>
    (await api.post<WritingCorrection>("/writing-corrections", payload)).data,
  deleteWritingCorrection: async (id: number) => (await api.delete<{ deleted: number }>(`/writing-corrections/${id}`)).data,
  streamCoach: async (message: string, onDelta: (delta: string) => void, imageUrl = "", mode = "coach") => {
    const response = await fetch(`${API_BASE_URL}/coach/chat/stream`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ message, image_url: imageUrl, mode })
    });
    if (!response.ok || !response.body) {
      throw new Error("AI stream request failed");
    }

    const reader = response.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";

    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      const events = buffer.split("\n\n");
      buffer = events.pop() ?? "";

      for (const event of events) {
        const line = event.split("\n").find((item) => item.startsWith("data:"));
        if (!line) continue;
        const data = line.replace(/^data:\s*/, "");
        if (data === "[DONE]") return;
        const parsed = JSON.parse(data) as { delta?: string };
        if (parsed.delta) onDelta(parsed.delta);
      }
    }
  }
};

export type ProcessingStage = 'idle' | 'listening' | 'recognizing' | 'thinking' | 'speaking'

export interface Message {
  id: string
  role: 'user' | 'assistant'
  text: string
  audioBase64?: string
  error?: boolean
  wrapUp?: boolean
}

export type Mode = 'text' | 'voice'

export interface DialogTextResponse {
  session_id: string
  reply: string
}

export interface DialogVoiceResponse {
  session_id: string
  user_transcript: string
  reply_text: string
  audio_base64: string
  error?: string | null
}

export type TopicMode = 'free_talk' | 'role_play' | 'description' | 'grammar'

export interface Topic {
  id: string
  mode: TopicMode
  title_ru: string
  title_en: string
  description_ru: string
  character: 'emma' | 'tom' | 'grace'
  target_grammar?: string | null
}

export interface StartSessionResponse {
  session_id: string
  starter: string
  topic: Topic
}

export interface RadarScores {
  vocabulary: number
  grammar: number
  fluency: number
  comprehension: number
}

export interface SessionInfo {
  id: string
  topic_id: string
  topic_title_ru?: string | null
  mode: string
  character: string
  created_at: string
  duration_sec: number
  radar_json?: string | null
  radar?: RadarScores | null
  comment?: string | null
  ended_at?: string | null
}

export interface MessageSchema {
  role: string
  content: string
  created_at: string
}

export interface ErrorItem {
  type: string
  original: string
  correction: string
  note: string
}

export interface NewWordItem {
  word: string
  translation: string
}

export interface EvaluationResult {
  radar: RadarScores
  errors: ErrorItem[]
  new_words: NewWordItem[]
  comment: string
}

export interface SessionDetail {
  session: SessionInfo
  topic?: Topic | null
  messages: MessageSchema[]
  errors: ErrorItem[]
  new_words: NewWordItem[]
}

export interface ProgressPoint {
  date: string
  overall: number
}

export interface StatsSummary {
  total_sessions: number
  total_minutes: number
  avg_overall: number | null
  avg_duration_sec: number | null
  last_session_at: string | null
  avg_radar: RadarScores | null
  progress: ProgressPoint[]
}
export interface Message {
  id: string
  role: 'user' | 'assistant'
  text: string
  audioBase64?: string
  error?: boolean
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

export interface SessionInfo {
  id: string
  topic_id: string
  mode: string
  character: string
  created_at: string
  duration_sec: number
}

export interface MessageSchema {
  role: string
  content: string
  created_at: string
}

export interface SessionDetail {
  session: SessionInfo
  topic?: Topic | null
  messages: MessageSchema[]
}
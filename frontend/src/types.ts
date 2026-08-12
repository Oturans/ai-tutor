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
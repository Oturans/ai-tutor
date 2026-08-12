import type { DialogTextResponse, DialogVoiceResponse } from '../types'

const API_BASE = '/api'

export async function sendText(sessionId: string, text: string): Promise<DialogTextResponse> {
  const res = await fetch(`${API_BASE}/dialog/message`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ session_id: sessionId, text }),
  })
  if (!res.ok) {
    const detail = await res.json().catch(() => ({}))
    throw new Error(detail.detail ?? 'Request failed')
  }
  return res.json()
}

export async function sendVoice(sessionId: string, audioBlob: Blob): Promise<DialogVoiceResponse> {
  const form = new FormData()
  form.append('session_id', sessionId)
  form.append('audio', audioBlob, 'audio.webm')

  const res = await fetch(`${API_BASE}/dialog/voice`, {
    method: 'POST',
    body: form,
  })
  if (!res.ok) {
    const detail = await res.json().catch(() => ({}))
    throw new Error(detail.detail ?? 'Request failed')
  }
  return res.json()
}
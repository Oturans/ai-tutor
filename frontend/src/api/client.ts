import type {
  DialogTextResponse,
  DialogVoiceResponse,
  SessionDetail,
  SessionInfo,
  StartSessionResponse,
  Topic,
} from '../types'

const API_BASE = '/api'

export async function getCatalog(): Promise<Topic[]> {
  const res = await fetch(`${API_BASE}/catalog`)
  if (!res.ok) throw new Error('Failed to load catalog')
  const data = await res.json()
  return data.topics
}

export async function startSession(topicId: string): Promise<StartSessionResponse> {
  const res = await fetch(`${API_BASE}/dialog/start`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ topic_id: topicId }),
  })
  if (!res.ok) {
    const detail = await res.json().catch(() => ({}))
    throw new Error(detail.detail ?? 'Failed to start session')
  }
  return res.json()
}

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

export async function wrapUp(sessionId: string): Promise<{ reply: string }> {
  const form = new FormData()
  form.append('session_id', sessionId)
  const res = await fetch(`${API_BASE}/dialog/wrap-up`, {
    method: 'POST',
    body: form,
  })
  if (!res.ok) throw new Error('Wrap-up failed')
  return res.json()
}

export async function getSessions(): Promise<SessionInfo[]> {
  const res = await fetch(`${API_BASE}/sessions`)
  if (!res.ok) throw new Error('Failed to load sessions')
  return res.json()
}

export async function getSessionDetail(sessionId: string): Promise<SessionDetail> {
  const res = await fetch(`${API_BASE}/sessions/${sessionId}`)
  if (!res.ok) throw new Error('Failed to load session')
  return res.json()
}
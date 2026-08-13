import type {
  DialogTextResponse,
  DialogVoiceResponse,
  EvaluationResult,
  ProgressPoint,
  SessionDetail,
  SessionInfo,
  StartSessionResponse,
  StatsSummary,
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

export async function endSession(sessionId: string): Promise<EvaluationResult> {
  const res = await fetch(`${API_BASE}/dialog/end`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ session_id: sessionId }),
  })
  if (!res.ok) {
    const detail = await res.json().catch(() => ({}))
    throw new Error(detail.detail ?? 'Failed to end session')
  }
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

export async function getStatsSummary(): Promise<StatsSummary> {
  const res = await fetch(`${API_BASE}/stats/summary`)
  if (!res.ok) throw new Error('Failed to load stats')
  const data = await res.json()
  return {
    total_sessions: data.total_sessions ?? 0,
    total_minutes: data.total_minutes ?? 0,
    avg_overall: data.avg_overall ?? null,
    avg_duration_sec: data.avg_duration_sec ?? null,
    last_session_at: data.last_session_at ?? null,
    avg_radar: data.avg_radar ?? null,
    progress: data.progress ?? [],
  }
}

export async function getStatsProgress(): Promise<ProgressPoint[]> {
  const res = await fetch(`${API_BASE}/stats/progress`)
  if (!res.ok) throw new Error('Failed to load progress')
  return res.json()
}
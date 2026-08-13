import type { Topic, SessionInfo, SessionDetail, EvaluationResult, StatsSummary, ProgressPoint } from '../types'

export const mockTopic: Topic = {
  id: 'ft_family',
  mode: 'free_talk',
  title_ru: 'Моя семья',
  title_en: 'My family',
  description_ru: 'Беседа о семье',
  character: 'emma',
}

export const mockRadar = {
  vocabulary: 60,
  grammar: 50,
  fluency: 70,
  comprehension: 80,
}

export const mockEvaluation: EvaluationResult = {
  radar: mockRadar,
  errors: [
    { type: 'grammar', original: 'I has', correction: 'I have', note: "verb 'have' for I" },
  ],
  new_words: [{ word: 'sister', translation: 'сестра' }],
  comment: 'Good job!',
}

export function createSessionInfo(overrides: Partial<SessionInfo> = {}): SessionInfo {
  return {
    id: 'session-1',
    topic_id: mockTopic.id,
    topic_title_ru: mockTopic.title_ru,
    mode: mockTopic.mode,
    character: mockTopic.character,
    created_at: '2026-08-13T10:00:00Z',
    duration_sec: 120,
    radar: mockRadar,
    comment: mockEvaluation.comment,
    ended_at: '2026-08-13T10:02:00Z',
    ...overrides,
  }
}

export const mockSessionDetail: SessionDetail = {
  session: createSessionInfo(),
  topic: mockTopic,
  messages: [
    { role: 'assistant', content: 'Hello!', created_at: '2026-08-13T10:00:01Z' },
    { role: 'user', content: 'I have a sister', created_at: '2026-08-13T10:00:30Z' },
  ],
  errors: mockEvaluation.errors,
  new_words: mockEvaluation.new_words,
}

export const mockStats: StatsSummary = {
  total_sessions: 2,
  total_minutes: 4,
  avg_overall: 65,
  avg_duration_sec: 120,
  last_session_at: '2026-08-13T10:02:00Z',
  avg_radar: mockRadar,
  progress: [
    { date: '2026-08-12T10:00:00Z', overall: 60 },
    { date: '2026-08-13T10:02:00Z', overall: 70 },
  ] as ProgressPoint[],
}

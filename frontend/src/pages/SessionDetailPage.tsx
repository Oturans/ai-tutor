import { useEffect, useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import { RadarChart } from '../components/RadarChart'
import { ErrorTable } from '../components/ErrorTable'
import { NewWordsList } from '../components/NewWordsList'
import { getSessionDetail, startSession } from '../api/client'
import type { Message, MessageSchema, SessionDetail } from '../types'

const CHARACTER_LABEL: Record<string, string> = {
  emma: 'Emma',
  tom: 'Tom',
  grace: 'Grace',
}

export function SessionDetailPage() {
  const { sessionId } = useParams<{ sessionId: string }>()
  const navigate = useNavigate()
  const [detail, setDetail] = useState<SessionDetail | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    if (!sessionId) return
    getSessionDetail(sessionId)
      .then((data) => {
        setDetail(data)
        setLoading(false)
      })
      .catch((err) => {
        setError(err.message)
        setLoading(false)
      })
  }, [sessionId])

  const handleRetry = async () => {
    if (!detail?.session.topic_id) return
    try {
      const data = await startSession(detail.session.topic_id)
      navigate(`/session/${data.session_id}`, {
        state: { starter: data.starter, topic: data.topic },
      })
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to start')
    }
  }

  if (loading) {
    return (
      <div className="page">
        <p className="page__subtitle">Загрузка...</p>
      </div>
    )
  }

  if (error || !detail) {
    return (
      <div className="page">
        <div className="page__error">{error ?? 'Сессия не найдена'}</div>
        <button className="btn" onClick={() => navigate('/history')}>
          Назад к истории
        </button>
      </div>
    )
  }

  const { session, messages, errors, new_words } = detail
  const overall = session.radar
    ? Math.round(
        (session.radar.vocabulary +
          session.radar.grammar +
          session.radar.fluency +
          session.radar.comprehension) /
          4
      )
    : null

  const chatMessages: Message[] = messages
    .filter((m: MessageSchema) => m.role === 'user' || m.role === 'assistant')
    .map((m: MessageSchema) => ({
      id: crypto.randomUUID(),
      role: m.role as 'user' | 'assistant',
      text: m.content,
    }))

  const characterName = CHARACTER_LABEL[session.character] ?? 'Teacher'
  const topicTitle = session.topic_title_ru ?? session.topic_id
  const formattedDate = new Date(session.created_at).toLocaleString('ru-RU')

  return (
    <div className="page result-page">
      <header className="page__header">
        <button className="app__back" onClick={() => navigate('/history')}>
          ←
        </button>
        <h1>{topicTitle}</h1>
        <p className="page__subtitle">
          {characterName} · {formattedDate}
        </p>
      </header>

      <div className="result-page__content">
        <div className="session-meta">
          <span>Длительность: {formatDuration(session.duration_sec)}</span>
          {overall !== null && (
            <span className="session-meta__score">Общий балл: {overall} / 100</span>
          )}
        </div>

        {!session.ended_at && (
          <div className="session-badge session-badge--unfinished">
            Сессия не завершена · оценка недоступна
          </div>
        )}

        {session.radar && (
          <div className="result-page__score result-page__score--detail">
            <div className="score-circle" style={{ '--score': overall ?? 0 } as React.CSSProperties}>
              <span className="score-circle__value">{overall ?? '-'}</span>
              <span className="score-circle__label">общий балл</span>
            </div>
            <RadarChart scores={session.radar} />
          </div>
        )}

        {session.comment && (
          <div className="result-comment">
            <strong>Комментарий:</strong> {session.comment}
          </div>
        )}

        {session.ended_at && <ErrorTable errors={errors} />}
        {session.ended_at && <NewWordsList words={new_words} />}

        <div className="result-section">
          <h3 className="result-section__title">Диалог</h3>
          <div className="chat chat--read-only">
            {chatMessages.map((msg) => (
              <div
                key={msg.id}
                className={`message message--${msg.role}`}
              >
                {msg.text}
              </div>
            ))}
          </div>
        </div>

        <div className="result-page__actions">
          <button className="btn btn--primary" onClick={handleRetry}>
            Попробовать снова
          </button>
          <button className="btn" onClick={() => navigate('/history')}>
            История
          </button>
          <button className="btn" onClick={() => navigate('/')}>
            На главную
          </button>
        </div>
      </div>
    </div>
  )
}

function formatDuration(sec: number) {
  if (!sec) return '0:00'
  const m = Math.floor(sec / 60)
  const s = String(sec % 60).padStart(2, '0')
  return `${m}:${s}`
}

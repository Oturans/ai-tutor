import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { getSessions } from '../api/client'
import type { SessionInfo } from '../types'

export function HistoryPage() {
  const navigate = useNavigate()
  const [sessions, setSessions] = useState<SessionInfo[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    getSessions()
      .then((data) => {
        setSessions(data)
        setLoading(false)
      })
      .catch((err) => {
        setError(err.message)
        setLoading(false)
      })
  }, [])

  const formatDuration = (sec: number) => {
    if (!sec) return '0:00'
    const m = Math.floor(sec / 60)
    const s = String(sec % 60).padStart(2, '0')
    return `${m}:${s}`
  }

  return (
    <div className="page history-page">
      <header className="page__header">
        <h1>История занятий</h1>
        <p className="page__subtitle">Прошлые сессии и прогресс</p>
      </header>

      {error && <div className="page__error">{error}</div>}

      <div className="history-page__list">
        {loading && <p className="history-page__empty">Загрузка...</p>}

        {!loading && sessions.length === 0 && (
          <p className="history-page__empty">Пока нет занятий. Время потренироваться!</p>
        )}

        {sessions.map((s) => {
          const overall = s.radar
            ? Math.round((s.radar.vocabulary + s.radar.grammar + s.radar.fluency + s.radar.comprehension) / 4)
            : null
          const isCompleted = s.ended_at !== null && s.radar !== null

          return (
            <button
              key={s.id}
              className="session-card"
              onClick={() => navigate(isCompleted ? `/session/${s.id}/detail` : `/session/${s.id}`)}
            >
              <div className="session-card__row">
                <span className="session-card__topic">{s.topic_title_ru ?? s.topic_id}</span>
                <span className="session-card__duration">{formatDuration(s.duration_sec)}</span>
              </div>
              <div className="session-card__row">
                <span className="session-card__meta">
                  {new Date(s.created_at).toLocaleDateString('ru-RU')}
                  {!isCompleted && (
                    <span className="session-card__badge session-card__badge--active">активная</span>
                  )}
                </span>
                {overall !== null && (
                  <span className="session-card__score">{overall} / 100</span>
                )}
              </div>
            </button>
          )
        })}
      </div>

      <div className="history-page__footer">
        <button className="btn" onClick={() => navigate('/')}>На главную</button>
      </div>
    </div>
  )
}
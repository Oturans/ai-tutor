import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import {
  Area,
  AreaChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { RadarChart } from '../components/RadarChart'
import { getStatsSummary } from '../api/client'
import type { RadarScores } from '../types'

export function StatsPage() {
  const navigate = useNavigate()
  const [stats, setStats] = useState<{
    total_sessions: number
    total_minutes: number
    avg_overall: number | null
    avg_duration_sec: number | null
    last_session_at: string | null
    avg_radar: RadarScores | null
    progress: { date: string; overall: number }[]
  } | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    getStatsSummary()
      .then((data) => {
        setStats(data)
        setLoading(false)
      })
      .catch((err) => {
        setError(err.message)
        setLoading(false)
      })
  }, [])

  const formatDate = (iso: string) =>
    new Date(iso).toLocaleDateString('ru-RU', { day: 'numeric', month: 'short' })

  const progressData = stats?.progress.map((p) => ({
    date: formatDate(p.date),
    overall: p.overall,
  })) ?? []

  return (
    <div className="page stats-page">
      <header className="page__header">
        <h1>Статистика</h1>
        <p className="page__subtitle">Общий прогресс за всё время</p>
      </header>

      {error && <div className="page__error">{error}</div>}

      <div className="stats-page__content">
        {loading && <p className="stats-page__empty">Загрузка...</p>}

        {stats && (
          <>
            <div className="stats-cards">
              <div className="stats-card">
                <span className="stats-card__value">{stats.total_sessions}</span>
                <span className="stats-card__label">занятий</span>
              </div>
              <div className="stats-card">
                <span className="stats-card__value">{stats.total_minutes}</span>
                <span className="stats-card__label">минут практики</span>
              </div>
              <div className="stats-card">
                <span className="stats-card__value">{stats.avg_overall ?? '-'}</span>
                <span className="stats-card__label">средний балл</span>
              </div>
              <div className="stats-card">
                <span className="stats-card__value">{formatDuration(stats.avg_duration_sec)}</span>
                <span className="stats-card__label">средняя длительность</span>
              </div>
            </div>

            {stats.last_session_at && (
              <p className="stats-page__last">
                Последнее занятие: {new Date(stats.last_session_at).toLocaleDateString('ru-RU')}
              </p>
            )}

            {progressData.length > 1 && (
              <div className="stats-page__chart">
                <h3 className="result-section__title">Динамика общего балла</h3>
                <div className="chart-container">
                  <ResponsiveContainer width="100%" height={200}>
                    <AreaChart data={progressData}>
                      <defs>
                        <linearGradient id="colorOverall" x1="0" y1="0" x2="0" y2="1">
                          <stop offset="5%" stopColor="var(--primary)" stopOpacity={0.3} />
                          <stop offset="95%" stopColor="var(--primary)" stopOpacity={0} />
                        </linearGradient>
                      </defs>
                      <CartesianGrid stroke="var(--surface-hover)" vertical={false} />
                      <XAxis
                        dataKey="date"
                        tick={{ fill: 'var(--text-muted)', fontSize: 11 }}
                        stroke="var(--surface-hover)"
                      />
                      <YAxis
                        domain={[0, 100]}
                        tick={{ fill: 'var(--text-muted)', fontSize: 11 }}
                        stroke="var(--surface-hover)"
                      />
                      <Tooltip
                        contentStyle={{
                          background: 'var(--surface)',
                          border: '1px solid var(--surface-hover)',
                          borderRadius: 8,
                          color: 'var(--text)',
                        }}
                      />
                      <Area
                        type="monotone"
                        dataKey="overall"
                        stroke="var(--primary)"
                        fillOpacity={1}
                        fill="url(#colorOverall)"
                      />
                    </AreaChart>
                  </ResponsiveContainer>
                </div>
              </div>
            )}

            {stats.avg_radar && (
              <div className="stats-page__radar">
                <h3 className="result-section__title">Средние показатели</h3>
                <RadarChart scores={stats.avg_radar} />
              </div>
            )}
          </>
        )}

        {!loading && stats?.total_sessions === 0 && (
          <p className="stats-page__empty">Нет данных. Начни первое занятие!</p>
        )}
      </div>

      <div className="stats-page__footer">
        <button className="btn" onClick={() => navigate('/')}>На главную</button>
      </div>
    </div>
  )
}

function formatDuration(sec: number | null) {
  if (sec === null || sec === 0) return '0:00'
  const m = Math.floor(sec / 60)
  const s = String(sec % 60).padStart(2, '0')
  return `${m}:${s}`
}

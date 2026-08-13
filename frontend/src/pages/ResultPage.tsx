import { useEffect, useState } from 'react'
import { useLocation, useNavigate } from 'react-router-dom'
import { RadarChart } from '../components/RadarChart'
import { ErrorTable } from '../components/ErrorTable'
import { NewWordsList } from '../components/NewWordsList'
import type { EvaluationResult, Topic } from '../types'

interface LocationState {
  result?: EvaluationResult
  topic?: Topic
}

export function ResultPage() {
  const navigate = useNavigate()
  const location = useLocation()
  const state = location.state as LocationState | null
  const [result, setResult] = useState<EvaluationResult | null>(state?.result ?? null)

  useEffect(() => {
    if (!state?.result) {
      const saved = sessionStorage.getItem('ai-tutor-last-result')
      if (saved) {
        try {
          setResult(JSON.parse(saved))
        } catch {
          // ignore
        }
      }
    }
  }, [state])

  useEffect(() => {
    if (result) {
      sessionStorage.setItem('ai-tutor-last-result', JSON.stringify(result))
    }
  }, [result])

  if (!result) {
    return (
      <div className="page">
        <div className="page__error">Результат не найден</div>
        <button className="btn" onClick={() => navigate('/')}>На главную</button>
      </div>
    )
  }

  const overall = Math.round(
    (result.radar.vocabulary +
      result.radar.grammar +
      result.radar.fluency +
      result.radar.comprehension) / 4
  )

  return (
    <div className="page result-page">
      <header className="page__header">
        <h1>Результаты занятия</h1>
        <p className="page__subtitle">Твой прогресс и рекомендации</p>
      </header>

      <div className="result-page__content">
        <div className="result-page__score">
          <div className="score-circle" style={{ '--score': overall } as React.CSSProperties}>
            <span className="score-circle__value">{overall}</span>
            <span className="score-circle__label">общий балл</span>
          </div>
          <RadarChart scores={result.radar} />
        </div>

        {result.comment && (
          <div className="result-comment">
            <strong>Комментарий:</strong> {result.comment}
          </div>
        )}

        <ErrorTable errors={result.errors} />
        <NewWordsList words={result.new_words} />

        <div className="result-page__actions">
          <button className="btn btn--primary" onClick={() => navigate('/history')}>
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
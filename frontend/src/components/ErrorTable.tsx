import type { ErrorItem } from '../types'

interface ErrorTableProps {
  errors: ErrorItem[]
}

const TYPE_LABELS: Record<string, string> = {
  grammar: 'Грамматика',
  vocabulary: 'Словарь',
  word_order: 'Порядок слов',
  pronunciation: 'Произношение',
}

const TYPE_COLORS: Record<string, string> = {
  grammar: '#ff8a8a',
  vocabulary: '#7ee787',
  word_order: '#ffd166',
  pronunciation: '#6c5ce7',
}

export function ErrorTable({ errors }: ErrorTableProps) {
  if (!errors.length) {
    return (
      <div className="result-section">
        <h3 className="result-section__title">Ошибки</h3>
        <p className="result-section__empty">Ошибок не найдено — отличная работа!</p>
      </div>
    )
  }

  const grouped = errors.reduce<Record<string, ErrorItem[]>>((acc, e) => {
    const key = e.type || 'other'
    if (!acc[key]) acc[key] = []
    acc[key].push(e)
    return acc
  }, {})

  const groups = Object.entries(grouped)

  return (
    <div className="result-section">
      <h3 className="result-section__title">Ошибки ({errors.length})</h3>
      <div className="error-list">
        {groups.map(([type, items]) => (
          <div key={type} className="error-group">
            <div
              className="error-group__title"
              style={{ color: TYPE_COLORS[type] || 'var(--text-muted)' }}
            >
              {TYPE_LABELS[type] || type}
              <span className="error-group__count">{items.length}</span>
            </div>
            {items.map((e, idx) => (
              <div key={idx} className="error-card">
                <div className="error-card__row">
                  <span className="error-card__wrong">{e.original}</span>
                  <span className="error-card__arrow">→</span>
                  <span className="error-card__correct">{e.correction}</span>
                </div>
                <p className="error-card__note">{e.note}</p>
              </div>
            ))}
          </div>
        ))}
      </div>
    </div>
  )
}
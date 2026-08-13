import type { NewWordItem } from '../types'

interface NewWordsListProps {
  words: NewWordItem[]
}

export function NewWordsList({ words }: NewWordsListProps) {
  if (!words.length) {
    return null
  }

  return (
    <div className="result-section">
      <h3 className="result-section__title">Новые слова ({words.length})</h3>
      <div className="word-list">
        {words.map((w, idx) => (
          <div key={idx} className="word-card">
            <span className="word-card__en">{w.word}</span>
            <span className="word-card__divider">—</span>
            <span className="word-card__ru">{w.translation}</span>
          </div>
        ))}
      </div>
    </div>
  )
}
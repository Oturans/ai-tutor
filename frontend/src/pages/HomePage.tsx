import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { ModeTabs, type FilterMode } from '../components/ModeTabs'
import { TopicCard } from '../components/TopicCard'
import { getCatalog, startSession } from '../api/client'
import type { Topic } from '../types'

export function HomePage() {
  const navigate = useNavigate()
  const [topics, setTopics] = useState<Topic[]>([])
  const [filter, setFilter] = useState<FilterMode>('all')
  const [loadingTopic, setLoadingTopic] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    getCatalog()
      .then(setTopics)
      .catch((err) => setError(err.message))
  }, [])

  const filtered = filter === 'all' ? topics : topics.filter((t) => t.mode === filter)

  const handleSelect = async (topic: Topic) => {
    setLoadingTopic(topic.id)
    setError(null)
    try {
      const data = await startSession(topic.id)
      navigate(`/session/${data.session_id}`, {
        state: { starter: data.starter, topic: data.topic },
      })
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to start')
      setLoadingTopic(null)
    }
  }

  return (
    <div className="page">
      <header className="page__header">
        <h1>AI English Tutor</h1>
        <p className="page__subtitle">Выберите тему для разговора</p>
        <div className="page__nav">
          <button className="btn" onClick={() => navigate('/history')}>История</button>
          <button className="btn" onClick={() => navigate('/stats')}>Статистика</button>
        </div>
      </header>

      {error && <div className="page__error">{error}</div>}

      <ModeTabs active={filter} onChange={setFilter} />

      <div className="topic-grid">
        {filtered.map((topic) => (
          <TopicCard
            key={topic.id}
            topic={topic}
            onClick={() => handleSelect(topic)}
            loading={loadingTopic === topic.id}
          />
        ))}
      </div>
    </div>
  )
}
import type { Topic } from '../types'

interface TopicCardProps {
  topic: Topic
  onClick: () => void
  loading?: boolean
}

const CHARACTER_LABEL: Record<string, string> = {
  emma: 'Emma',
  tom: 'Tom',
  grace: 'Grace',
}

const MODE_LABEL: Record<string, string> = {
  free_talk: 'Free talk',
  role_play: 'Role-play',
  description: 'Description',
  grammar: 'Grammar',
}

export function TopicCard({ topic, onClick, loading }: TopicCardProps) {
  return (
    <button
      className={`topic-card ${loading ? 'topic-card--loading' : ''}`}
      onClick={onClick}
      disabled={loading}
    >
      <div className="topic-card__mode">{MODE_LABEL[topic.mode] || topic.mode}</div>
      <div className="topic-card__title">{topic.title_ru}</div>
      <div className="topic-card__desc">{topic.description_ru}</div>
      <div className="topic-card__footer">
        <span className="topic-card__character">{CHARACTER_LABEL[topic.character] || topic.character}</span>
        {topic.target_grammar && <span className="topic-card__grammar">{topic.target_grammar}</span>}
      </div>
    </button>
  )
}
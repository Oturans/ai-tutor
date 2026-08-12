import type { TopicMode } from '../types'

type FilterMode = 'all' | TopicMode

interface ModeTabsProps {
  active: FilterMode
  onChange: (mode: FilterMode) => void
}

const TABS: { key: FilterMode; label: string }[] = [
  { key: 'all', label: 'Все' },
  { key: 'free_talk', label: 'Free talk' },
  { key: 'role_play', label: 'Role-play' },
  { key: 'description', label: 'Description' },
  { key: 'grammar', label: 'Grammar' },
]

export function ModeTabs({ active, onChange }: ModeTabsProps) {
  return (
    <div className="mode-tabs">
      {TABS.map((tab) => (
        <button
          key={tab.key}
          className={active === tab.key ? 'mode-tabs__btn mode-tabs__btn--active' : 'mode-tabs__btn'}
          onClick={() => onChange(tab.key)}
        >
          {tab.label}
        </button>
      ))}
    </div>
  )
}

export type { FilterMode }
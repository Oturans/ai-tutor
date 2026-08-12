import type { Mode } from '../types'

interface ModeToggleProps {
  mode: Mode
  onChange: (mode: Mode) => void
}

export function ModeToggle({ mode, onChange }: ModeToggleProps) {
  return (
    <div className="mode-toggle">
      <button
        className={mode === 'text' ? 'mode-toggle__btn mode-toggle__btn--active' : 'mode-toggle__btn'}
        onClick={() => onChange('text')}
      >
        Text
      </button>
      <button
        className={mode === 'voice' ? 'mode-toggle__btn mode-toggle__btn--active' : 'mode-toggle__btn'}
        onClick={() => onChange('voice')}
      >
        Voice
      </button>
    </div>
  )
}
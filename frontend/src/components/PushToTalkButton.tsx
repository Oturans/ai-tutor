import { useRef, useState } from 'react'
import { useRecorder } from '../hooks/useRecorder'
import type { ProcessingStage } from '../types'

interface PushToTalkButtonProps {
  onRecordComplete: (blob: Blob) => void
  disabled: boolean
  stage: ProcessingStage
}

const STAGE_LABELS: Record<ProcessingStage, string> = {
  idle: 'Hold to speak',
  listening: 'Listening…',
  recognizing: 'Recognizing…',
  thinking: 'Thinking…',
  speaking: 'Speaking…',
}

const STAGE_ICONS: Record<ProcessingStage, string> = {
  idle: '🎤',
  listening: '🔴',
  recognizing: '⏳',
  thinking: '💭',
  speaking: '🔊',
}

export function PushToTalkButton({ onRecordComplete, disabled, stage }: PushToTalkButtonProps) {
  const { isRecording, error, start, stop } = useRecorder()
  const [active, setActive] = useState(false)
  const recordingRef = useRef(false)

  const isBusy = stage !== 'idle'

  const handleDown = async () => {
    if (disabled || isBusy) return
    setActive(true)
    recordingRef.current = true
    await start()
  }

  const handleUp = async () => {
    if (!recordingRef.current) return
    recordingRef.current = false
    setActive(false)
    const blob = await stop()
    if (blob.size > 0) onRecordComplete(blob)
  }

  const label = isRecording ? STAGE_LABELS.listening : STAGE_LABELS[stage]
  const icon = isRecording ? STAGE_ICONS.listening : STAGE_ICONS[stage]
  const className = `ptt-button ${active ? 'ptt-button--active' : ''} ${isBusy ? 'ptt-button--processing' : ''}`

  return (
    <div className="ptt-wrapper">
      <button
        className={className}
        onMouseDown={handleDown}
        onMouseUp={handleUp}
        onMouseLeave={handleUp}
        onTouchStart={handleDown}
        onTouchEnd={handleUp}
        disabled={disabled || isBusy}
      >
        {icon} {label}
      </button>
      {error && <div className="ptt-error">{error}</div>}
    </div>
  )
}
import { useRef, useState } from 'react'
import { useRecorder } from '../hooks/useRecorder'

interface PushToTalkButtonProps {
  onRecordComplete: (blob: Blob) => void
  disabled: boolean
  isProcessing: boolean
}

export function PushToTalkButton({ onRecordComplete, disabled, isProcessing }: PushToTalkButtonProps) {
  const { isRecording, error, start, stop } = useRecorder()
  const [active, setActive] = useState(false)
  const recordingRef = useRef(false)

  const handleDown = async () => {
    if (disabled || isProcessing) return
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

  const label = isProcessing ? 'Processing…' : isRecording ? 'Recording…' : 'Hold to speak'
  const className = `ptt-button ${active ? 'ptt-button--active' : ''} ${isProcessing ? 'ptt-button--processing' : ''}`

  return (
    <div className="ptt-wrapper">
      <button
        className={className}
        onMouseDown={handleDown}
        onMouseUp={handleUp}
        onMouseLeave={handleUp}
        onTouchStart={handleDown}
        onTouchEnd={handleUp}
        disabled={disabled || isProcessing}
      >
        🎤 {label}
      </button>
      {error && <div className="ptt-error">{error}</div>}
    </div>
  )
}
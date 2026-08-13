import { useEffect, useRef, useState } from 'react'

interface SessionTimerProps {
  onWrapUp: () => void
  wrapUpTriggered?: boolean
}

const WRAP_UP_SEC = 240 // 4 minutes

export function SessionTimer({ onWrapUp, wrapUpTriggered }: SessionTimerProps) {
  const [elapsed, setElapsed] = useState(0)
  const triggeredRef = useRef(false)

  useEffect(() => {
    const interval = setInterval(() => {
      setElapsed((prev) => prev + 1)
    }, 1000)
    return () => clearInterval(interval)
  }, [])

  useEffect(() => {
    if (elapsed >= WRAP_UP_SEC && !triggeredRef.current && !wrapUpTriggered) {
      triggeredRef.current = true
      onWrapUp()
    }
  }, [elapsed, onWrapUp, wrapUpTriggered])

  const mins = Math.floor(elapsed / 60)
  const secs = elapsed % 60
  const isOver = elapsed >= WRAP_UP_SEC

  return (
    <div className={`session-timer ${isOver ? 'session-timer--over' : ''}`}>
      {mins}:{secs.toString().padStart(2, '0')}
    </div>
  )
}
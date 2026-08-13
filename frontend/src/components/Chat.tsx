import { useEffect, useRef } from 'react'
import type { Message } from '../types'

interface ChatProps {
  messages: Message[]
}

export function Chat({ messages }: ChatProps) {
  const endRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages])

  const playAudio = (base64: string) => {
    const audio = new Audio(`data:audio/wav;base64,${base64}`)
    audio.play()
  }

  return (
    <div className="chat">
      {messages.map((msg) => (
        <div key={msg.id} className={`message message--${msg.role} ${msg.error ? 'message--error' : ''} ${msg.wrapUp ? 'message--wrap-up' : ''}`}>
          <div className="message__text">{msg.text}</div>
          {msg.audioBase64 && (
            <button className="message__play" onClick={() => playAudio(msg.audioBase64!)}>
              ▶ Play
            </button>
          )}
        </div>
      ))}
      <div ref={endRef} />
    </div>
  )
}
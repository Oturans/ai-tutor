import { useEffect, useRef, useState } from 'react'
import { Chat } from './components/Chat'
import { MessageInput } from './components/MessageInput'
import { PushToTalkButton } from './components/PushToTalkButton'
import { ModeToggle } from './components/ModeToggle'
import { sendText, sendVoice } from './api/client'
import type { Message, Mode } from './types'

const STORAGE_SESSION = 'ai-tutor-session-id'
const STORAGE_MODE = 'ai-tutor-mode'

function getOrCreateSessionId(): string {
  let id = localStorage.getItem(STORAGE_SESSION)
  if (!id) {
    id = crypto.randomUUID()
    localStorage.setItem(STORAGE_SESSION, id)
  }
  return id
}

export default function App() {
  const [messages, setMessages] = useState<Message[]>([])
  const [mode, setMode] = useState<Mode>(() => (localStorage.getItem(STORAGE_MODE) as Mode) || 'voice')
  const [isProcessing, setIsProcessing] = useState(false)
  const sessionIdRef = useRef(getOrCreateSessionId())

  useEffect(() => {
    localStorage.setItem(STORAGE_MODE, mode)
  }, [mode])

  const addMessage = (msg: Omit<Message, 'id'>) => {
    setMessages((prev) => [...prev, { ...msg, id: crypto.randomUUID() }])
  }

  const handleSendText = async (text: string) => {
    addMessage({ role: 'user', text })
    setIsProcessing(true)
    try {
      const data = await sendText(sessionIdRef.current, text)
      addMessage({ role: 'assistant', text: data.reply })
    } catch (err) {
      addMessage({ role: 'assistant', text: `Error: ${err instanceof Error ? err.message : 'unknown'}`, error: true })
    } finally {
      setIsProcessing(false)
    }
  }

  const handleSendVoice = async (blob: Blob) => {
    setIsProcessing(true)
    try {
      const data = await sendVoice(sessionIdRef.current, blob)
      if (data.error || (!data.user_transcript && !data.reply_text)) {
        addMessage({ role: 'assistant', text: data.error ?? 'Could not recognize speech', error: true })
        return
      }
      addMessage({ role: 'user', text: data.user_transcript })
      addMessage({ role: 'assistant', text: data.reply_text, audioBase64: data.audio_base64 || undefined })
      if (data.audio_base64) {
        const audio = new Audio(`data:audio/wav;base64,${data.audio_base64}`)
        audio.play()
      }
    } catch (err) {
      addMessage({ role: 'assistant', text: `Error: ${err instanceof Error ? err.message : 'unknown'}`, error: true })
    } finally {
      setIsProcessing(false)
    }
  }

  return (
    <div className="app">
      <header className="app__header">
        <h1>AI English Tutor</h1>
        <p className="app__subtitle">Emma · Free talk · My family</p>
      </header>

      <Chat messages={messages} />

      <footer className="app__footer">
        <ModeToggle mode={mode} onChange={setMode} />
        {mode === 'text' ? (
          <MessageInput onSend={handleSendText} disabled={isProcessing} />
        ) : (
          <PushToTalkButton onRecordComplete={handleSendVoice} disabled={false} isProcessing={isProcessing} />
        )}
      </footer>
    </div>
  )
}
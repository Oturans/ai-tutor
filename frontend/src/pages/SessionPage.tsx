import { useEffect, useRef, useState } from 'react'
import { useLocation, useNavigate, useParams } from 'react-router-dom'
import { Chat } from '../components/Chat'
import { MessageInput } from '../components/MessageInput'
import { PushToTalkButton } from '../components/PushToTalkButton'
import { ModeToggle } from '../components/ModeToggle'
import { SessionTimer } from '../components/SessionTimer'
import { sendText, sendVoice, getSessionDetail, wrapUp, endSession } from '../api/client'
import type { EvaluationResult, Message, MessageSchema, Mode, ProcessingStage, Topic } from '../types'

interface LocationState {
  starter?: string
  topic?: Topic
}

const CHARACTER_LABEL: Record<string, string> = {
  emma: 'Emma',
  tom: 'Tom',
  grace: 'Grace',
}

export function SessionPage() {
  const { sessionId } = useParams<{ sessionId: string }>()
  const location = useLocation()
  const navigate = useNavigate()
  const locationState = location.state as LocationState | null

  const [messages, setMessages] = useState<Message[]>([])
  const [mode, setMode] = useState<Mode>(() => (localStorage.getItem('ai-tutor-mode') as Mode) || 'voice')
  const [processingStage, setProcessingStage] = useState<ProcessingStage>('idle')
  const [topic, setTopic] = useState<Topic | null>(locationState?.topic ?? null)
  const [error, setError] = useState<string | null>(null)
  const [wrapUpTriggered, setWrapUpTriggered] = useState(false)
  const [ending, setEnding] = useState(false)
  const loadedRef = useRef(false)

  const isProcessing = processingStage !== 'idle'

  useEffect(() => {
    localStorage.setItem('ai-tutor-mode', mode)
  }, [mode])

  useEffect(() => {
    if (!sessionId || loadedRef.current) return
    loadedRef.current = true

    if (locationState?.starter) {
      setMessages([{
        id: crypto.randomUUID(),
        role: 'assistant',
        text: locationState.starter,
      }])
      return
    }

    getSessionDetail(sessionId)
      .then((data) => {
        setTopic(data.topic ?? null)
        const restored: Message[] = data.messages
          .filter((m: MessageSchema) => m.role !== 'system')
          .map((m: MessageSchema) => ({
            id: crypto.randomUUID(),
            role: m.role as 'user' | 'assistant',
            text: m.content,
          }))
        setMessages(restored)
      })
      .catch(() => setError('Session not found'))
  }, [sessionId, locationState])

  const addMessage = (msg: Omit<Message, 'id'>) => {
    setMessages((prev) => [...prev, { ...msg, id: crypto.randomUUID() }])
  }

  const handleSendText = async (text: string) => {
    if (!sessionId) return
    addMessage({ role: 'user', text })
    setProcessingStage('thinking')
    try {
      const data = await sendText(sessionId, text)
      addMessage({ role: 'assistant', text: data.reply })
    } catch (err) {
      addMessage({ role: 'assistant', text: `Error: ${err instanceof Error ? err.message : 'unknown'}`, error: true })
    } finally {
      setProcessingStage('idle')
    }
  }

  const handleSendVoice = async (blob: Blob) => {
    if (!sessionId) return
    setProcessingStage('recognizing')
    try {
      const data = await sendVoice(sessionId, blob)
      if (data.error || (!data.user_transcript && !data.reply_text)) {
        addMessage({ role: 'assistant', text: data.error ?? 'Could not recognize speech', error: true })
        return
      }
      setProcessingStage('thinking')
      addMessage({ role: 'user', text: data.user_transcript })
      setProcessingStage('speaking')
      addMessage({ role: 'assistant', text: data.reply_text, audioBase64: data.audio_base64 || undefined })
      if (data.audio_base64) {
        const audio = new Audio(`data:audio/wav;base64,${data.audio_base64}`)
        try {
          await audio.play()
        } catch (playErr) {
          console.warn('Audio playback failed:', playErr)
        }
      }
    } catch (err) {
      addMessage({ role: 'assistant', text: `Error: ${err instanceof Error ? err.message : 'unknown'}`, error: true })
    } finally {
      setProcessingStage('idle')
    }
  }

  const handleWrapUp = async () => {
    if (!sessionId || wrapUpTriggered) return
    setWrapUpTriggered(true)
    try {
      const data = await wrapUp(sessionId)
      addMessage({ role: 'assistant', text: data.reply, wrapUp: true })
    } catch {
      // silent fail
    }
  }

  const handleEnd = async () => {
    if (!sessionId || ending) return
    if (!window.confirm('Завершить занятие? Результат будет сохранён в истории.')) {
      return
    }
    setEnding(true)
    try {
      if (!wrapUpTriggered) {
        setWrapUpTriggered(true)
        const wrapData = await wrapUp(sessionId)
        addMessage({ role: 'assistant', text: wrapData.reply, wrapUp: true })
      }
      const result: EvaluationResult = await endSession(sessionId)
      navigate(`/result/${sessionId}`, { state: { result, topic } })
    } catch {
      setEnding(false)
    }
  }

  if (error) {
    return (
      <div className="page">
        <div className="page__error">{error}</div>
        <button className="btn" onClick={() => navigate('/')}>На главную</button>
      </div>
    )
  }

  const characterName = topic ? CHARACTER_LABEL[topic.character] : 'Teacher'
  const topicTitle = topic ? topic.title_ru : ''

  return (
    <div className="app">
      <header className="app__header">
        <div className="app__header-row">
          <button className="app__back" onClick={() => navigate('/')}>←</button>
          <div>
            <h1>{characterName}</h1>
            <p className="app__subtitle">{topicTitle}</p>
          </div>
          <SessionTimer onWrapUp={handleWrapUp} wrapUpTriggered={wrapUpTriggered} />
        </div>
      </header>

      <Chat messages={messages} />

      <footer className="app__footer">
        <div className="app__footer-row">
          <ModeToggle mode={mode} onChange={setMode} />
          <button className="btn btn--end" onClick={handleEnd} disabled={isProcessing || ending}>
            {ending ? 'Завершение...' : 'Завершить'}
          </button>
        </div>
        {mode === 'text' ? (
          <MessageInput onSend={handleSendText} disabled={isProcessing} />
        ) : (
          <PushToTalkButton onRecordComplete={handleSendVoice} disabled={isProcessing} stage={processingStage} />
        )}
      </footer>
    </div>
  )
}
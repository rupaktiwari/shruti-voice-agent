import { useEffect, useRef, useState } from 'react'
import type { FormEvent } from 'react'
import {
  Mic,
  Plus,
  Send,
  Square,
  Volume2,
  MessageCircle,
  LoaderCircle,
  X,
  Check,
} from 'lucide-react'
import {
  converse,
  getConversation,
  getThreads,
  synthesizeSpeech,
  transcribeAudio,
  type ConversationThread,
  type ConversationTurn,
} from './api'
import { useRecorder } from './useRecorder'

function newThreadId() {
  return `raag-${crypto.randomUUID()}`
}

function App() {
  const [threadId, setThreadId] = useState(() => newThreadId())
  const [threads, setThreads] = useState<ConversationThread[]>([])
  const [messages, setMessages] = useState<ConversationTurn[]>([])
  const [typedMessage, setTypedMessage] = useState('')
  const [pendingTranscript, setPendingTranscript] = useState('')
  const [isSending, setIsSending] = useState(false)
  const [error, setError] = useState('')
  const [autoSpeak, setAutoSpeak] = useState(true)
  const [sidebarOpen, setSidebarOpen] = useState(false)
  const bottomRef = useRef<HTMLDivElement>(null)

  async function refreshThreads() {
    try {
      setThreads(await getThreads())
    } catch {
      setThreads([])
    }
  }

  useEffect(() => {
    refreshThreads()
  }, [])

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages, pendingTranscript, isSending])

  async function playReply(text: string) {
    const url = await synthesizeSpeech(text)
    const audio = new Audio(url)
    await audio.play()
  }

  async function sendMessage(transcript: string) {
    const clean = transcript.trim()
    if (!clean || isSending) return

    setPendingTranscript('')
    setError('')
    setIsSending(true)
    setMessages((current) => [...current, { role: 'user', content: clean }])

    try {
      const result = await converse(clean, threadId)
      setMessages((current) => [
        ...current,
        {
          role: 'assistant',
          content: result.answer,
          route: result.route,
          citations: result.citations,
        },
      ])
      if (autoSpeak) await playReply(result.answer)
      await refreshThreads()
    } catch (sendError) {
      setError(sendError instanceof Error ? sendError.message : 'Something went wrong')
    } finally {
      setIsSending(false)
    }
  }

  async function handleRecording(blob: Blob) {
    setError('')
    try {
      const transcript = await transcribeAudio(blob)
      if (transcript) setPendingTranscript(transcript)
      else setError('I did not hear any speech. Please try again.')
    } catch (recordingError) {
      setError(recordingError instanceof Error ? recordingError.message : 'Recording failed')
    }
  }

  const recorder = useRecorder(handleRecording)

  async function submitTyped(event: FormEvent) {
    event.preventDefault()
    const transcript = typedMessage
    setTypedMessage('')
    await sendMessage(transcript)
  }

  function startNewConversation() {
    setThreadId(newThreadId())
    setMessages([])
    setPendingTranscript('')
    setError('')
    setSidebarOpen(false)
  }

  async function openThread(thread: ConversationThread) {
    try {
      setThreadId(thread.thread_id)
      setMessages(await getConversation(thread.thread_id))
      setPendingTranscript('')
      setSidebarOpen(false)
    } catch {
      setError('Could not open that conversation')
    }
  }

  return (
    <main className="h-screen overflow-hidden text-slate-100">
      {sidebarOpen && (
        <button
          aria-label="Close conversation panel"
          className="fixed inset-0 z-40 bg-black/60 lg:hidden"
          onClick={() => setSidebarOpen(false)}
        />
      )}

      <aside
        className={`fixed inset-y-0 left-0 z-50 flex w-[280px] flex-col border-r border-white/8 bg-[#100d20]/95 px-4 py-5 backdrop-blur-xl transition-transform lg:static lg:w-[260px] lg:translate-x-0 ${
          sidebarOpen ? 'translate-x-0' : '-translate-x-full'
        }`}
      >
        <div className="mb-6 flex items-center justify-between">
          <div>
            <p className="text-[11px] font-semibold uppercase tracking-[0.28em] text-violet-300">Hotel Raag</p>
            <h1 className="mt-1 text-lg font-semibold text-white">Hotel Concierge</h1>
          </div>
          <button
            aria-label="Close"
            className="rounded-full p-2 text-slate-400 lg:hidden"
            onClick={() => setSidebarOpen(false)}
          >
            <X size={18} />
          </button>
        </div>

        <button
          onClick={startNewConversation}
          className="mb-5 flex h-11 items-center justify-center gap-2 rounded-xl bg-violet-600 px-4 text-sm font-semibold text-white shadow-[0_12px_30px_rgba(124,58,237,0.25)] transition hover:bg-violet-500"
        >
          <Plus size={17} />
          New conversation
        </button>

        <label className="mb-5 flex items-center justify-between rounded-xl border border-white/8 bg-white/[0.03] px-3 py-2.5 text-sm text-slate-300">
          Speak replies
          <input
            type="checkbox"
            checked={autoSpeak}
            onChange={(event) => setAutoSpeak(event.target.checked)}
            className="h-4 w-4 accent-violet-500"
          />
        </label>

        <div className="mb-3 text-xs font-semibold uppercase tracking-[0.18em] text-slate-500">
          Recent conversations
        </div>
        <div className="space-y-1 overflow-y-auto pr-1">
          {threads.map((thread) => (
            <button
              key={thread.thread_id}
              onClick={() => openThread(thread)}
              className={`flex w-full items-center gap-3 rounded-lg px-3 py-2.5 text-left text-sm transition ${
                thread.thread_id === threadId
                  ? 'bg-violet-500/15 text-violet-100'
                  : 'text-slate-400 hover:bg-white/5 hover:text-slate-200'
              }`}
            >
              <MessageCircle size={15} className="shrink-0" />
              <span className="truncate">{thread.title || 'New conversation'}</span>
            </button>
          ))}
        </div>
      </aside>

      <section className="absolute inset-y-0 left-0 right-0 flex flex-col lg:left-[260px]">
        <header className="flex h-[72px] items-center justify-between border-b border-white/8 px-4 lg:px-8">
          <button
            className="rounded-lg border border-white/10 p-2 text-slate-300 lg:hidden"
            aria-label="Open conversations"
            onClick={() => setSidebarOpen(true)}
          >
            <MessageCircle size={18} />
          </button>
          <div className="mx-auto text-center lg:mx-0 lg:text-left">
            <h2 className="text-base font-semibold text-white">Shruti</h2>
            <p className="text-xs text-emerald-400">Hotel Raag Concierge</p>
          </div>
          <div className="hidden rounded-full border border-white/8 px-3 py-1.5 text-xs text-slate-400 sm:block">
            Online
          </div>
        </header>

        <div className="flex-1 overflow-y-auto px-4 py-6 lg:px-10">
          <div className="mx-auto max-w-3xl space-y-5">
            {messages.length === 0 && (
              <div className="mx-auto mt-16 max-w-xl text-center">
                <div className="mx-auto mb-5 flex h-16 w-16 items-center justify-center rounded-full bg-violet-500/15 ring-1 ring-violet-400/20">
                  <MessageCircle size={28} className="text-violet-300" />
                </div>
                <h2 className="text-2xl font-semibold text-white">Welcome to Hotel Raag</h2>
                <p className="mt-2 text-sm leading-6 text-slate-400">
                  Ask about hotel services, rooms, dining, policies, or make a room booking.
                </p>
              </div>
            )}

            {messages.map((message, index) => (
              <div
                key={`${message.role}-${index}`}
                className={`flex ${message.role === 'user' ? 'justify-end' : 'justify-start'}`}
              >
                <div
                  className={`max-w-[82%] rounded-2xl px-4 py-3 text-sm leading-6 ${
                    message.role === 'user'
                      ? 'rounded-br-md bg-violet-600 text-white'
                      : 'rounded-bl-md border border-white/8 bg-white/[0.055] text-slate-100'
                  }`}
                >
                  <p className="whitespace-pre-wrap">{message.content}</p>
                  {message.role === 'assistant' && (
                    <div className="mt-2 flex items-center gap-3">
                      {message.route && (
                        <span className="text-[10px] uppercase tracking-wider text-slate-500">
                          {message.route.replaceAll('_', ' ')}
                        </span>
                      )}
                      <button
                        aria-label="Listen"
                        onClick={() => playReply(message.content).catch(() => setError('Could not play audio'))}
                        className="rounded-full p-1.5 text-slate-400 transition hover:bg-white/8 hover:text-violet-300"
                      >
                        <Volume2 size={15} />
                      </button>
                    </div>
                  )}
                  {message.citations && message.citations.length > 0 && (
                    <details className="mt-2 border-t border-white/8 pt-2">
                      <summary className="cursor-pointer text-xs text-violet-300">Sources</summary>
                      {message.citations.map((citation, citationIndex) => (
                        <div key={citationIndex} className="mt-2 text-xs text-slate-400">
                          <p className="font-medium text-slate-300">
                            {citation.filename} · chunk {citation.chunk_index}
                          </p>
                          <p className="mt-1">{citation.text}</p>
                        </div>
                      ))}
                    </details>
                  )}
                </div>
              </div>
            ))}

            {pendingTranscript && (
              <div className="rounded-2xl border border-violet-400/20 bg-violet-500/[0.07] p-4">
                <p className="text-xs font-semibold uppercase tracking-wider text-violet-300">
                  Check transcription
                </p>
                <p className="mt-2 text-sm text-slate-200">{pendingTranscript}</p>
                <div className="mt-3 flex gap-2">
                  <button
                    onClick={() => sendMessage(pendingTranscript)}
                    className="flex items-center gap-2 rounded-lg bg-violet-600 px-3 py-2 text-sm font-semibold"
                  >
                    <Check size={16} /> Send
                  </button>
                  <button
                    onClick={() => setPendingTranscript('')}
                    className="flex items-center gap-2 rounded-lg border border-white/10 px-3 py-2 text-sm"
                  >
                    <X size={16} /> Discard
                  </button>
                </div>
              </div>
            )}

            {isSending && (
              <div className="flex items-center gap-2 text-sm text-slate-400">
                <LoaderCircle size={16} className="animate-spin" />
                Shruti is thinking…
              </div>
            )}
            {error && (
              <div className="rounded-xl border border-red-400/20 bg-red-400/10 px-4 py-3 text-sm text-red-200">
                {error}
              </div>
            )}
            <div ref={bottomRef} />
          </div>
        </div>

        <footer className="border-t border-white/8 px-4 py-4 lg:px-8">
          <div className="mx-auto max-w-3xl">
            <form
              onSubmit={submitTyped}
              className="flex items-end gap-2 rounded-2xl border border-white/10 bg-white/[0.055] p-2"
            >
              <input
                value={typedMessage}
                onChange={(event) => setTypedMessage(event.target.value)}
                placeholder="Type a message to Hotel Raag concierge"
                className="min-h-11 min-w-0 flex-1 bg-transparent px-3 text-sm text-white outline-none placeholder:text-slate-500"
              />
              <button
                type="button"
                onMouseDown={(event) => event.preventDefault()}
                onClick={() => (recorder.isRecording ? recorder.stop() : recorder.start().catch((reason) => setError(reason.message)))}
                className={`flex h-11 w-11 shrink-0 items-center justify-center rounded-xl transition ${
                  recorder.isRecording
                    ? 'bg-red-500 text-white'
                    : 'bg-white/8 text-violet-300 hover:bg-violet-500/20'
                }`}
                aria-label={recorder.isRecording ? 'Stop recording' : 'Start recording'}
              >
                {recorder.isProcessing ? (
                  <LoaderCircle size={20} className="animate-spin" />
                ) : recorder.isRecording ? (
                  <Square size={18} fill="currentColor" />
                ) : (
                  <Mic size={20} />
                )}
              </button>
              <button
                type="submit"
                disabled={!typedMessage.trim() || isSending}
                className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-violet-600 text-white transition hover:bg-violet-500 disabled:cursor-not-allowed disabled:opacity-40"
                aria-label="Send message"
              >
                <Send size={19} />
              </button>
            </form>
          </div>
        </footer>
      </section>
    </main>
  )
}

export default App

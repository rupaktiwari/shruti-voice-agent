const API_URL = import.meta.env.VITE_API_URL ?? 'http://127.0.0.1:8000'

export type ConversationTurn = {
  role: 'user' | 'assistant'
  content: string
  route?: string
  citations?: Citation[]
}

export type Citation = {
  filename: string
  chunk_index: number
  text: string
  document_id?: number
  score?: number
}

export type ConversationThread = {
  thread_id: string
  title: string
  updated_at: number
}

export type ConverseResponse = {
  answer: string
  route: string
  citations: Citation[]
}

export function plainText(text: string): string {
  return text
    .replace(/```[^`]*```/g, (match) => match.replace(/```/g, ''))
    .replace(/`([^`]*)`/g, '$1')
    .replace(/\[([^\]]+)\]\([^)]+\)/g, '$1')
    .replace(/\*\*([^*]+)\*\*/g, '$1')
    .replace(/__([^_]+)__/g, '$1')
    .replace(/(^|[^*])\*([^*\n]+)\*(?!\*)/g, '$1$2')
    .replace(/(^|[^_])_([^_\n]+)_(?!_)/g, '$1$2')
    .replace(/^#{1,6}\s*/gm, '')
    .replace(/^\s*[-+]\s+/gm, '')
    .replace(/^\s*\d+[.)]\s+/gm, '')
    .replace(/[ \t]+\n/g, '\n')
    .replace(/\n{3,}/g, '\n\n')
    .trim()
}

export async function getThreads(): Promise<ConversationThread[]> {
  const response = await fetch(`${API_URL}/conversations`)
  if (!response.ok) throw new Error('Could not load conversations')
  return response.json()
}

export async function getConversation(threadId: string): Promise<ConversationTurn[]> {
  const response = await fetch(`${API_URL}/conversations/${encodeURIComponent(threadId)}`)
  if (!response.ok) throw new Error('Could not load conversation')
  const turns = await response.json() as ConversationTurn[]
  return turns.map((turn) => ({
    ...turn,
    content: turn.role === 'assistant' ? plainText(turn.content) : turn.content,
  }))
}

export async function converse(
  transcript: string,
  threadId: string,
): Promise<ConverseResponse> {
  const response = await fetch(`${API_URL}/converse`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ transcript, thread_id: threadId }),
  })
  if (!response.ok) throw new Error('Shruti could not process your message')
  const result = await response.json() as ConverseResponse
  return { ...result, answer: plainText(result.answer) }
}

export async function transcribeAudio(blob: Blob): Promise<string> {
  const form = new FormData()
  form.append('file', blob, 'voice-message.webm')
  const response = await fetch(`${API_URL}/transcribe`, {
    method: 'POST',
    body: form,
  })
  if (!response.ok) throw new Error('Could not transcribe your recording')
  const data = await response.json()
  return data.transcription?.trim() ?? ''
}

export async function synthesizeSpeech(text: string): Promise<string> {
  const response = await fetch(`${API_URL}/tts`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ text: plainText(text) }),
  })
  if (!response.ok) throw new Error('Could not synthesize speech')
  const blob = await response.blob()
  return URL.createObjectURL(blob)
}

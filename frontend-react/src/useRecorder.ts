import { useRef, useState } from 'react'

export function useRecorder(onRecording: (blob: Blob) => Promise<void>) {
  const recorderRef = useRef<MediaRecorder | null>(null)
  const chunksRef = useRef<Blob[]>([])
  const [isRecording, setIsRecording] = useState(false)
  const [isProcessing, setIsProcessing] = useState(false)

  async function start() {
    if (!navigator.mediaDevices?.getUserMedia) {
      throw new Error('Microphone recording is not supported by this browser')
    }

    const stream = await navigator.mediaDevices.getUserMedia({ audio: true })
    const preferredType = ['audio/webm;codecs=opus', 'audio/webm', 'audio/mp4']
      .find((type) => MediaRecorder.isTypeSupported(type))

    const recorder = preferredType
      ? new MediaRecorder(stream, { mimeType: preferredType })
      : new MediaRecorder(stream)

    chunksRef.current = []
    recorderRef.current = recorder
    recorder.ondataavailable = (event) => {
      if (event.data.size > 0) chunksRef.current.push(event.data)
    }
    recorder.onstop = async () => {
      stream.getTracks().forEach((track) => track.stop())
      const blob = new Blob(chunksRef.current, {
        type: recorder.mimeType || 'audio/webm',
      })
      if (blob.size > 0) {
        setIsProcessing(true)
        await onRecording(blob)
        setIsProcessing(false)
      }
    }

    recorder.start()
    setIsRecording(true)
  }

  function stop() {
    if (recorderRef.current?.state === 'recording') {
      recorderRef.current.stop()
      setIsRecording(false)
    }
  }

  return { isRecording, isProcessing, start, stop }
}

import { useCallback, useEffect, useMemo, useRef, useState } from 'react'

/**
 * Browser Web Speech API hook for Text-to-Speech (TTS) and Speech-to-Text (STT).
 */
export function useSpeechVoice() {
  const ttsSupported =
    typeof window !== 'undefined' && 'speechSynthesis' in window
  const SpeechRecognitionCtor =
    typeof window !== 'undefined'
      ? window.SpeechRecognition || window.webkitSpeechRecognition
      : null
  const sttSupported = Boolean(SpeechRecognitionCtor)

  const [isSpeaking, setIsSpeaking] = useState(false)
  const [isListening, setIsListening] = useState(false)
  const [interimTranscript, setInterimTranscript] = useState('')
  const [voiceError, setVoiceError] = useState('')

  const recognitionRef = useRef(null)
  const speakTimerRef = useRef(null)
  const onFinalTranscriptRef = useRef(null)

  const stopSpeaking = useCallback(() => {
    if (speakTimerRef.current) {
      window.clearTimeout(speakTimerRef.current)
      speakTimerRef.current = null
    }
    if (ttsSupported) {
      window.speechSynthesis.cancel()
    }
    setIsSpeaking(false)
  }, [ttsSupported])

  const speak = useCallback(
    (text) => {
      if (!ttsSupported || !text) return
      stopSpeaking()

      // Small delay after cancel() avoids Chrome's silent-TTS bug.
      speakTimerRef.current = window.setTimeout(() => {
        const utterance = new SpeechSynthesisUtterance(text)
        const voices = window.speechSynthesis.getVoices?.() || []
        const preferredVoice =
          voices.find((v) => v.lang?.startsWith('en-IN')) ||
          voices.find((v) => v.lang?.startsWith('en'))
        if (preferredVoice) {
          utterance.voice = preferredVoice
          utterance.lang = preferredVoice.lang
        } else {
          utterance.lang = 'en-US'
        }
        utterance.rate = 1.0
        utterance.onstart = () => setIsSpeaking(true)
        utterance.onend = () => setIsSpeaking(false)
        utterance.onerror = () => setIsSpeaking(false)

        window.speechSynthesis.resume?.()
        window.speechSynthesis.speak(utterance)
      }, 60)
    },
    [ttsSupported, stopSpeaking],
  )

  const stopListening = useCallback(() => {
    if (recognitionRef.current) {
      try {
        recognitionRef.current.abort()
      } catch {
        // Ignore abort errors if recognition already stopped.
      }
      recognitionRef.current = null
    }
    setIsListening(false)
    setInterimTranscript('')
  }, [])

  const launchRecognition = useCallback(
    (lang, continuous, allowRetry) => {
      if (!SpeechRecognitionCtor) return

      const recognition = new SpeechRecognitionCtor()
      recognition.continuous = continuous
      recognition.interimResults = true
      recognition.lang = lang

      let retried = false

      recognition.onstart = () => {
        setVoiceError('')
        setIsListening(true)
      }

      recognition.onresult = (event) => {
        let finalText = ''
        let interimText = ''
        for (let i = event.resultIndex; i < event.results.length; i += 1) {
          const transcript = event.results[i][0]?.transcript || ''
          if (event.results[i].isFinal) {
            finalText += transcript
          } else {
            interimText += transcript
          }
        }
        setInterimTranscript(interimText.trim())
        if (finalText.trim() && onFinalTranscriptRef.current) {
          onFinalTranscriptRef.current(finalText.trim())
        }
      }

      recognition.onerror = (event) => {
        if (event.error === 'aborted') {
          setIsListening(false)
          setInterimTranscript('')
          return
        }

        if (event.error === 'network' && allowRetry && !retried) {
          retried = true
          recognitionRef.current = null
          window.setTimeout(() => {
            launchRecognition('en-US', false, false)
          }, 150)
          return
        }

        if (event.error === 'network') {
          setVoiceError(
            'Browser speech service is unreachable ("network"). Note: Brave/Electron browsers and restricted campus proxies block cloud speech recognition — use Google Chrome or Microsoft Edge on an open network, or type your answer below.',
          )
        } else if (event.error === 'not-allowed' || event.error === 'service-not-allowed') {
          setVoiceError(
            'Microphone permission denied. Allow mic access in browser settings or type your answer below.',
          )
        } else if (event.error === 'no-speech') {
          setVoiceError('No speech detected. Click "Answer by Voice" and speak clearly, or type below.')
        } else {
          setVoiceError(`Voice input error: ${event.error}`)
        }
        setIsListening(false)
        setInterimTranscript('')
      }

      recognition.onend = () => {
        if (!retried) {
          setIsListening(false)
          setInterimTranscript('')
          recognitionRef.current = null
        }
      }

      recognitionRef.current = recognition
      recognition.start()
    },
    [SpeechRecognitionCtor],
  )

  const startListening = useCallback(
    (onFinalChunk) => {
      if (!SpeechRecognitionCtor) {
        setVoiceError('Speech recognition is not supported in this browser.')
        return
      }
      setVoiceError('')
      stopSpeaking()
      stopListening()
      onFinalTranscriptRef.current = onFinalChunk

      window.setTimeout(() => {
        launchRecognition('en-IN', true, true)
      }, 80)
    },
    [SpeechRecognitionCtor, launchRecognition, stopListening, stopSpeaking],
  )

  useEffect(() => {
    return () => {
      stopSpeaking()
      stopListening()
    }
  }, [stopSpeaking, stopListening])

  return useMemo(
    () => ({
      ttsSupported,
      sttSupported,
      isSpeaking,
      isListening,
      interimTranscript,
      voiceError,
      speak,
      stopSpeaking,
      startListening,
      stopListening,
    }),
    [
      ttsSupported,
      sttSupported,
      isSpeaking,
      isListening,
      interimTranscript,
      voiceError,
      speak,
      stopSpeaking,
      startListening,
      stopListening,
    ],
  )
}

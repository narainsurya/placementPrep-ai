import { useEffect, useRef, useState } from 'react'
import {
  advanceInterviewSession,
  fetchInterviewOptions,
  requestInterviewFollowUp,
  startInterviewSession,
  submitInterviewAnswer,
} from '../api/client'
import { useAuth } from '../context/AuthContext'
import { useSpeechVoice } from '../hooks/useSpeechVoice'
import { InterviewReportView, RubricBar } from './InterviewReportView'

export function MockInterviewRoom({ onSessionCompleted }) {
  const { token } = useAuth()
  const voice = useSpeechVoice()

  const [options, setOptions] = useState({
    companies: [],
    domains: [],
    difficulties: ['Mixed', 'Easy', 'Medium', 'Hard'],
  })
  const [config, setConfig] = useState({
    mode: 'combined',
    company_name: '',
    domain: '',
    difficulty: 'Mixed',
    num_questions: 5,
  })
  const [autoSpeak, setAutoSpeak] = useState(true)

  const [session, setSession] = useState(null)
  const [answerText, setAnswerText] = useState('')
  const [isSubmitting, setIsSubmitting] = useState(false)
  const [errorMessage, setErrorMessage] = useState('')
  const lastSpokenTurnIdRef = useRef(null)

  useEffect(() => {
    let cancelled = false
    fetchInterviewOptions(token)
      .then((data) => {
        if (!cancelled) setOptions(data)
      })
      .catch((err) => {
        if (!cancelled) setErrorMessage(err.message)
      })
    return () => {
      cancelled = true
    }
  }, [token])

  const currentTurn = session?.current_turn || null

  const { speak } = voice

  // Automatically read aloud new questions when autoSpeak is enabled.
  useEffect(() => {
    if (
      autoSpeak &&
      session?.status === 'in_progress' &&
      currentTurn &&
      !currentTurn.evaluation &&
      lastSpokenTurnIdRef.current !== currentTurn.turn_id
    ) {
      lastSpokenTurnIdRef.current = currentTurn.turn_id
      speak(currentTurn.question_text)
    }
  }, [autoSpeak, currentTurn, session?.status, speak])

  async function handleStart(event) {
    event.preventDefault()
    setErrorMessage('')
    setIsSubmitting(true)
    try {
      const payload = {
        mode: config.mode,
        company_name:
          config.mode === 'domain' || !config.company_name
            ? null
            : config.company_name,
        domain:
          config.mode === 'company' || !config.domain ? null : config.domain,
        difficulty: config.difficulty,
        num_questions: Number(config.num_questions),
      }
      const created = await startInterviewSession(token, payload)
      setSession(created)
      setAnswerText('')
      lastSpokenTurnIdRef.current = null
    } catch (err) {
      setErrorMessage(err.message || 'Failed to start interview session.')
    } finally {
      setIsSubmitting(false)
    }
  }

  async function handleSubmitAnswer(event) {
    event.preventDefault()
    if (!currentTurn || answerText.trim().length < 2 || isSubmitting) return

    voice.stopListening()
    voice.stopSpeaking()
    setErrorMessage('')
    setIsSubmitting(true)
    try {
      const updated = await submitInterviewAnswer(
        token,
        session.session_id,
        currentTurn.turn_id,
        answerText,
      )
      setSession(updated)
    } catch (err) {
      setErrorMessage(err.message || 'Failed to evaluate answer.')
    } finally {
      setIsSubmitting(false)
    }
  }

  async function handleFollowUp() {
    if (!session || isSubmitting) return
    voice.stopListening()
    setErrorMessage('')
    setIsSubmitting(true)
    try {
      const updated = await requestInterviewFollowUp(token, session.session_id)
      setSession(updated)
      setAnswerText('')
    } catch (err) {
      setErrorMessage(err.message || 'Could not start follow-up turn.')
    } finally {
      setIsSubmitting(false)
    }
  }

  async function handleNextOrFinish() {
    if (!session || isSubmitting) return
    voice.stopListening()
    voice.stopSpeaking()
    setErrorMessage('')
    setIsSubmitting(true)
    try {
      const updated = await advanceInterviewSession(token, session.session_id)
      setSession(updated)
      setAnswerText('')
      if (updated.status === 'completed') {
        onSessionCompleted?.()
      }
    } catch (err) {
      setErrorMessage(err.message || 'Could not advance interview.')
    } finally {
      setIsSubmitting(false)
    }
  }

  function handleReset() {
    voice.stopListening()
    voice.stopSpeaking()
    setSession(null)
    setAnswerText('')
    setErrorMessage('')
    lastSpokenTurnIdRef.current = null
  }

  if (session?.status === 'completed' && session.report) {
    return (
      <InterviewReportView
        report={session.report}
        turns={session.turns}
        onReset={handleReset}
      />
    )
  }

  if (!session) {
    return (
      <section className="rounded-2xl border border-slate-800 bg-slate-900/75 p-6 shadow-xl">
        <div className="flex flex-wrap items-center justify-between gap-4 border-b border-slate-800 pb-4">
          <div>
            <p className="text-xs font-semibold uppercase tracking-widest text-emerald-400">
              AI Mock Interview Simulator
            </p>
            <h2 className="mt-1 text-xl font-bold text-white">
              Configure Practice Interview
            </h2>
            <p className="mt-1 text-xs text-slate-400">
              Questions are drawn first from your 742 anonymized AMCS placement
              records, with AI practice fallback for sparse topics.
            </p>
          </div>
          <label className="inline-flex cursor-pointer items-center gap-2 rounded-lg border border-slate-800 bg-slate-950 px-3 py-2 text-xs text-slate-300">
            <input
              type="checkbox"
              checked={autoSpeak}
              onChange={(e) => setAutoSpeak(e.target.checked)}
              className="h-3.5 w-3.5 rounded border-slate-700 bg-slate-950 text-emerald-500"
            />
            Read questions aloud (TTS)
          </label>
        </div>

        {errorMessage && (
          <div className="mt-4 rounded-xl border border-rose-500/30 bg-rose-950/40 p-3 text-xs text-rose-200">
            {errorMessage}
          </div>
        )}

        <form onSubmit={handleStart} className="mt-6 space-y-5">
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            <label className="flex flex-col gap-1.5">
              <span className="text-xs font-medium text-slate-300">
                Interview Mode
              </span>
              <select
                value={config.mode}
                onChange={(e) =>
                  setConfig((prev) => ({ ...prev, mode: e.target.value }))
                }
                className="rounded-xl border border-slate-700 bg-slate-950 px-3 py-2.5 text-sm text-white outline-none focus:border-emerald-500"
              >
                <option value="combined">Company + Domain</option>
                <option value="company">Company-Specific</option>
                <option value="domain">Technical Domain</option>
                <option value="mixed">Mixed Practice</option>
              </select>
            </label>

            {config.mode !== 'domain' && (
              <label className="flex flex-col gap-1.5">
                <span className="text-xs font-medium text-slate-300">
                  Target Company
                </span>
                <select
                  value={config.company_name}
                  onChange={(e) =>
                    setConfig((prev) => ({
                      ...prev,
                      company_name: e.target.value,
                    }))
                  }
                  className="rounded-xl border border-slate-700 bg-slate-950 px-3 py-2.5 text-sm text-white outline-none focus:border-emerald-500"
                >
                  <option value="">Any Company</option>
                  {options.companies.map((c) => (
                    <option key={c} value={c}>
                      {c}
                    </option>
                  ))}
                </select>
              </label>
            )}

            {config.mode !== 'company' && (
              <label className="flex flex-col gap-1.5">
                <span className="text-xs font-medium text-slate-300">
                  Technical Domain
                </span>
                <select
                  value={config.domain}
                  onChange={(e) =>
                    setConfig((prev) => ({ ...prev, domain: e.target.value }))
                  }
                  className="rounded-xl border border-slate-700 bg-slate-950 px-3 py-2.5 text-sm text-white outline-none focus:border-emerald-500"
                >
                  <option value="">All Domains</option>
                  {options.domains.map((d) => (
                    <option key={d} value={d}>
                      {d}
                    </option>
                  ))}
                </select>
              </label>
            )}

            <label className="flex flex-col gap-1.5">
              <span className="text-xs font-medium text-slate-300">
                Difficulty Level
              </span>
              <select
                value={config.difficulty}
                onChange={(e) =>
                  setConfig((prev) => ({ ...prev, difficulty: e.target.value }))
                }
                className="rounded-xl border border-slate-700 bg-slate-950 px-3 py-2.5 text-sm text-white outline-none focus:border-emerald-500"
              >
                {options.difficulties.map((diff) => (
                  <option key={diff} value={diff}>
                    {diff}
                  </option>
                ))}
              </select>
            </label>

            <label className="flex flex-col gap-1.5">
              <span className="text-xs font-medium text-slate-300">
                Number of Questions
              </span>
              <select
                value={config.num_questions}
                onChange={(e) =>
                  setConfig((prev) => ({
                    ...prev,
                    num_questions: Number(e.target.value),
                  }))
                }
                className="rounded-xl border border-slate-700 bg-slate-950 px-3 py-2.5 text-sm text-white outline-none focus:border-emerald-500"
              >
                {[3, 5, 7, 10].map((n) => (
                  <option key={n} value={n}>
                    {n} Questions
                  </option>
                ))}
              </select>
            </label>
          </div>

          <div className="flex items-center justify-between pt-2">
            <p className="text-xs text-slate-400">
              {voice.sttSupported
                ? 'Voice microphone + editable transcripts ready.'
                : 'Browser Speech Recognition unavailable — typed answers enabled.'}
            </p>
            <button
              type="submit"
              disabled={isSubmitting}
              className="rounded-xl bg-emerald-600 px-6 py-2.5 text-sm font-semibold text-white transition hover:bg-emerald-500 disabled:opacity-60"
            >
              {isSubmitting ? 'Preparing Interview...' : 'Start Mock Interview'}
            </button>
          </div>
        </form>
      </section>
    )
  }

  const evaluation = currentTurn?.evaluation
  const hasMorePrimary = session.primary_questions_asked < session.total_questions

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-slate-800 bg-slate-900/75 px-5 py-3.5">
        <div className="flex flex-wrap items-center gap-2 text-xs">
          <span className="rounded-full bg-emerald-500/15 px-3 py-1 font-semibold text-emerald-300">
            Question {session.primary_questions_asked} of {session.total_questions}
          </span>
          {currentTurn?.is_follow_up && (
            <span className="rounded-full bg-sky-500/15 px-3 py-1 font-semibold text-sky-300">
              Follow-Up Probe
            </span>
          )}
          <span className="rounded bg-slate-800 px-2.5 py-1 text-slate-300">
            {currentTurn?.question_domain}
          </span>
          <span className="rounded bg-slate-800 px-2.5 py-1 text-slate-300">
            {currentTurn?.question_difficulty}
          </span>
          <span className="text-slate-400">
            Source: {currentTurn?.question_source}
          </span>
        </div>

        <button
          type="button"
          onClick={handleReset}
          className="rounded-lg border border-slate-700 bg-slate-800 px-3 py-1.5 text-xs font-medium text-slate-300 transition hover:bg-slate-700"
        >
          End Session
        </button>
      </div>

      {errorMessage && (
        <div className="rounded-xl border border-rose-500/30 bg-rose-950/40 p-3 text-xs text-rose-200">
          {errorMessage}
        </div>
      )}

      <section className="rounded-2xl border border-slate-800 bg-slate-900/80 p-6 space-y-5">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <h3 className="text-lg font-semibold leading-relaxed text-white">
            {currentTurn?.question_text}
          </h3>

          {voice.ttsSupported && (
            <div className="flex items-center gap-2">
              {voice.isSpeaking ? (
                <button
                  type="button"
                  onClick={voice.stopSpeaking}
                  className="rounded-lg border border-amber-500/40 bg-amber-500/10 px-3 py-1.5 text-xs font-semibold text-amber-300"
                >
                  Stop Audio
                </button>
              ) : (
                <button
                  type="button"
                  onClick={() => voice.speak(currentTurn?.question_text)}
                  className="rounded-lg border border-slate-700 bg-slate-800 px-3 py-1.5 text-xs font-semibold text-slate-200 hover:bg-slate-700"
                >
                  Read Question Aloud
                </button>
              )}
            </div>
          )}
        </div>

        {!evaluation ? (
          <form onSubmit={handleSubmitAnswer} className="space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div className="flex items-center gap-2">
                {voice.sttSupported && (
                  <button
                    type="button"
                    onClick={() => {
                      if (voice.isListening) {
                        voice.stopListening()
                      } else {
                        voice.startListening((chunk) =>
                          setAnswerText((prev) =>
                            prev ? `${prev.trimEnd()} ${chunk}` : chunk,
                          ),
                        )
                      }
                    }}
                    className={`rounded-lg px-3.5 py-2 text-xs font-semibold transition ${
                      voice.isListening
                        ? 'bg-rose-600 text-white animate-pulse'
                        : 'border border-emerald-500/40 bg-emerald-500/10 text-emerald-300 hover:bg-emerald-500/20'
                    }`}
                  >
                    {voice.isListening ? 'Stop Microphone' : 'Answer by Voice'}
                  </button>
                )}
                {voice.isListening && (
                  <span className="text-xs text-emerald-300">
                    Listening... {voice.interimTranscript}
                  </span>
                )}
              </div>

              <span className="text-xs text-slate-400">
                Edit transcript freely before submitting
              </span>
            </div>

            {voice.voiceError && (
              <p className="text-xs text-amber-300">{voice.voiceError}</p>
            )}

            <textarea
              rows={6}
              value={answerText}
              onChange={(e) => setAnswerText(e.target.value)}
              placeholder="Speak via microphone or type your structured technical answer here..."
              disabled={isSubmitting}
              className="w-full rounded-xl border border-slate-700 bg-slate-950 p-4 text-sm text-white placeholder-slate-500 outline-none focus:border-emerald-500"
            />

            <div className="flex justify-end">
              <button
                type="submit"
                disabled={isSubmitting || answerText.trim().length < 2}
                className="rounded-xl bg-emerald-600 px-6 py-2.5 text-sm font-semibold text-white transition hover:bg-emerald-500 disabled:opacity-50"
              >
                {isSubmitting ? 'Evaluating Answer...' : 'Submit Answer'}
              </button>
            </div>
          </form>
        ) : (
          <div className="space-y-5 border-t border-slate-800 pt-5">
            <div className="flex flex-wrap items-center justify-between gap-4">
              <div>
                <p className="text-xs font-semibold uppercase tracking-wider text-emerald-400">
                  10-Mark Rubric Evaluation
                </p>
                <p className="mt-1 text-xs text-slate-400">
                  Evaluated strictly from your answer transcript
                </p>
              </div>
              <div className="rounded-xl border border-emerald-500/40 bg-slate-950 px-4 py-2 text-xl font-bold text-emerald-400">
                {evaluation.total_score} <span className="text-xs text-slate-400">/ 10</span>
              </div>
            </div>

            <div className="grid gap-3 sm:grid-cols-2">
              <RubricBar
                label="Technical Correctness"
                score={evaluation.technical_correctness}
                max={4}
              />
              <RubricBar label="Clarity" score={evaluation.clarity} max={2} />
              <RubricBar
                label="Depth of Understanding"
                score={evaluation.depth_of_understanding}
                max={2}
              />
              <RubricBar
                label="Communication Structure"
                score={evaluation.communication_structure}
                max={2}
              />
            </div>

            <div className="grid gap-4 md:grid-cols-2 text-xs">
              <FeedbackList
                title="Strengths"
                items={evaluation.strengths}
                tone="emerald"
              />
              <FeedbackList
                title="Mistakes"
                items={evaluation.mistakes}
                tone="rose"
              />
              <FeedbackList
                title="Missing Concepts"
                items={evaluation.missing_concepts}
                tone="amber"
              />
              <FeedbackList
                title="Suggested Improvements"
                items={evaluation.suggested_improvements}
                tone="sky"
              />
            </div>

            <div className="rounded-xl border border-sky-500/30 bg-sky-950/20 p-4 text-xs">
              <p className="font-semibold text-sky-300">
                Generated Follow-Up Question
              </p>
              <p className="mt-1 text-sm text-slate-100">
                {evaluation.follow_up_question}
              </p>
            </div>

            <div className="flex flex-wrap items-center justify-end gap-3">
              <button
                type="button"
                onClick={handleFollowUp}
                disabled={isSubmitting}
                className="rounded-xl border border-sky-500/40 bg-sky-500/10 px-4 py-2.5 text-xs font-semibold text-sky-300 transition hover:bg-sky-500/20 disabled:opacity-50"
              >
                Answer Follow-Up Question
              </button>
              <button
                type="button"
                onClick={handleNextOrFinish}
                disabled={isSubmitting}
                className="rounded-xl bg-emerald-600 px-5 py-2.5 text-xs font-semibold text-white transition hover:bg-emerald-500 disabled:opacity-50"
              >
                {hasMorePrimary ? 'Next Question →' : 'Finish & View Report'}
              </button>
            </div>
          </div>
        )}
      </section>
    </div>
  )
}

function FeedbackList({ title, items, tone }) {
  const colorMap = {
    emerald: 'text-emerald-300 border-emerald-500/20',
    rose: 'text-rose-300 border-rose-500/20',
    amber: 'text-amber-300 border-amber-500/20',
    sky: 'text-sky-300 border-sky-500/20',
  }
  return (
    <div className={`rounded-xl border bg-slate-950/70 p-3.5 ${colorMap[tone]}`}>
      <p className="font-semibold">{title}</p>
      <ul className="mt-1.5 space-y-1 text-slate-300">
        {items && items.length > 0 ? (
          items.map((item, idx) => <li key={idx}>• {item}</li>)
        ) : (
          <li className="text-slate-500">None flagged</li>
        )}
      </ul>
    </div>
  )
}


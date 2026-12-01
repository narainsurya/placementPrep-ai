import { useCallback, useEffect, useState } from 'react'
import { fetchDashboardSummary, fetchInterviewSession } from '../api/client'
import { useAuth } from '../context/AuthContext'
import { InterviewReportView, RubricBar } from './InterviewReportView'

export function PerformanceDashboard({ refreshSignal }) {
  const { token } = useAuth()
  const [summary, setSummary] = useState(null)
  const [selectedSession, setSelectedSession] = useState(null)
  const [isLoading, setIsLoading] = useState(true)
  const [errorMessage, setErrorMessage] = useState('')

  const loadDashboard = useCallback(async () => {
    setIsLoading(true)
    setErrorMessage('')
    try {
      const data = await fetchDashboardSummary(token)
      setSummary(data)
    } catch (err) {
      setErrorMessage(err.message || 'Failed to load performance dashboard.')
    } finally {
      setIsLoading(false)
    }
  }, [token])

  useEffect(() => {
    loadDashboard()
  }, [loadDashboard, refreshSignal])

  async function handleInspectSession(sessionId) {
    setErrorMessage('')
    try {
      const full = await fetchInterviewSession(token, sessionId)
      setSelectedSession(full)
    } catch (err) {
      setErrorMessage(err.message || 'Could not load session report.')
    }
  }

  if (selectedSession?.report) {
    return (
      <div className="space-y-4">
        <button
          type="button"
          onClick={() => setSelectedSession(null)}
          className="rounded-lg border border-slate-700 bg-slate-800 px-3 py-1.5 text-xs font-semibold text-slate-200 hover:bg-slate-700"
        >
          ← Back to Performance Dashboard
        </button>
        <InterviewReportView
          report={selectedSession.report}
          turns={selectedSession.turns}
        />
      </div>
    )
  }

  if (isLoading && !summary) {
    return (
      <div className="rounded-2xl border border-slate-800 bg-slate-900/75 p-8 text-center text-sm text-slate-400">
        Loading your performance analytics...
      </div>
    )
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <p className="text-xs font-semibold uppercase tracking-widest text-emerald-400">
            Student Analytics
          </p>
          <h2 className="text-xl font-bold text-white">
            Performance Dashboard
          </h2>
        </div>
        <button
          type="button"
          onClick={loadDashboard}
          disabled={isLoading}
          className="rounded-lg border border-slate-700 bg-slate-800 px-3.5 py-1.5 text-xs font-semibold text-slate-200 transition hover:bg-slate-700 disabled:opacity-50"
        >
          {isLoading ? 'Refreshing...' : 'Refresh Stats'}
        </button>
      </div>

      {errorMessage && (
        <div className="rounded-xl border border-rose-500/30 bg-rose-950/40 p-3 text-xs text-rose-200">
          {errorMessage}
        </div>
      )}

      {summary && (
        <>
          <div className="grid gap-4 sm:grid-cols-3">
            <StatCard
              label="Overall Average"
              value={`${summary.overall_average_score} / 10`}
              accent="text-emerald-400"
            />
            <StatCard
              label="Completed Interviews"
              value={`${summary.completed_sessions} / ${summary.total_sessions}`}
              accent="text-sky-400"
            />
            <StatCard
              label="Questions Evaluated"
              value={String(summary.total_questions_answered)}
              accent="text-white"
            />
          </div>

          <div className="grid gap-6 md:grid-cols-2">
            <section className="rounded-2xl border border-slate-800 bg-slate-900/75 p-5 space-y-3">
              <h3 className="text-sm font-semibold text-white">
                Rubric Averages
              </h3>
              <RubricBar
                label="Technical Correctness"
                score={summary.rubric_averages.technical_correctness}
                max={4}
              />
              <RubricBar
                label="Clarity"
                score={summary.rubric_averages.clarity}
                max={2}
              />
              <RubricBar
                label="Depth of Understanding"
                score={summary.rubric_averages.depth_of_understanding}
                max={2}
              />
              <RubricBar
                label="Communication Structure"
                score={summary.rubric_averages.communication_structure}
                max={2}
              />
            </section>

            <section className="rounded-2xl border border-slate-800 bg-slate-900/75 p-5 space-y-3">
              <h3 className="text-sm font-semibold text-white">
                Domain-Wise Performance
              </h3>
              {summary.domain_performance.length === 0 ? (
                <p className="text-xs text-slate-400">
                  Complete a mock interview to see domain-level scores.
                </p>
              ) : (
                <div className="space-y-2.5">
                  {summary.domain_performance.map((dom) => (
                    <RubricBar
                      key={dom.domain}
                      label={`${dom.domain} (${dom.questions_answered} Q)`}
                      score={dom.average_score}
                      max={10}
                    />
                  ))}
                </div>
              )}
            </section>
          </div>

          <div className="grid gap-6 md:grid-cols-2">
            <section className="rounded-2xl border border-slate-800 bg-slate-900/75 p-5">
              <h3 className="text-sm font-semibold text-amber-300">
                Weak Technical Topics
              </h3>
              {summary.weak_topics.length > 0 ? (
                <div className="mt-3 flex flex-wrap gap-2">
                  {summary.weak_topics.map((topic) => (
                    <span
                      key={topic}
                      className="rounded-full border border-amber-500/30 bg-amber-500/10 px-3 py-1 text-xs font-medium text-amber-200"
                    >
                      {topic}
                    </span>
                  ))}
                </div>
              ) : (
                <p className="mt-2 text-xs text-slate-400">
                  No weak topics flagged yet.
                </p>
              )}
            </section>

            <section className="rounded-2xl border border-slate-800 bg-slate-900/75 p-5">
              <h3 className="text-sm font-semibold text-sky-300">
                Personalized Preparation Recommendations
              </h3>
              <ul className="mt-2.5 space-y-1.5 text-xs text-slate-300">
                {summary.recommendations.map((rec, idx) => (
                  <li key={idx}>• {rec}</li>
                ))}
              </ul>
            </section>
          </div>

          <section className="rounded-2xl border border-slate-800 bg-slate-900/75 p-5">
            <h3 className="text-sm font-semibold text-white mb-3">
              Interview History
            </h3>
            {summary.recent_sessions.length === 0 ? (
              <p className="text-xs text-slate-400">
                No mock interviews started yet. Switch to the Mock Interview tab
                to begin!
              </p>
            ) : (
              <div className="space-y-2">
                {summary.recent_sessions.map((item) => (
                  <div
                    key={item.session_id}
                    className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-800 bg-slate-950/75 px-4 py-3 text-xs"
                  >
                    <div>
                      <p className="font-semibold text-white">
                        {item.company_name || 'Mixed Companies'} •{' '}
                        {item.domain || 'All Domains'} ({item.difficulty})
                      </p>
                      <p className="text-slate-400">
                        {new Date(item.created_at).toLocaleString()} •{' '}
                        {item.questions_answered} answered •{' '}
                        <span className="uppercase">{item.status}</span>
                      </p>
                    </div>

                    <div className="flex items-center gap-3">
                      {item.overall_score !== null && (
                        <span className="rounded-full bg-emerald-500/15 px-2.5 py-0.5 font-semibold text-emerald-300">
                          {item.overall_score} / 10
                        </span>
                      )}
                      {item.status === 'completed' && (
                        <button
                          type="button"
                          onClick={() => handleInspectSession(item.session_id)}
                          className="rounded-lg border border-slate-700 bg-slate-800 px-3 py-1 font-medium text-slate-200 hover:bg-slate-700"
                        >
                          View Report
                        </button>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </section>
        </>
      )}
    </div>
  )
}

function StatCard({ label, value, accent }) {
  return (
    <div className="rounded-2xl border border-slate-800 bg-slate-900/75 p-5">
      <p className="text-xs font-medium text-slate-400">{label}</p>
      <p className={`mt-2 text-2xl font-bold ${accent}`}>{value}</p>
    </div>
  )
}


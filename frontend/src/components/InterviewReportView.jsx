export function InterviewReportView({ report, turns, onReset }) {
  return (
    <div className="space-y-6">
      <div className="rounded-2xl border border-emerald-500/30 bg-emerald-950/20 p-6">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <p className="text-xs font-semibold uppercase tracking-widest text-emerald-400">
              Mock Interview Completed
            </p>
            <h2 className="mt-1 text-2xl font-bold text-white">
              Final Performance Report
            </h2>
            <p className="mt-1 text-xs text-slate-300">
              Evaluated {report.questions_answered} answered turn
              {report.questions_answered === 1 ? '' : 's'} across{' '}
              {report.total_configured_questions} configured primary question
              {report.total_configured_questions === 1 ? '' : 's'}
            </p>
          </div>

          <div className="flex items-center gap-4">
            <div className="rounded-2xl border border-emerald-500/40 bg-slate-950/80 px-5 py-3 text-center">
              <p className="text-[11px] uppercase tracking-wider text-slate-400">
                Overall Score
              </p>
              <p className="text-2xl font-bold text-emerald-400">
                {report.overall_score}
                <span className="text-sm font-normal text-slate-400"> / 10</span>
              </p>
            </div>
            {onReset && (
              <button
                type="button"
                onClick={onReset}
                className="rounded-xl bg-emerald-600 px-4 py-2.5 text-xs font-semibold text-white transition hover:bg-emerald-500"
              >
                New Interview
              </button>
            )}
          </div>
        </div>
      </div>

      <div className="grid gap-6 md:grid-cols-2">
        <section className="rounded-2xl border border-slate-800 bg-slate-900/75 p-5 space-y-3">
          <h3 className="text-sm font-semibold text-white">
            Rubric Breakdown (Averages)
          </h3>
          <RubricBar
            label="Technical Correctness"
            score={report.rubric_averages.technical_correctness}
            max={4}
          />
          <RubricBar
            label="Clarity"
            score={report.rubric_averages.clarity}
            max={2}
          />
          <RubricBar
            label="Depth of Understanding"
            score={report.rubric_averages.depth_of_understanding}
            max={2}
          />
          <RubricBar
            label="Communication Structure"
            score={report.rubric_averages.communication_structure}
            max={2}
          />
        </section>

        <section className="rounded-2xl border border-slate-800 bg-slate-900/75 p-5 space-y-4">
          <h3 className="text-sm font-semibold text-white">
            Domain Performance
          </h3>
          {report.domain_breakdown.length === 0 ? (
            <p className="text-xs text-slate-400">No domain scores recorded.</p>
          ) : (
            <div className="space-y-2.5">
              {report.domain_breakdown.map((item) => (
                <RubricBar
                  key={item.domain}
                  label={`${item.domain} (${item.questions_answered} Q)`}
                  score={item.average_score}
                  max={10}
                />
              ))}
            </div>
          )}

          {report.weak_topics.length > 0 && (
            <div className="pt-2">
              <p className="text-xs font-semibold text-amber-300">
                Weak Topics to Revise
              </p>
              <div className="mt-1.5 flex flex-wrap gap-1.5">
                {report.weak_topics.map((topic) => (
                  <span
                    key={topic}
                    className="rounded-full border border-amber-500/30 bg-amber-500/10 px-2.5 py-0.5 text-xs text-amber-200"
                  >
                    {topic}
                  </span>
                ))}
              </div>
            </div>
          )}
        </section>
      </div>

      <div className="grid gap-6 md:grid-cols-2">
        <section className="rounded-2xl border border-slate-800 bg-slate-900/75 p-5">
          <h3 className="text-sm font-semibold text-emerald-300">
            Key Strengths
          </h3>
          <ul className="mt-2.5 space-y-1.5 text-xs text-slate-300">
            {report.key_strengths.length > 0 ? (
              report.key_strengths.map((s, idx) => (
                <li key={idx}>• {s}</li>
              ))
            ) : (
              <li className="text-slate-400">Keep practicing to build consistent strengths.</li>
            )}
          </ul>
        </section>

        <section className="rounded-2xl border border-slate-800 bg-slate-900/75 p-5">
          <h3 className="text-sm font-semibold text-sky-300">
            Personalized Preparation Plan
          </h3>
          <ul className="mt-2.5 space-y-1.5 text-xs text-slate-300">
            {report.recommendations.map((rec, idx) => (
              <li key={idx}>• {rec}</li>
            ))}
          </ul>
        </section>
      </div>

      {turns && turns.length > 0 && (
        <section className="rounded-2xl border border-slate-800 bg-slate-900/75 p-5 space-y-3">
          <h3 className="text-sm font-semibold text-white">
            Question-by-Question Review
          </h3>
          {turns.map((turn) => (
            <div
              key={turn.turn_id}
              className="rounded-xl border border-slate-800 bg-slate-950/80 p-4 text-xs space-y-2"
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="font-semibold text-emerald-300">
                  Turn {turn.turn_number}{' '}
                  {turn.is_follow_up ? '(Follow-up)' : ''} •{' '}
                  {turn.question_domain}
                </span>
                {turn.total_score !== null && (
                  <span className="rounded-full bg-emerald-500/15 px-2.5 py-0.5 font-semibold text-emerald-300">
                    {turn.total_score} / 10
                  </span>
                )}
              </div>
              <p className="text-sm font-medium text-white">
                {turn.question_text}
              </p>
              {turn.student_answer && (
                <p className="rounded-lg bg-slate-900 p-2.5 text-slate-300">
                  <span className="font-semibold text-slate-400">Your answer: </span>
                  {turn.student_answer}
                </p>
              )}
              {turn.evaluation?.suggested_improvements?.length > 0 && (
                <p className="text-slate-400">
                  <span className="font-semibold text-sky-300">Improvement: </span>
                  {turn.evaluation.suggested_improvements.join(' ')}
                </p>
              )}
            </div>
          ))}
        </section>
      )}
    </div>
  )
}

export function RubricBar({ label, score, max }) {
  const pct = Math.min(100, Math.max(0, Math.round((score / max) * 100)))
  return (
    <div>
      <div className="flex items-center justify-between text-xs mb-1">
        <span className="text-slate-300">{label}</span>
        <span className="font-mono font-semibold text-slate-200">
          {score} / {max}
        </span>
      </div>
      <div className="h-2 w-full rounded-full bg-slate-800 overflow-hidden">
        <div
          className="h-full rounded-full bg-emerald-500 transition-all"
          style={{ width: `${pct}%` }}
        />
      </div>
    </div>
  )
}


import { useState } from 'react'

export function SourceCitations({ sources, retrievalMode }) {
  const [isOpen, setIsOpen] = useState(false)

  if (!sources || sources.length === 0) {
    return null
  }

  return (
    <div className="mt-3 border-t border-slate-800/80 pt-3">
      <button
        type="button"
        onClick={() => setIsOpen((prev) => !prev)}
        className="inline-flex items-center gap-2 text-xs font-medium text-emerald-400 transition hover:text-emerald-300"
      >
        <span>
          {isOpen ? 'Hide' : 'View'} {sources.length} Reference Excerpt
          {sources.length > 1 ? 's' : ''}
        </span>
        {retrievalMode && (
          <span className="rounded bg-slate-800 px-1.5 py-0.5 text-[10px] uppercase tracking-wide text-slate-400">
            {retrievalMode}
          </span>
        )}
      </button>

      {isOpen && (
        <div className="mt-2.5 space-y-2">
          {sources.map((src) => (
            <div
              key={src.chunk_id}
              className="rounded-xl border border-slate-800 bg-slate-950/80 p-3 text-xs"
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="font-semibold text-emerald-300">
                  {src.company_name} • {src.batch_year} Batch
                </span>
                <div className="flex flex-wrap items-center gap-1.5">
                  <span className="rounded bg-slate-800 px-2 py-0.5 text-[11px] text-slate-300">
                    {src.interview_round}
                  </span>
                  <span className="rounded bg-slate-800 px-2 py-0.5 text-[11px] text-sky-300">
                    {src.technical_domain}
                  </span>
                  {src.retrieval_sources?.map((method) => (
                    <span
                      key={method}
                      className="rounded border border-emerald-500/30 bg-emerald-500/10 px-1.5 py-0.5 text-[10px] uppercase text-emerald-300"
                    >
                      {method}
                    </span>
                  ))}
                </div>
              </div>
              <p className="mt-2 leading-relaxed text-slate-400">
                {src.excerpt}
              </p>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}

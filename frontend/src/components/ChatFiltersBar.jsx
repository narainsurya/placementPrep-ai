export function ChatFiltersBar({
  options,
  filters,
  topK,
  useHybrid,
  onChangeFilter,
  onChangeTopK,
  onToggleHybrid,
  onReset,
}) {
  const hasActiveFilter = Boolean(
    filters.company_name ||
      filters.batch_year ||
      filters.interview_round ||
      filters.technical_domain ||
      topK !== null,
  )

  return (
    <div className="rounded-2xl border border-slate-800 bg-slate-900/75 p-4">
      <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
        <div>
          <h2 className="text-xs font-semibold uppercase tracking-wider text-slate-300">
            Retrieval Filters
          </h2>
          <p className="text-xs text-slate-400">
            Narrow search across 2019–2023 PSG Tech placement experiences
          </p>
        </div>

        <div className="flex items-center gap-3">
          <label className="inline-flex cursor-pointer items-center gap-2 text-xs text-slate-300">
            <input
              type="checkbox"
              checked={useHybrid}
              onChange={(e) => onToggleHybrid(e.target.checked)}
              className="h-3.5 w-3.5 rounded border-slate-700 bg-slate-950 text-emerald-500 focus:ring-emerald-500"
            />
            Hybrid RRF (Semantic + BM25)
          </label>

          {hasActiveFilter && (
            <button
              type="button"
              onClick={onReset}
              className="rounded-lg border border-slate-700 bg-slate-800 px-2.5 py-1 text-xs font-medium text-slate-300 transition hover:bg-slate-700"
            >
              Reset
            </button>
          )}
        </div>
      </div>

      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-5">
        <FilterSelect
          label="Company"
          value={filters.company_name}
          options={options.companies}
          placeholder="All Companies"
          onChange={(val) => onChangeFilter('company_name', val)}
        />
        <FilterSelect
          label="Batch Year"
          value={filters.batch_year}
          options={options.batches}
          placeholder="All Batches (2019–2023)"
          onChange={(val) => onChangeFilter('batch_year', val)}
        />
        <FilterSelect
          label="Interview Round"
          value={filters.interview_round}
          options={options.rounds}
          placeholder="All Rounds"
          onChange={(val) => onChangeFilter('interview_round', val)}
        />
        <FilterSelect
          label="Technical Domain"
          value={filters.technical_domain}
          options={options.domains}
          placeholder="All Domains"
          onChange={(val) => onChangeFilter('technical_domain', val)}
        />
        <label className="flex flex-col gap-1">
          <span className="text-[11px] font-medium text-slate-400">
            Top-K Sources
          </span>
          <select
            value={topK === null ? 'auto' : String(topK)}
            onChange={(e) =>
              onChangeTopK(
                e.target.value === 'auto' ? null : Number(e.target.value),
              )
            }
            className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-xs text-slate-100 outline-none transition focus:border-emerald-500"
          >
            <option value="auto">Auto (Dynamic)</option>
            <option value="4">Focused (4)</option>
            <option value="6">Balanced (6)</option>
            <option value="10">Deep (10)</option>
            <option value="12">Max (12)</option>
          </select>
        </label>
      </div>
    </div>
  )
}

function FilterSelect({ label, value, options, placeholder, onChange }) {
  return (
    <label className="flex flex-col gap-1">
      <span className="text-[11px] font-medium text-slate-400">{label}</span>
      <select
        value={value}
        onChange={(e) => onChange(e.target.value)}
        className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-xs text-slate-100 outline-none transition focus:border-emerald-500"
      >
        <option value="">{placeholder}</option>
        {options.map((item) => (
          <option key={item} value={item}>
            {item}
          </option>
        ))}
      </select>
    </label>
  )
}

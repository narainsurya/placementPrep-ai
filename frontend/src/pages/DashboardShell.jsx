import { useAuth } from '../context/AuthContext'

export function DashboardShell() {
  const { user, signOut } = useAuth()

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100">
      <header className="border-b border-slate-800 bg-slate-900/70">
        <div className="mx-auto flex max-w-5xl items-center justify-between px-6 py-4">
          <div>
            <p className="text-xs font-semibold uppercase tracking-widest text-emerald-400">
              PSG Tech • PlacementPrep AI
            </p>
            <h1 className="text-lg font-bold text-white">Student Workspace</h1>
          </div>

          <div className="flex items-center gap-4">
            <div className="text-right">
              <p className="text-sm font-medium text-white">{user.name}</p>
              <p className="text-xs text-slate-400">
                {user.roll_number.toUpperCase()} • {user.department} • {user.email}
              </p>
            </div>
            <button
              type="button"
              onClick={signOut}
              className="rounded-lg border border-slate-700 bg-slate-800 px-3 py-1.5 text-xs font-semibold text-slate-200 transition hover:bg-slate-700"
            >
              Sign Out
            </button>
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-5xl px-6 py-10">
        <div className="rounded-2xl border border-emerald-500/20 bg-emerald-950/20 p-6">
          <span className="inline-flex items-center rounded-full bg-emerald-500/15 px-2.5 py-0.5 text-xs font-semibold text-emerald-300">
            Authenticated Session Active
          </span>
          <h2 className="mt-3 text-xl font-bold text-white">
            Welcome, {user.name}
          </h2>
          <p className="mt-1 text-sm text-slate-300">
            Your institutional Google OIDC token and PSG Tech department eligibility (
            <code className="text-emerald-300">{user.department}</code>) were
            verified by the backend.
          </p>
        </div>

        <div className="mt-8 grid gap-6 md:grid-cols-2">
          <section className="rounded-2xl border border-slate-800 bg-slate-900/70 p-6">
            <p className="text-xs font-semibold uppercase tracking-wider text-slate-400">
              Coming in Phase 3–5
            </p>
            <h3 className="mt-2 text-lg font-semibold text-white">
              Placement Intelligence Chatbot
            </h3>
            <p className="mt-2 text-sm text-slate-400">
              Ask company-specific questions grounded in anonymized 2019–2022
              PSG Tech interview experiences with source citations.
            </p>
          </section>

          <section className="rounded-2xl border border-slate-800 bg-slate-900/70 p-6">
            <p className="text-xs font-semibold uppercase tracking-wider text-slate-400">
              Coming in Phase 7–11
            </p>
            <h3 className="mt-2 text-lg font-semibold text-white">
              AI Mock Interview Simulator
            </h3>
            <p className="mt-2 text-sm text-slate-400">
              Practice voice or text interviews tailored by company, technical
              domain, and difficulty with structured 10-mark rubric feedback.
            </p>
          </section>
        </div>
      </main>
    </div>
  )
}


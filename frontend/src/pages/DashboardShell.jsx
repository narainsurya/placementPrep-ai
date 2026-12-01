import { useState } from 'react'
import { PlacementChatbot } from '../components/PlacementChatbot'
import { useAuth } from '../context/AuthContext'

export function DashboardShell() {
  const { user, signOut } = useAuth()
  const [activeTab, setActiveTab] = useState('chatbot')

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100">
      <header className="border-b border-slate-800 bg-slate-900/75">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-4 px-6 py-4">
          <div className="flex items-center gap-6">
            <div>
              <p className="text-xs font-semibold uppercase tracking-widest text-emerald-400">
                PSG Tech • PlacementPrep AI
              </p>
              <h1 className="text-lg font-bold text-white">
                Student Preparation Workspace
              </h1>
            </div>

            <nav className="flex items-center gap-2">
              <button
                type="button"
                onClick={() => setActiveTab('chatbot')}
                className={`rounded-lg px-3 py-1.5 text-xs font-semibold transition ${
                  activeTab === 'chatbot'
                    ? 'bg-emerald-600 text-white'
                    : 'bg-slate-800/70 text-slate-300 hover:bg-slate-800'
                }`}
              >
                Placement Chatbot
              </button>
              <button
                type="button"
                onClick={() => setActiveTab('interview')}
                className={`rounded-lg px-3 py-1.5 text-xs font-semibold transition ${
                  activeTab === 'interview'
                    ? 'bg-emerald-600 text-white'
                    : 'bg-slate-800/70 text-slate-300 hover:bg-slate-800'
                }`}
              >
                Mock Interview (Day 2)
              </button>
            </nav>
          </div>

          <div className="flex items-center gap-4">
            <div className="text-right">
              <p className="text-sm font-medium text-white">{user.name}</p>
              <p className="text-xs text-slate-400">
                {user.roll_number.toUpperCase()} • {user.department} •{' '}
                {user.email}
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

      <main className="mx-auto max-w-6xl px-6 py-6">
        <div className={activeTab === 'chatbot' ? 'block' : 'hidden'}>
          <PlacementChatbot />
        </div>
        {activeTab === 'interview' && (
          <section className="rounded-2xl border border-slate-800 bg-slate-900/70 p-8 text-center">
            <p className="text-xs font-semibold uppercase tracking-widest text-emerald-400">
              Day 2 Roadmap (Phase 7–11)
            </p>
            <h2 className="mt-2 text-xl font-bold text-white">
              AI Mock Interview Simulator &amp; Performance Dashboard
            </h2>
            <p className="mx-auto mt-2 max-w-xl text-sm text-slate-400">
              Next up: company &amp; domain question bank in PostgreSQL,
              one-question-at-a-time voice/text interview engine, 10-mark
              rubric evaluation, and performance analytics.
            </p>
          </section>
        )}
      </main>
    </div>
  )
}

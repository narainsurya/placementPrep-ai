import { useState } from 'react'
import { MockInterviewRoom } from '../components/MockInterviewRoom'
import { PerformanceDashboard } from '../components/PerformanceDashboard'
import { PlacementChatbot } from '../components/PlacementChatbot'
import { useAuth } from '../context/AuthContext'

export function DashboardShell() {
  const { user, signOut } = useAuth()
  const [activeTab, setActiveTab] = useState('chatbot')
  const [dashboardRefreshTick, setDashboardRefreshTick] = useState(0)

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100">
      <header className="border-b border-slate-800 bg-slate-900/75">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-4 px-6 py-4">
          <div className="flex flex-wrap items-center gap-6">
            <div>
              <p className="text-xs font-semibold uppercase tracking-widest text-emerald-400">
                AMCS • PlacementPrep AI
              </p>
              <h1 className="text-lg font-bold text-white">
                Student Preparation Workspace
              </h1>
            </div>

            <nav className="flex flex-wrap items-center gap-2">
              <TabButton
                active={activeTab === 'chatbot'}
                onClick={() => setActiveTab('chatbot')}
                label="Placement Chatbot"
              />
              <TabButton
                active={activeTab === 'interview'}
                onClick={() => setActiveTab('interview')}
                label="Mock Interview"
              />
              <TabButton
                active={activeTab === 'dashboard'}
                onClick={() => setActiveTab('dashboard')}
                label="Performance Dashboard"
              />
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
        <div className={activeTab === 'interview' ? 'block' : 'hidden'}>
          <MockInterviewRoom
            onSessionCompleted={() =>
              setDashboardRefreshTick((prev) => prev + 1)
            }
          />
        </div>
        {activeTab === 'dashboard' && (
          <PerformanceDashboard refreshSignal={dashboardRefreshTick} />
        )}
      </main>
    </div>
  )
}

function TabButton({ active, onClick, label }) {
  return (
    <button
      type="button"
      onClick={onClick}
      className={`rounded-lg px-3 py-1.5 text-xs font-semibold transition ${
        active
          ? 'bg-emerald-600 text-white'
          : 'bg-slate-800/70 text-slate-300 hover:bg-slate-800'
      }`}
    >
      {label}
    </button>
  )
}

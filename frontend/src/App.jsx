import { AuthProvider, useAuth } from './context/AuthContext'
import { DashboardShell } from './pages/DashboardShell'
import { LoginPage } from './pages/LoginPage'

function AppContent() {
  const { user, isInitializing } = useAuth()

  if (isInitializing) {
    return (
      <main className="min-h-screen flex items-center justify-center p-6">
        <p className="text-sm text-slate-400">Verifying session...</p>
      </main>
    )
  }

  return user ? <DashboardShell /> : <LoginPage />
}

function App() {
  return (
    <AuthProvider>
      <AppContent />
    </AuthProvider>
  )
}

export default App

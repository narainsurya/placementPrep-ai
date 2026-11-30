import { useEffect, useState } from 'react'
import { checkBackendHealth } from '../api/client'
import { GoogleSignInButton } from '../components/GoogleSignInButton'
import { useAuth } from '../context/AuthContext'

export function LoginPage() {
  const { signInWithGoogleCredential, isSigningIn, authError } = useAuth()
  const [backendStatus, setBackendStatus] = useState('checking')

  useEffect(() => {
    checkBackendHealth()
      .then(() => setBackendStatus('connected'))
      .catch(() => setBackendStatus('offline'))
  }, [])

  return (
    <main className="min-h-screen flex items-center justify-center p-6">
      <div className="w-full max-w-md rounded-2xl border border-slate-800 bg-slate-900/85 p-8 shadow-2xl">
        <div className="flex items-center justify-between gap-2">
          <p className="text-xs font-semibold uppercase tracking-widest text-emerald-400">
            PSG College of Technology
          </p>
          <span
            className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-xs font-medium ${
              backendStatus === 'connected'
                ? 'bg-emerald-500/10 text-emerald-400'
                : backendStatus === 'offline'
                  ? 'bg-rose-500/10 text-rose-400'
                  : 'bg-amber-500/10 text-amber-400'
            }`}
          >
            <span
              className={`h-1.5 w-1.5 rounded-full ${
                backendStatus === 'connected'
                  ? 'bg-emerald-400'
                  : backendStatus === 'offline'
                    ? 'bg-rose-400'
                    : 'bg-amber-400'
              }`}
            />
            {backendStatus === 'connected'
              ? 'API Online'
              : backendStatus === 'offline'
                ? 'API Offline'
                : 'Checking API'}
          </span>
        </div>

        <h1 className="mt-2 text-2xl font-bold text-white">
          PlacementPrep AI
        </h1>
        <p className="mt-2 text-sm leading-relaxed text-slate-300">
          AI-powered placement intelligence chatbot &amp; mock interview simulator
          built from verified PSG Tech placement records (2019–2022).
        </p>

        <div className="mt-6 rounded-xl border border-slate-800 bg-slate-950/70 p-4 text-xs text-slate-300">
          <p className="font-semibold text-slate-200">
            Institutional Access Policy
          </p>
          <ul className="mt-2 space-y-1 text-slate-400">
            <li>• Verified <code className="text-emerald-300">@psgtech.ac.in</code> Google account required</li>
            <li>• Eligible departments: <code className="text-slate-200">PC</code>, <code className="text-slate-200">PW</code>, <code className="text-slate-200">PD</code>, <code className="text-slate-200">PT</code></li>
            <li>• Example: <code className="text-slate-200">24pc16@psgtech.ac.in</code></li>
          </ul>
        </div>

        <div className="mt-6">
          <GoogleSignInButton
            onCredential={signInWithGoogleCredential}
            disabled={isSigningIn}
          />
          {isSigningIn && (
            <p className="mt-3 text-center text-xs text-slate-400">
              Verifying institutional token with backend...
            </p>
          )}
        </div>

        {authError && (
          <div
            role="alert"
            className="mt-4 rounded-xl border border-rose-500/30 bg-rose-950/40 p-3 text-xs text-rose-200"
          >
            {authError}
          </div>
        )}
      </div>
    </main>
  )
}


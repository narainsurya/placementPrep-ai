import { useEffect, useRef, useState } from 'react'
import { GOOGLE_CLIENT_ID } from '../api/client'

export function GoogleSignInButton({ onCredential, disabled }) {
  const buttonContainerRef = useRef(null)
  const [scriptError, setScriptError] = useState('')

  const isConfigured =
    Boolean(GOOGLE_CLIENT_ID) && !GOOGLE_CLIENT_ID.startsWith('your-')

  useEffect(() => {
    if (!isConfigured) {
      return undefined
    }

    let attempts = 0
    const maxAttempts = 25

    function tryInitializeGoogle() {
      const googleId = window.google?.accounts?.id
      if (googleId && buttonContainerRef.current) {
        googleId.initialize({
          client_id: GOOGLE_CLIENT_ID,
          hosted_domain: 'psgtech.ac.in',
          callback: (response) => {
            if (response?.credential) {
              onCredential(response.credential)
            }
          },
        })

        buttonContainerRef.current.innerHTML = ''
        googleId.renderButton(buttonContainerRef.current, {
          theme: 'filled_black',
          size: 'large',
          shape: 'pill',
          text: 'signin_with',
          width: 300,
        })
        return true
      }
      return false
    }

    if (tryInitializeGoogle()) {
      return undefined
    }

    const timer = window.setInterval(() => {
      attempts += 1
      if (tryInitializeGoogle()) {
        window.clearInterval(timer)
      } else if (attempts >= maxAttempts) {
        window.clearInterval(timer)
        setScriptError(
          'Unable to load Google Identity Services. Check network connectivity or ad blockers.',
        )
      }
    }, 200)

    return () => window.clearInterval(timer)
  }, [isConfigured, onCredential])

  if (!isConfigured) {
    return (
      <div className="rounded-xl border border-amber-500/30 bg-amber-950/30 p-4 text-xs leading-relaxed text-amber-200">
        <p className="font-semibold text-amber-300">
          Google OAuth Client ID Required
        </p>
        <p className="mt-1 text-amber-200/90">
          Set <code className="rounded bg-slate-900 px-1 py-0.5">VITE_GOOGLE_CLIENT_ID</code> in{' '}
          <code className="rounded bg-slate-900 px-1 py-0.5">frontend/.env</code> and{' '}
          <code className="rounded bg-slate-900 px-1 py-0.5">GOOGLE_CLIENT_ID</code> in{' '}
          <code className="rounded bg-slate-900 px-1 py-0.5">backend/.env</code>, then restart both servers.
        </p>
      </div>
    )
  }

  return (
    <div className="flex flex-col items-center gap-3">
      <div
        ref={buttonContainerRef}
        className={disabled ? 'pointer-events-none opacity-60' : ''}
      />
      {scriptError && (
        <p className="text-center text-xs text-rose-300">{scriptError}</p>
      )}
    </div>
  )
}


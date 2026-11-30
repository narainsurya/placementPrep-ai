import { createContext, useContext, useEffect, useState } from 'react'
import { fetchCurrentUser, loginWithGoogle } from '../api/client'

const TOKEN_STORAGE_KEY = 'placementprep_access_token'
const AuthContext = createContext(null)

export function AuthProvider({ children }) {
  const [token, setToken] = useState(() =>
    localStorage.getItem(TOKEN_STORAGE_KEY),
  )
  const [user, setUser] = useState(null)
  const [isInitializing, setIsInitializing] = useState(Boolean(token))
  const [isSigningIn, setIsSigningIn] = useState(false)
  const [authError, setAuthError] = useState('')

  useEffect(() => {
    let cancelled = false

    async function verifyStoredSession() {
      if (!token) {
        setUser(null)
        setIsInitializing(false)
        return
      }

      try {
        const profile = await fetchCurrentUser(token)
        if (!cancelled) {
          setUser(profile)
          setAuthError('')
        }
      } catch {
        if (!cancelled) {
          localStorage.removeItem(TOKEN_STORAGE_KEY)
          setToken(null)
          setUser(null)
        }
      } finally {
        if (!cancelled) {
          setIsInitializing(false)
        }
      }
    }

    verifyStoredSession()
    return () => {
      cancelled = true
    }
  }, [token])

  async function signInWithGoogleCredential(credential) {
    setIsSigningIn(true)
    setAuthError('')
    try {
      const authPayload = await loginWithGoogle(credential)
      localStorage.setItem(TOKEN_STORAGE_KEY, authPayload.access_token)
      setToken(authPayload.access_token)
      setUser(authPayload.user)
    } catch (error) {
      localStorage.removeItem(TOKEN_STORAGE_KEY)
      setToken(null)
      setUser(null)
      setAuthError(error.message || 'Authentication failed')
    } finally {
      setIsSigningIn(false)
    }
  }

  function signOut() {
    localStorage.removeItem(TOKEN_STORAGE_KEY)
    setToken(null)
    setUser(null)
    setAuthError('')
    window.google?.accounts?.id?.disableAutoSelect()
  }

  return (
    <AuthContext.Provider
      value={{
        token,
        user,
        isInitializing,
        isSigningIn,
        authError,
        signInWithGoogleCredential,
        signOut,
      }}
    >
      {children}
    </AuthContext.Provider>
  )
}

export function useAuth() {
  const ctx = useContext(AuthContext)
  if (!ctx) {
    throw new Error('useAuth must be used inside an AuthProvider')
  }
  return ctx
}


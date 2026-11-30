const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000'
const GOOGLE_CLIENT_ID = import.meta.env.VITE_GOOGLE_CLIENT_ID || ''

async function parseErrorMessage(response, fallbackMessage) {
  try {
    const data = await response.json()
    if (typeof data?.detail === 'string') {
      return data.detail
    }
  } catch {
    // Ignore non-JSON error bodies and fall back to status text.
  }
  return `${fallbackMessage} (HTTP ${response.status})`
}

/**
 * Call the FastAPI /api/health endpoint to verify frontend-backend connectivity.
 */
export async function checkBackendHealth() {
  const response = await fetch(`${API_BASE_URL}/api/health`)
  if (!response.ok) {
    throw new Error(`Backend responded with HTTP ${response.status}`)
  }
  return response.json()
}

/**
 * Exchange a Google OIDC ID token for a backend-verified session JWT.
 */
export async function loginWithGoogle(credential) {
  const response = await fetch(`${API_BASE_URL}/api/auth/google`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ credential }),
  })

  if (!response.ok) {
    const message = await parseErrorMessage(
      response,
      'Institutional sign-in failed',
    )
    throw new Error(message)
  }

  return response.json()
}

/**
 * Fetch the currently authenticated student's profile from the protected endpoint.
 */
export async function fetchCurrentUser(token) {
  const response = await fetch(`${API_BASE_URL}/api/auth/me`, {
    headers: {
      Authorization: `Bearer ${token}`,
    },
  })

  if (!response.ok) {
    const message = await parseErrorMessage(response, 'Session expired')
    throw new Error(message)
  }

  return response.json()
}

export { API_BASE_URL, GOOGLE_CLIENT_ID }

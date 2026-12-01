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

/**
 * Fetch available company, batch, round, and domain filter options.
 */
export async function fetchChatFilters(token) {
  const response = await fetch(`${API_BASE_URL}/api/chat/filters`, {
    headers: {
      Authorization: `Bearer ${token}`,
    },
  })

  if (!response.ok) {
    const message = await parseErrorMessage(
      response,
      'Failed to load filter options',
    )
    throw new Error(message)
  }

  return response.json()
}

/**
 * Stream RAG chatbot responses and source citations over Server-Sent Events (SSE).
 */
export async function streamPlacementChat({
  token,
  query,
  filters,
  topK = null,
  useHybrid = true,
  signal,
  onSources,
  onDelta,
  onDone,
  onError,
}) {
  const response = await fetch(`${API_BASE_URL}/api/chat/stream`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify({
      query,
      filters,
      top_k: topK,
      use_hybrid: useHybrid,
    }),
    signal,
  })

  if (!response.ok) {
    const message = await parseErrorMessage(response, 'Chat request failed')
    throw new Error(message)
  }

  if (!response.body) {
    throw new Error('Streaming is not supported in this browser.')
  }

  const reader = response.body.getReader()
  const decoder = new TextDecoder()
  let buffer = ''

  function dispatchBlock(rawBlock) {
    const lines = rawBlock.split(/\r?\n/)
    let eventType = 'message'
    const dataLines = []

    for (const line of lines) {
      if (line.startsWith('event:')) {
        eventType = line.slice(6).trim()
      } else if (line.startsWith('data:')) {
        dataLines.push(line.slice(5).trim())
      }
    }

    if (dataLines.length === 0) return
    const payload = JSON.parse(dataLines.join('\n'))

    if (eventType === 'sources') {
      onSources?.(payload)
    } else if (eventType === 'delta') {
      onDelta?.(payload.text || '')
    } else if (eventType === 'done') {
      onDone?.(payload)
    } else if (eventType === 'error') {
      onError?.(payload.detail || 'Streaming failed')
    }
  }

  while (true) {
    const { done, value } = await reader.read()
    if (done) break

    buffer += decoder.decode(value, { stream: true })
    const parts = buffer.split(/\r?\n\r?\n/)
    buffer = parts.pop() || ''

    for (const part of parts) {
      if (part.trim()) {
        dispatchBlock(part)
      }
    }
  }

  if (buffer.trim()) {
    dispatchBlock(buffer)
  }
}

async function authJsonRequest(path, token, options = {}) {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...options,
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${token}`,
      ...(options.headers || {}),
    },
  })

  if (!response.ok) {
    const message = await parseErrorMessage(response, 'Request failed')
    throw new Error(message)
  }

  return response.json()
}

export function fetchInterviewOptions(token) {
  return authJsonRequest('/api/interviews/options', token)
}

export function startInterviewSession(token, config) {
  return authJsonRequest('/api/interviews/start', token, {
    method: 'POST',
    body: JSON.stringify(config),
  })
}

export function fetchInterviewSession(token, sessionId) {
  return authJsonRequest(`/api/interviews/${sessionId}`, token)
}

export function submitInterviewAnswer(token, sessionId, turnId, answer) {
  return authJsonRequest(`/api/interviews/${sessionId}/answer`, token, {
    method: 'POST',
    body: JSON.stringify({ turn_id: turnId, answer }),
  })
}

export function requestInterviewFollowUp(token, sessionId) {
  return authJsonRequest(`/api/interviews/${sessionId}/follow-up`, token, {
    method: 'POST',
  })
}

export function advanceInterviewSession(token, sessionId) {
  return authJsonRequest(`/api/interviews/${sessionId}/next`, token, {
    method: 'POST',
  })
}

export function fetchDashboardSummary(token) {
  return authJsonRequest('/api/dashboard', token)
}

export { API_BASE_URL, GOOGLE_CLIENT_ID }

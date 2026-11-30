import { useEffect, useRef, useState } from 'react'
import { fetchChatFilters, streamPlacementChat } from '../api/client'
import { useAuth } from '../context/AuthContext'
import { ChatFiltersBar } from './ChatFiltersBar'
import { SourceCitations } from './SourceCitations'

const STARTER_PROMPTS = [
  'What questions were previously asked by KLA?',
  'What was the interview process for JP Morgan?',
  'What DSA topics were frequently asked by KLA?',
  'How should I prepare for Thorogood technical interviews?',
]

const EMPTY_FILTERS = {
  company_name: '',
  batch_year: '',
  interview_round: '',
  technical_domain: '',
}

export function PlacementChatbot() {
  const { token, signOut } = useAuth()
  const [filterOptions, setFilterOptions] = useState({
    companies: [],
    batches: [],
    rounds: [],
    domains: [],
  })
  const [filters, setFilters] = useState(EMPTY_FILTERS)
  const [topK, setTopK] = useState(null)
  const [useHybrid, setUseHybrid] = useState(true)
  const [messages, setMessages] = useState([])
  const [input, setInput] = useState('')
  const [isStreaming, setIsStreaming] = useState(false)
  const [errorBanner, setErrorBanner] = useState('')

  const abortControllerRef = useRef(null)
  const messagesEndRef = useRef(null)

  useEffect(() => {
    let cancelled = false
    fetchChatFilters(token)
      .then((data) => {
        if (!cancelled) {
          setFilterOptions(data)
        }
      })
      .catch((err) => {
        if (!cancelled) {
          setErrorBanner(err.message || 'Unable to load placement filters.')
        }
      })
    return () => {
      cancelled = true
    }
  }, [token])

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages])

  function handleFilterChange(field, value) {
    setFilters((prev) => ({ ...prev, [field]: value }))
  }

  function stopStreaming() {
    abortControllerRef.current?.abort()
    abortControllerRef.current = null
    setIsStreaming(false)
  }

  async function submitQuery(queryText) {
    const trimmed = queryText.trim()
    if (!trimmed || isStreaming) return

    setErrorBanner('')
    const userMsgId = `user-${Date.now()}`
    const assistantMsgId = `assistant-${Date.now() + 1}`

    setMessages((prev) => [
      ...prev,
      { id: userMsgId, role: 'user', text: trimmed },
      {
        id: assistantMsgId,
        role: 'assistant',
        text: '',
        sources: [],
        retrievalMode: useHybrid ? 'hybrid_rrf_auto' : 'semantic_auto',
        grounded: true,
        streaming: true,
      },
    ])
    setInput('')
    setIsStreaming(true)

    const controller = new AbortController()
    abortControllerRef.current = controller

    const activeFilters = {
      company_name: filters.company_name || null,
      batch_year: filters.batch_year || null,
      interview_round: filters.interview_round || null,
      technical_domain: filters.technical_domain || null,
    }

    try {
      await streamPlacementChat({
        token,
        query: trimmed,
        filters: activeFilters,
        topK,
        useHybrid,
        signal: controller.signal,
        onSources: (payload) => {
          setMessages((prev) =>
            prev.map((m) =>
              m.id === assistantMsgId
                ? {
                    ...m,
                    sources: payload.sources || [],
                    retrievalMode: payload.retrieval_mode || m.retrievalMode,
                    grounded: payload.grounded ?? true,
                  }
                : m,
            ),
          )
        },
        onDelta: (deltaText) => {
          setMessages((prev) =>
            prev.map((m) =>
              m.id === assistantMsgId ? { ...m, text: m.text + deltaText } : m,
            ),
          )
        },
        onDone: (payload) => {
          setMessages((prev) =>
            prev.map((m) =>
              m.id === assistantMsgId
                ? {
                    ...m,
                    streaming: false,
                    grounded: payload.grounded ?? m.grounded,
                  }
                : m,
            ),
          )
        },
        onError: (detail) => {
          setErrorBanner(detail)
          setMessages((prev) =>
            prev.map((m) =>
              m.id === assistantMsgId
                ? {
                    ...m,
                    streaming: false,
                    hasError: true,
                    text: m.text || `Error: ${detail}`,
                  }
                : m,
            ),
          )
        },
      })
    } catch (error) {
      if (error.name !== 'AbortError') {
        const message = error.message || 'Failed to stream response.'
        if (message.toLowerCase().includes('authentication')) {
          signOut()
          return
        }
        setErrorBanner(message)
        setMessages((prev) =>
          prev.map((m) =>
            m.id === assistantMsgId
              ? {
                  ...m,
                  streaming: false,
                  hasError: true,
                  text: m.text || `Error: ${message}`,
                }
              : m,
          ),
        )
      }
    } finally {
      abortControllerRef.current = null
      setIsStreaming(false)
      setMessages((prev) =>
        prev.map((m) =>
          m.id === assistantMsgId ? { ...m, streaming: false } : m,
        ),
      )
    }
  }

  function handleFormSubmit(event) {
    event.preventDefault()
    submitQuery(input)
  }

  return (
    <div className="space-y-4">
      <ChatFiltersBar
        options={filterOptions}
        filters={filters}
        topK={topK}
        useHybrid={useHybrid}
        onChangeFilter={handleFilterChange}
        onChangeTopK={setTopK}
        onToggleHybrid={setUseHybrid}
        onReset={() => {
          setFilters(EMPTY_FILTERS)
          setTopK(null)
        }}
      />

      {errorBanner && (
        <div
          role="alert"
          className="rounded-xl border border-rose-500/30 bg-rose-950/40 px-4 py-3 text-xs text-rose-200"
        >
          {errorBanner}
        </div>
      )}

      <section className="flex flex-col rounded-2xl border border-slate-800 bg-slate-900/75 shadow-xl">
        <div className="flex items-center justify-between border-b border-slate-800 px-5 py-3">
          <div>
            <h2 className="text-sm font-semibold text-white">
              Placement Intelligence Chatbot
            </h2>
            <p className="text-xs text-slate-400">
              Grounded answers with source citations from 2019–2023 PSG Tech records
            </p>
          </div>

          {messages.length > 0 && (
            <button
              type="button"
              onClick={() => setMessages([])}
              disabled={isStreaming}
              className="rounded-lg border border-slate-700 bg-slate-800 px-3 py-1 text-xs font-medium text-slate-300 transition hover:bg-slate-700 disabled:opacity-50"
            >
              Clear Chat
            </button>
          )}
        </div>

        <div className="h-[460px] overflow-y-auto p-5 space-y-4">
          {messages.length === 0 ? (
            <div className="flex h-full flex-col items-center justify-center text-center">
              <p className="text-sm font-semibold text-slate-200">
                Ask anything about past PSG Tech campus placements
              </p>
              <p className="mt-1 max-w-md text-xs text-slate-400">
                Select filters above or click a sample question below to query
                anonymized experiences across {filterOptions.companies.length || 33}{' '}
                companies.
              </p>
              <div className="mt-5 grid max-w-2xl grid-cols-1 gap-2.5 sm:grid-cols-2">
                {STARTER_PROMPTS.map((prompt) => (
                  <button
                    key={prompt}
                    type="button"
                    onClick={() => submitQuery(prompt)}
                    className="rounded-xl border border-slate-800 bg-slate-950/80 p-3 text-left text-xs text-slate-300 transition hover:border-emerald-500/40 hover:bg-slate-800/70"
                  >
                    {prompt}
                  </button>
                ))}
              </div>
            </div>
          ) : (
            messages.map((msg) => (
              <div
                key={msg.id}
                className={`flex ${
                  msg.role === 'user' ? 'justify-end' : 'justify-start'
                }`}
              >
                <div
                  className={`max-w-3xl rounded-2xl px-4 py-3 text-sm ${
                    msg.role === 'user'
                      ? 'bg-emerald-600 text-white'
                      : 'w-full border border-slate-800 bg-slate-950/80 text-slate-100'
                  }`}
                >
                  {msg.role === 'assistant' && (
                    <div className="mb-1.5 flex items-center gap-2 text-[11px]">
                      <span className="font-semibold text-emerald-400">
                        PlacementPrep AI
                      </span>
                      {!msg.streaming && msg.hasError && (
                        <span className="rounded bg-rose-500/15 px-1.5 py-0.5 text-[10px] text-rose-300">
                          Error
                        </span>
                      )}
                      {!msg.streaming && !msg.hasError && !msg.grounded && (
                        <span className="rounded bg-amber-500/15 px-1.5 py-0.5 text-[10px] text-amber-300">
                          No matching records
                        </span>
                      )}
                      {msg.streaming && (
                        <span className="text-[10px] text-slate-400">
                          Streaming...
                        </span>
                      )}
                    </div>
                  )}

                  <div className="whitespace-pre-wrap leading-relaxed">
                    {msg.text || (msg.streaming ? 'Retrieving records...' : '')}
                    {msg.streaming && (
                      <span className="ml-1 inline-block h-3.5 w-1.5 animate-pulse bg-emerald-400 align-middle" />
                    )}
                  </div>

                  {msg.role === 'assistant' && (
                    <SourceCitations
                      sources={msg.sources}
                      retrievalMode={msg.retrievalMode}
                    />
                  )}
                </div>
              </div>
            ))
          )}
          <div ref={messagesEndRef} />
        </div>

        <form
          onSubmit={handleFormSubmit}
          className="border-t border-slate-800 p-4"
        >
          <div className="flex gap-3">
            <input
              type="text"
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder="Ask about company rounds, DSA topics, or interview preparation..."
              maxLength={1000}
              disabled={isStreaming}
              className="flex-1 rounded-xl border border-slate-700 bg-slate-950 px-4 py-2.5 text-sm text-white placeholder-slate-500 outline-none transition focus:border-emerald-500 disabled:opacity-60"
            />
            {isStreaming ? (
              <button
                type="button"
                onClick={stopStreaming}
                className="rounded-xl bg-rose-600 px-5 py-2.5 text-sm font-semibold text-white transition hover:bg-rose-500"
              >
                Stop
              </button>
            ) : (
              <button
                type="submit"
                disabled={input.trim().length < 2}
                className="rounded-xl bg-emerald-600 px-5 py-2.5 text-sm font-semibold text-white transition hover:bg-emerald-500 disabled:cursor-not-allowed disabled:opacity-50"
              >
                Ask AI
              </button>
            )}
          </div>
        </form>
      </section>
    </div>
  )
}


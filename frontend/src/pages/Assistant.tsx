import { useEffect, useState, useRef } from 'react'
import { assistantApi } from '../services/api'
import { Send, Loader2, Trash2, Bot, MessageSquare, CheckCircle, AlertCircle, Copy } from 'lucide-react'
import { clsx } from 'clsx'

interface AssistantMessage {
  id: number
  role: 'user' | 'assistant'
  content: string
  source?: string
  created_at: string
}

interface AssistantStatus {
  ai_available: boolean
  grounded_in: Record<string, any>
  digest: string
  providers?: Record<string, boolean>
  default_provider?: string | null
}

export default function Assistant() {
  const [messages, setMessages] = useState<AssistantMessage[]>([])
  const [history, setHistory] = useState<AssistantMessage[]>([])
  const [input, setInput] = useState('')
  const [loading, setLoading] = useState(true)
  const [sending, setSending] = useState(false)
  const [error, setError] = useState('')
  const [success, setSuccess] = useState('')
  const [useLlm, setUseLlm] = useState(true)
  const [status, setStatus] = useState<AssistantStatus | null>(null)

  const messagesEndRef = useRef<HTMLDivElement>(null)
  const inputRef = useRef<HTMLTextAreaElement>(null)

  useEffect(() => {
    fetchHistory()
    fetchStatus()
  }, [])

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages])

  const fetchHistory = async () => {
    try {
      const history = await assistantApi.getAssistantHistory(100)
      const historyData = history.reverse() // Oldest first
      setHistory(historyData)
      setMessages(historyData)
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Failed to load history')
    } finally {
      setLoading(false)
    }
  }

  const fetchStatus = async () => {
    try {
      const response = await assistantApi.getAssistantStatus()
      // API client returns unwrapped response data
      setStatus(response as any)
    } catch (err) {
      // Ignore
    }
  }

  const handleSend = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!input.trim() || sending) return

    const userMessage = input.trim()
    setInput('')
    setSending(true)
    setError('')

    // Add user message immediately
    const tempUserMsg: AssistantMessage = {
      id: Date.now(),
      role: 'user',
      content: userMessage,
      created_at: new Date().toISOString(),
    }
    setMessages(prev => [...prev, tempUserMsg])

    try {
      const result = await assistantApi.askAssistant(userMessage, useLlm)
      const assistantMessage: AssistantMessage = {
        id: Date.now() + 1,
        role: 'assistant',
        content: result.answer,
        source: result.source,
        created_at: new Date().toISOString(),
      }
      setMessages(prev => [...prev, assistantMessage])
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Failed to get response')
      // Remove temp user message on error
      setMessages(prev => prev.slice(0, -1))
    } finally {
      setSending(false)
      fetchHistory() // Refresh to get server-side stored messages
    }
  }

  const handleClearHistory = async () => {
    if (!confirm('Clear all chat history?')) return
    try {
      await assistantApi.clearAssistantHistory()
      setMessages([])
      setHistory([])
      setSuccess('History cleared')
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Failed to clear history')
    }
  }

  const copyToClipboard = (text: string) => {
    navigator.clipboard.writeText(text)
    setSuccess('Copied to clipboard')
    setTimeout(() => setSuccess(''), 2000)
  }

  const formatTime = (dateStr: string) => new Date(dateStr).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })

  if (loading) {
    return (
      <div className="flex items-center justify-center h-64">
        <div className="animate-spin rounded-full h-12 w-12 border-4 border-primary-500 border-t-transparent" />
      </div>
    )
  }

  return (
    <div className="h-[calc(100vh-200px)] min-h-[500px] flex flex-col">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4 mb-4">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">AI Assistant</h1>
          <p className="text-gray-600 mt-1">Ask questions about your job search</p>
        </div>
        <div className="flex items-center gap-3">
          <label className="flex items-center gap-2 text-sm text-gray-700">
            <input
              type="checkbox"
              checked={useLlm}
              onChange={e => setUseLlm(e.target.checked)}
              className="w-4 h-4 text-primary-600 border-gray-300 rounded focus:ring-primary-500"
            />
            Use AI
          </label>
          {history.length > 0 && (
            <button
              onClick={handleClearHistory}
              className="btn-secondary text-sm"
            >
              <Trash2 className="w-4 h-4 mr-1" />
              Clear
            </button>
          )}
        </div>
      </div>

      {error && (
        <div className="p-3 rounded-lg bg-red-50 border border-red-200 text-red-700 text-sm flex items-center gap-2 mb-4" role="alert">
          <AlertCircle className="w-4 h-4 flex-shrink-0" />
          {error}
        </div>
      )}

      {success && (
        <div className="p-3 rounded-lg bg-green-50 border border-green-200 text-green-700 text-sm flex items-center gap-2 mb-4" role="status">
          <CheckCircle className="w-4 h-4 flex-shrink-0" />
          {success}
        </div>
      )}

      {/* Status indicator */}
      {status && (
        <div className="mb-4 p-3 rounded-lg bg-gray-50 flex items-center gap-4 text-sm text-gray-600">
          <Bot className="w-5 h-5 text-primary-600" />
          <span>AI: {status.ai_available ? 'Available' : 'Not available'}</span>
          {status.providers && (
            <>
              <span>Providers: {Object.entries(status.providers).filter(([, v]) => v).map(([k]) => k).join(', ') || 'None configured'}</span>
              {status.default_provider && (
                <span className="badge-secondary">Default: {status.default_provider}</span>
              )}
            </>
          )}
        </div>
      )}

      {/* Messages */}
      <div className="flex-1 overflow-y-auto space-y-4 pb-4" role="log" aria-live="polite">
        {messages.length === 0 ? (
          <div className="flex flex-col items-center justify-center h-full text-gray-400">
            <Bot className="w-16 h-16 mb-4" />
            <p className="text-lg">Start a conversation</p>
            <p className="text-sm">Ask about your applications, skills, interviews, or career strategy</p>
          </div>
        ) : (
          messages.map((msg) => (
            <div key={msg.id} className={clsx('flex gap-3', msg.role === 'user' && 'flex-row-reverse')}>
              <div className={clsx('w-8 h-8 rounded-full flex items-center justify-center flex-shrink-0', msg.role === 'user' ? 'bg-primary-100' : 'bg-gray-100')}>
                {msg.role === 'user' ? (
                  <MessageSquare className="w-4 h-4 text-primary-600" />
                ) : (
                  <Bot className="w-4 h-4 text-gray-600" />
                )}
              </div>
              <div className={clsx('max-w-[70%]', msg.role === 'user' ? 'text-right' : 'text-left')}>
                <div className={clsx('inline-block px-4 py-2 rounded-2xl', msg.role === 'user' ? 'bg-primary-600 text-white' : 'bg-gray-100 text-gray-900')}>
                  <p className="whitespace-pre-wrap">{msg.content}</p>
                </div>
                <div className="flex items-center justify-end gap-2 mt-1 text-xs text-gray-400">
                  <span>{formatTime(msg.created_at)}</span>
                  {msg.role === 'assistant' && msg.source && (
                    <span className={clsx('px-1.5 py-0.5 rounded text-[10px]', msg.source.startsWith('llm') ? 'bg-purple-100 text-purple-700' : 'bg-green-100 text-green-700')}>
                      {msg.source}
                    </span>
                  )}
                  {msg.role === 'assistant' && (
                    <button
                      onClick={() => copyToClipboard(msg.content)}
                      className="p-1 hover:text-gray-600"
                      title="Copy"
                    >
                      <Copy className="w-3 h-3" />
                    </button>
                  )}
                </div>
              </div>
            </div>
          ))
        )}
        <div ref={messagesEndRef} />
      </div>

      {/* Input */}
      <form onSubmit={handleSend} className="border-t border-gray-200 pt-4">
        <div className="flex gap-2">
          <textarea
            ref={inputRef}
            value={input}
            onChange={e => setInput(e.target.value)}
            onKeyDown={e => e.key === 'Enter' && !e.shiftKey && (e.preventDefault(), handleSend(e))}
            placeholder="Ask about your job search... (Shift+Enter for new line)"
            rows={1}
            className="flex-1 input resize-none"
            disabled={sending}
            style={{ minHeight: '44px', maxHeight: '150px' }}
          />
          <button
            type="submit"
            disabled={sending || !input.trim()}
            className="btn-primary self-end mb-1"
            aria-label="Send message"
          >
            {sending ? <Loader2 className="animate-spin w-5 h-5" /> : <Send className="w-5 h-5" />}
          </button>
        </div>
        <p className="text-xs text-gray-500 mt-2">
          Examples: "What's my application pipeline?", "Which skills am I missing for job #5?", "Help me prepare for a behavioral interview", "Summarize my resume gaps"
        </p>
      </form>
    </div>
  )
}
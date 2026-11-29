import { useEffect, useState } from 'react'
import { interviewApi, jobApi } from '../services/api'
import { Plus, Loader2, AlertCircle, CheckCircle, Bot, MessageSquare, Trash2, X, Sparkles, Target } from 'lucide-react'
import { clsx } from 'clsx'

interface InterviewSession {
  id: number
  job_id?: number
  topic?: string
  questions: InterviewQuestion[]
  current_question: number
  status: 'in_progress' | 'completed'
  readiness_score?: number
  debrief_summary?: string
  created_at: string
  completed_at?: string
  job?: { id: number; title: string; company: string }
}

interface InterviewQuestion {
  id: number
  question: string
  category: 'technical' | 'behavioral' | 'situational'
  user_answer?: string
  feedback?: string
  source?: string
}

interface Job {
  id: number
  title: string
  company: string
}

export default function Interview() {
  const [sessions, setSessions] = useState<InterviewSession[]>([])
  const [jobs, setJobs] = useState<Job[]>([])
  const [loading, setLoading] = useState(true)
  const [creating, setCreating] = useState(false)
  const [answering, setAnswering] = useState<Record<number, boolean>>({})
  const [completing, setCompleting] = useState<Record<number, boolean>>({})
  const [deleting, setDeleting] = useState<Record<number, boolean>>({})
  const [error, setError] = useState('')
  const [success, setSuccess] = useState('')
  const [showCreateModal, setShowCreateModal] = useState(false)
  const [activeSession, setActiveSession] = useState<InterviewSession | null>(null)
  const [useLlm, setUseLlm] = useState(true)

  const [createForm, setCreateForm] = useState({
    job_id: '',
    topic: '',
    count: 5,
  })

  useEffect(() => {
    fetchData()
  }, [])

  const fetchData = async () => {
    try {
      setLoading(true)
      const [sessions, jobs] = await Promise.all([
        interviewApi.listInterviewSessions(),
        jobApi.listJobs({ limit: 100 }),
      ])
      setSessions(sessions)
      setJobs(jobs)
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Failed to load sessions')
    } finally {
      setLoading(false)
    }
  }

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault()
    setCreating(true)
    setError('')
    try {
      const payload = {
        job_id: createForm.job_id ? parseInt(createForm.job_id) : undefined,
        topic: createForm.topic || undefined,
        count: createForm.count,
        use_llm: useLlm,
      }
      const session = await interviewApi.createInterviewSession(payload)
      setSuccess('Interview session created')
      setShowCreateModal(false)
      setCreateForm({ job_id: '', topic: '', count: 5 })
      fetchData()
      // Open the new session
      setActiveSession(session)
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Failed to create session')
    } finally {
      setCreating(false)
    }
  }

  const handleAnswer = async (sessionId: number, questionId: number, answer: string) => {
    setAnswering(prev => ({ ...prev, [questionId]: true }))
    try {
      const result = await interviewApi.answerQuestion(sessionId, questionId, answer, useLlm)
      setSessions(prev => prev.map(s => {
        if (s.id === sessionId) {
          const updated = { ...s, questions: s.questions.map(q =>
            q.id === questionId ? { ...q, user_answer: answer, feedback: result.feedback, source: result.source } : q
          ), current_question: result.next_question_index }
          return updated
        }
        return s
      }))
      if (activeSession?.id === sessionId) {
        setActiveSession(prev => prev ? {
          ...prev,
          questions: prev.questions.map(q =>
            q.id === questionId ? { ...q, user_answer: answer, feedback: result.feedback, source: result.source } : q
          ),
          current_question: result.next_question_index,
        } : null)
      }
      setSuccess('Answer recorded')
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Failed to record answer')
    } finally {
      setAnswering(prev => ({ ...prev, [questionId]: false }))
    }
  }

  const handleComplete = async (sessionId: number) => {
    setCompleting(prev => ({ ...prev, [sessionId]: true }))
    try {
      const result = await interviewApi.completeSession(sessionId)
      setSessions(prev => prev.map(s => s.id === sessionId ? result : s))
      if (activeSession?.id === sessionId) {
        setActiveSession(result)
      }
      setSuccess(`Session completed! Readiness score: ${result.readiness_score}%`)
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Failed to complete session')
    } finally {
      setCompleting(prev => ({ ...prev, [sessionId]: false }))
    }
  }

  const handleDelete = async (id: number) => {
    if (!confirm('Delete this interview session?')) return
    setDeleting(prev => ({ ...prev, [id]: true }))
    try {
      await interviewApi.deleteInterviewSession(id)
      setSuccess('Session deleted')
      fetchData()
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Failed to delete')
    } finally {
      setDeleting(prev => ({ ...prev, [id]: false }))
    }
  }

  const formatDate = (dateStr: string) => new Date(dateStr).toLocaleDateString()

  const getCategoryColor = (category: string) => {
    switch (category) {
      case 'technical': return 'bg-blue-100 text-blue-700'
      case 'behavioral': return 'bg-green-100 text-green-700'
      case 'situational': return 'bg-purple-100 text-purple-700'
      default: return 'bg-gray-100 text-gray-700'
    }
  }

  const getCategoryIcon = (category: string) => {
    switch (category) {
      case 'technical': return <Target className="w-3 h-3" />
      case 'behavioral': return <MessageSquare className="w-3 h-3" />
      case 'situational': return <Sparkles className="w-3 h-3" />
      default: return <Bot className="w-3 h-3" />
    }
  }

  const openSession = (session: InterviewSession) => {
    setActiveSession(session)
  }

  const closeSession = () => {
    setActiveSession(null)
  }

  if (loading) {
    return (
      <div className="flex items-center justify-center h-64">
        <div role="status" className="animate-spin rounded-full h-12 w-12 border-4 border-primary-500 border-t-transparent" />
      </div>
    )
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">Interview Prep</h1>
          <p className="text-gray-600 mt-1">Practice interview questions and get feedback</p>
        </div>
        <button onClick={() => setShowCreateModal(true)} className="btn-primary">
          <Plus className="w-4 h-4 mr-2" />
          New Session
        </button>
      </div>

      {error && (
        <div className="p-4 rounded-lg bg-red-50 border border-red-200 text-red-700 flex items-center gap-2" role="alert">
          <AlertCircle className="w-5 h-5 flex-shrink-0" />
          {error}
        </div>
      )}

      {success && (
        <div className="p-4 rounded-lg bg-green-50 border border-green-200 text-green-700 flex items-center gap-2" role="status">
          <CheckCircle className="w-5 h-5 flex-shrink-0" />
          {success}
        </div>
      )}

      {/* Sessions List or Active Session */}
      {activeSession ? (
        <div className="card">
          <div className="card-body">
            <div className="flex items-center justify-between mb-6">
              <div>
                <h2 className="text-xl font-semibold text-gray-900">
                  {activeSession.job?.title ? `${activeSession.job.title} at ${activeSession.job.company}` : activeSession.topic || 'Custom Topic'}
                </h2>
                <p className="text-gray-500 mt-1">
                  Question {activeSession.current_question + 1} of {activeSession.questions.length}
                  {activeSession.status === 'completed' && ' — Completed'}
                </p>
              </div>
              <button onClick={closeSession} className="btn-secondary">Back to Sessions</button>
            </div>

            {activeSession.status === 'completed' ? (
              <div className="space-y-6">
                <div className="text-center p-6 rounded-xl bg-primary-50">
                  <div className="text-4xl font-bold text-primary-600">{activeSession.readiness_score}%</div>
                  <div className="text-gray-600 mt-1">Readiness Score</div>
                </div>
                {activeSession.debrief_summary && (
                  <div>
                    <h3 className="font-semibold text-gray-900 mb-2">Debrief Summary</h3>
                    <p className="text-gray-700 whitespace-pre-wrap">{activeSession.debrief_summary}</p>
                  </div>
                )}
                <div className="space-y-4">
                  {activeSession.questions.map((q) => (
                    <div key={q.id} className="card">
                      <div className="card-body">
                        <div className="flex items-start gap-3">
                          <span className={clsx('px-2 py-1 rounded-full text-xs font-medium', getCategoryColor(q.category))}>
                            {getCategoryIcon(q.category)}
                            {q.category}
                          </span>
                        </div>
                        <p className="mt-3 font-medium text-gray-900">{q.question}</p>
                        {q.user_answer && (
                          <div className="mt-3 p-3 rounded-lg bg-gray-50">
                            <p className="text-sm font-medium text-gray-500">Your Answer</p>
                            <p className="text-gray-900 mt-1 whitespace-pre-wrap">{q.user_answer}</p>
                          </div>
                        )}
                        {q.feedback && (
                          <div className="mt-3 p-3 rounded-lg bg-primary-50 border border-primary-100">
                            <p className="text-sm font-medium text-primary-700">Feedback</p>
                            <p className="text-primary-900 mt-1 whitespace-pre-wrap">{q.feedback}</p>
                            <p className="text-xs text-primary-500 mt-2">Source: {q.source}</p>
                          </div>
                        )}
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            ) : (
              <div>
                {activeSession.questions.map((q, index) => (
                  <div key={q.id} className={clsx('card mb-4', index === activeSession.current_question && 'ring-2 ring-primary-500')}>
                    <div className="card-body">
                      <div className="flex items-start justify-between gap-3">
                        <div className="flex-1">
                          <div className="flex items-center gap-2 mb-2">
                            <span className={clsx('px-2 py-1 rounded-full text-xs font-medium', getCategoryColor(q.category))}>
                              {getCategoryIcon(q.category)}
                              {q.category}
                            </span>
                            {index === activeSession.current_question && (
                              <span className="px-2 py-1 rounded-full text-xs font-medium bg-primary-100 text-primary-700">
                                Current
                              </span>
                            )}
                            {q.user_answer && (
                              <span className="px-2 py-1 rounded-full text-xs font-medium bg-green-100 text-green-700">
                                Answered
                              </span>
                            )}
                          </div>
                          <p className="text-lg font-medium text-gray-900">{q.question}</p>
                        </div>
                      </div>

                      {index === activeSession.current_question && !q.user_answer && (
                        <div className="mt-4">
                          <label className="label">Your Answer</label>
                          <textarea
                            rows={4}
                            className="input"
                            placeholder="Type your answer here..."
                            onKeyDown={e => e.key === 'Enter' && !e.shiftKey && e.preventDefault()}
                            onBlur={e => handleAnswer(activeSession.id, q.id, e.target.value)}
                          />
                        </div>
                      )}

                      {q.user_answer && (
                        <div className="mt-4 p-3 rounded-lg bg-gray-50">
                          <p className="text-sm font-medium text-gray-500">Your Answer</p>
                          <p className="text-gray-900 mt-1 whitespace-pre-wrap">{q.user_answer}</p>
                        </div>
                      )}

                      {q.feedback && (
                        <div className="mt-4 p-3 rounded-lg bg-primary-50 border border-primary-100">
                          <p className="text-sm font-medium text-primary-700">Feedback</p>
                          <p className="text-primary-900 mt-1 whitespace-pre-wrap">{q.feedback}</p>
                          <p className="text-xs text-primary-500 mt-2">Source: {q.source}</p>
                        </div>
                      )}

                      {index === activeSession.current_question && q.user_answer && (
                        <div className="mt-4 flex gap-2">
                          {activeSession.current_question < activeSession.questions.length - 1 ? (
                            <button
                              onClick={() => {}}
                              className="btn-primary"
                              disabled={answering[q.id]}
                            >
                              Next Question
                            </button>
                          ) : (
                            <button
                              onClick={() => handleComplete(activeSession.id)}
                              disabled={completing[activeSession.id]}
                              className="btn-primary"
                            >
                              {completing[activeSession.id] ? (
                                <>
                                  <Loader2 className="animate-spin w-4 h-4 mr-2" />
                                  Completing...
                                </>
                              ) : (
                                'Complete Session'
                              )}
                            </button>
                          )}
                        </div>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      ) : (
        <div className="card">
          <div className="overflow-x-auto">
            <table className="w-full">
              <thead>
                <tr className="border-b border-gray-200">
                  <th className="text-left p-4 font-medium text-gray-500">Session</th>
                  <th className="text-left p-4 font-medium text-gray-500 hidden md:table-cell">Job / Topic</th>
                  <th className="text-left p-4 font-medium text-gray-500 hidden lg:table-cell">Questions</th>
                  <th className="text-left p-4 font-medium text-gray-500 hidden lg:table-cell">Progress</th>
                  <th className="text-left p-4 font-medium text-gray-500 hidden xl:table-cell">Score</th>
                  <th className="text-left p-4 font-medium text-gray-500 hidden xl:table-cell">Created</th>
                  <th className="text-right p-4 font-medium text-gray-500">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-100">
                {sessions.length === 0 ? (
                  <tr>
                    <td colSpan={7} className="text-center py-12 text-gray-500">
                      <Bot className="w-12 h-12 mx-auto text-gray-300 mb-3" />
                      <p>No interview sessions yet. Click "New Session" to start practicing.</p>
                    </td>
                  </tr>
                ) : (
                  sessions.map((session) => (
                    <tr key={session.id} className="hover:bg-gray-50">
                      <td className="p-4">
                        <button
                          onClick={() => openSession(session)}
                          className="font-medium text-gray-900 hover:text-primary-600 text-left w-full"
                        >
                          {session.job?.title ? `${session.job.title} at ${session.job.company}` : session.topic || 'Custom Topic'}
                        </button>
                      </td>
                      <td className="p-4 hidden md:table-cell">
                        {session.job ? (
                          <span className="text-gray-700">{session.job.title}</span>
                        ) : (
                          <span className="text-gray-500">{session.topic}</span>
                        )}
                      </td>
                      <td className="p-4 hidden lg:table-cell">{session.questions.length}</td>
                      <td className="p-4 hidden lg:table-cell">
                        {session.status === 'completed' ? (
                          <span className="badge-secondary bg-green-100 text-green-700">Completed</span>
                        ) : (
                          <span className="badge-secondary bg-blue-100 text-blue-700">
                            {session.current_question + 1} / {session.questions.length}
                          </span>
                        )}
                      </td>
                      <td className="p-4 hidden xl:table-cell">
                        {session.readiness_score !== undefined ? (
                          <span className="font-semibold text-primary-600">{session.readiness_score}%</span>
                        ) : (
                          <span className="text-gray-400">—</span>
                        )}
                      </td>
                      <td className="p-4 hidden xl:table-cell text-sm text-gray-500">{formatDate(session.created_at)}</td>
                      <td className="p-4 text-right">
                        <div className="flex items-center justify-end gap-2">
                          {session.status === 'in_progress' && (
                            <button
                              onClick={() => openSession(session)}
                              className="btn-primary text-sm px-3 py-1.5"
                            >
                              Continue
                            </button>
                          )}
                          {session.status === 'completed' && (
                            <button
                              onClick={() => openSession(session)}
                              className="btn-secondary text-sm px-3 py-1.5"
                            >
                              Review
                            </button>
                          )}
                          <button
                            onClick={() => handleDelete(session.id)}
                            disabled={deleting[session.id]}
                            className="p-2 rounded-lg text-gray-500 hover:bg-red-50 hover:text-red-600 disabled:opacity-50"
                            title="Delete"
                          >
                            {deleting[session.id] ? <Loader2 className="animate-spin w-4 h-4" /> : <Trash2 className="w-4 h-4" />}
                          </button>
                        </div>
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* Create Modal */}
      {showCreateModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/50">
          <div className="w-full max-w-md bg-white rounded-xl shadow-xl">
            <div className="p-6">
              <div className="flex items-center justify-between mb-4">
                <h2 className="text-xl font-semibold text-gray-900">New Interview Session</h2>
                <button onClick={() => setShowCreateModal(false)} className="text-gray-400 hover:text-gray-600">
                  <X className="w-5 h-5" />
                </button>
              </div>
              <form onSubmit={handleCreate} className="space-y-4">
                <div>
                  <label htmlFor="session_job" className="label">Job (Optional)</label>
                  <select
                    id="session_job"
                    value={createForm.job_id}
                    onChange={e => setCreateForm(prev => ({ ...prev, job_id: e.target.value }))}
                    className="input"
                  >
                    <option value="">Custom topic instead</option>
                    {jobs.map(j => (
                      <option key={j.id} value={j.id}>{j.title} — {j.company}</option>
                    ))}
                  </select>
                </div>
                <div>
                  <label htmlFor="session_topic" className="label">Custom Topic</label>
                  <input
                    id="session_topic"
                    type="text"
                    value={createForm.topic}
                    onChange={e => setCreateForm(prev => ({ ...prev, topic: e.target.value }))}
                    className="input"
                    placeholder="e.g., System Design, Behavioral, Python"
                  />
                </div>
                <div>
                  <label htmlFor="session_count" className="label">Number of Questions</label>
                  <input
                    id="session_count"
                    type="number"
                    min="1"
                    max="20"
                    value={createForm.count}
                    onChange={e => setCreateForm(prev => ({ ...prev, count: parseInt(e.target.value) }))}
                    className="input"
                  />
                </div>
                <label className="flex items-center gap-2">
                  <input
                    type="checkbox"
                    checked={useLlm}
                    onChange={e => setUseLlm(e.target.checked)}
                    className="w-4 h-4 text-primary-600 border-gray-300 rounded focus:ring-primary-500"
                  />
                  <span className="text-sm text-gray-700">Use AI for questions & feedback (uncheck for deterministic)</span>
                </label>
                <div className="flex justify-end gap-3 pt-4">
                  <button type="button" onClick={() => setShowCreateModal(false)} className="btn-secondary" disabled={creating}>
                    Cancel
                  </button>
                  <button type="submit" className="btn-primary" disabled={creating}>
                    {creating ? <><Loader2 className="animate-spin w-4 h-4 mr-2" />Creating...</> : 'Create Session'}
                  </button>
                </div>
              </form>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
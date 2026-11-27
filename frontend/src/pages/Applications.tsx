import { useEffect, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { applicationApi, jobApi } from '../services/api'
import {
  Plus, Search, Filter, Kanban, List,
  Briefcase, Clock, Trash2,
  ArrowRight, MoreVertical, X,
  Loader2, AlertCircle, CheckCircle, Target,
} from 'lucide-react'
import { clsx } from 'clsx'
import type { DropResult } from 'react-beautiful-dnd'
import { DragDropContext, Droppable, Draggable } from 'react-beautiful-dnd'

const STATUSES = [
  { key: 'interested', label: 'Interested', color: 'bg-gray-100 text-gray-700' },
  { key: 'applied', label: 'Applied', color: 'bg-blue-100 text-blue-700' },
  { key: 'screening_call', label: 'Screening', color: 'bg-purple-100 text-purple-700' },
  { key: 'technical_interview', label: 'Technical', color: 'bg-indigo-100 text-indigo-700' },
  { key: 'behavioral_interview', label: 'Behavioral', color: 'bg-violet-100 text-violet-700' },
  { key: 'final_interview', label: 'Final', color: 'bg-pink-100 text-pink-700' },
  { key: 'assessment', label: 'Assessment', color: 'bg-amber-100 text-amber-700' },
  { key: 'reference_check', label: 'References', color: 'bg-teal-100 text-teal-700' },
  { key: 'offer', label: 'Offer', color: 'bg-green-100 text-green-700' },
  { key: 'negotiating', label: 'Negotiating', color: 'bg-orange-100 text-orange-700' },
  { key: 'accepted', label: 'Accepted', color: 'bg-emerald-100 text-emerald-700' },
  { key: 'rejected', label: 'Rejected', color: 'bg-red-100 text-red-700' },
  { key: 'withdrawn', label: 'Withdrawn', color: 'bg-slate-100 text-slate-700' },
] as const

type StatusKey = typeof STATUSES[number]['key']

interface Application {
  id: number
  job_id: number
  status: StatusKey
  notes?: string
  applied_at?: string
  updated_at: string
  job?: {
    id: number
    title: string
    company: string
    location?: string
    remote: boolean
  }
  resume_id?: number
  match_score?: number
}

interface Job {
  id: number
  title: string
  company: string
}

interface BoardColumn {
  status: StatusKey
  applications: Application[]
}

export default function Applications() {
  const [searchParams, setSearchParams] = useSearchParams()
  const [applications, setApplications] = useState<Application[]>([])
  const [jobs, setJobs] = useState<Job[]>([])
  const [board, setBoard] = useState<BoardColumn[]>([])
  const [loading, setLoading] = useState(true)
  const [creating, setCreating] = useState(false)
  const [updating, setUpdating] = useState<Record<number, boolean>>({})
  const [deleting, setDeleting] = useState<Record<number, boolean>>({})
  const [error, setError] = useState('')
  const [success, setSuccess] = useState('')
  const [viewMode, setViewMode] = useState<'kanban' | 'table'>('kanban')
  const [showCreateModal, setShowCreateModal] = useState(false)
  const [showNotesModal, setShowNotesModal] = useState<Application | null>(null)
  const [notesText, setNotesText] = useState('')

  const [filters, setFilters] = useState({
    status: searchParams.get('status') || '',
    q: searchParams.get('q') || '',
    limit: 50,
    offset: 0,
  })

  const [createForm, setCreateForm] = useState({
    job_id: '',
    status: 'interested' as StatusKey,
    notes: '',
    resume_id: '',
  })

  useEffect(() => {
    fetchData()
  }, [filters.status, filters.q])

  const fetchData = async () => {
    try {
      setLoading(true)
      const [apps, jobs, boardRes] = await Promise.all([
        applicationApi.listApplications(filters),
        jobApi.listJobs({ limit: 200 }),
        applicationApi.getBoard(),
      ])
      setApplications(apps)
      setJobs(jobs)
      // Convert board columns object to array of {status, applications} objects
      const columnsArray = boardRes.columns
        ? Object.entries(boardRes.columns).map(([status, applications]) => ({
            status: status.toLowerCase() as StatusKey,
            applications: applications as Application[],
          }))
        : []
      setBoard(columnsArray)
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Failed to load applications')
    } finally {
      setLoading(false)
    }
  }

  const handleFilterChange = (key: string, value: string) => {
    setFilters(prev => ({ ...prev, [key]: value, offset: 0 }))
    const params = new URLSearchParams()
    if (value) params.set(key, value)
    setSearchParams(params)
  }

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!createForm.job_id) return
    setCreating(true)
    setError('')
    try {
      await applicationApi.createApplication(parseInt(createForm.job_id), {
        status: createForm.status,
        notes: createForm.notes || undefined,
      })
      setSuccess('Application created')
      setShowCreateModal(false)
      setCreateForm({ job_id: '', status: 'interested', notes: '', resume_id: '' })
      fetchData()
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Failed to create application')
    } finally {
      setCreating(false)
    }
  }

  const handleStatusChange = async (appId: number, newStatus: StatusKey) => {
    setUpdating(prev => ({ ...prev, [appId]: true }))
    try {
      await applicationApi.updateApplication(appId, { status: newStatus })
      setApplications(prev => prev.map(a => a.id === appId ? { ...a, status: newStatus, updated_at: new Date().toISOString() } : a))
      fetchData() // Refresh board
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Failed to update status')
      fetchData() // Revert on error
    } finally {
      setUpdating(prev => ({ ...prev, [appId]: false }))
    }
  }

  const handleNotesSave = async () => {
    if (!showNotesModal) return
    try {
      await applicationApi.updateApplication(showNotesModal.id, { notes: notesText })
      setApplications(prev => prev.map(a => a.id === showNotesModal.id ? { ...a, notes: notesText } : a))
      setShowNotesModal(null)
      setSuccess('Notes updated')
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Failed to save notes')
    }
  }

  const handleDelete = async (id: number) => {
    if (!confirm('Delete this application?')) return
    setDeleting(prev => ({ ...prev, [id]: true }))
    try {
      await applicationApi.deleteApplication(id)
      setSuccess('Application deleted')
      fetchData()
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Failed to delete')
    } finally {
      setDeleting(prev => ({ ...prev, [id]: false }))
    }
  }

  const handleDragEnd = (result: DropResult) => {
    if (!result.destination) return
    const { draggableId, source, destination } = result
    if (source.droppableId === destination.droppableId && source.index === destination.index) return

    const appId = parseInt(draggableId)
    const newStatus = destination.droppableId as StatusKey
    handleStatusChange(appId, newStatus)
  }

  const formatDate = (dateStr?: string) => dateStr ? new Date(dateStr).toLocaleDateString() : '—'

  const statusColumns = STATUSES.map(s => ({
    ...s,
    apps: board.find(c => c.status === s.key)?.applications || [],
  }))

  if (loading) {
    return (
      <div className="flex items-center justify-center h-64" data-testid="loading-spinner">
        <div className="animate-spin rounded-full h-12 w-12 border-4 border-primary-500 border-t-transparent" />
      </div>
    )
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">Applications</h1>
          <p className="text-gray-600 mt-1">Track your job applications across the pipeline</p>
        </div>
        <div className="flex gap-3">
          <button
            onClick={() => setViewMode(v => v === 'kanban' ? 'table' : 'kanban')}
            className={clsx('btn-secondary', viewMode === 'kanban' && 'bg-primary-50 text-primary-700')}
          >
            {viewMode === 'kanban' ? <List className="w-4 h-4" /> : <Kanban className="w-4 h-4" />}
          </button>
          <button onClick={() => setShowCreateModal(true)} className="btn-primary">
            <Plus className="w-4 h-4 mr-2" />
            New Application
          </button>
        </div>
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

      {/* Filters */}
      <div className="card">
        <div className="card-body">
          <div className="flex flex-col lg:flex-row gap-4">
            <div className="relative flex-1">
              <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-5 h-5 text-gray-400" />
              <input
                type="text"
                value={filters.q}
                onChange={e => handleFilterChange('q', e.target.value)}
                placeholder="Search applications..."
                className="input pl-10"
              />
            </div>
            <div className="relative w-full sm:w-48">
              <Filter className="absolute left-3 top-1/2 -translate-y-1/2 w-5 h-5 text-gray-400" />
              <select
                value={filters.status}
                onChange={e => handleFilterChange('status', e.target.value)}
                className="input pl-10 appearance-none"
              >
                <option value="">All Statuses</option>
                {STATUSES.map(s => (
                  <option key={s.key} value={s.key}>{s.label}</option>
                ))}
              </select>
            </div>
          </div>
        </div>
      </div>

      {/* Kanban Board */}
      {viewMode === 'kanban' && (
        <DragDropContext onDragEnd={handleDragEnd}>
          <div className="flex gap-4 overflow-x-auto pb-4" role="list" aria-label="Application pipeline">
            {statusColumns.map((column) => (
              <Droppable key={column.key} droppableId={column.key}>
                {(provided, snapshot) => (
                  <div
                    ref={provided.innerRef}
                    {...provided.droppableProps}
                    className={clsx(
                      'w-72 flex-shrink-0 rounded-xl bg-gray-50 border border-gray-200 flex flex-col',
                      snapshot.isDraggingOver && 'ring-2 ring-primary-500 bg-primary-50'
                    )}
                    role="listitem"
                    aria-label={`${column.label} column`}
                  >
                    {/* Column Header */}
                    <div className="p-3 border-b border-gray-200 flex items-center justify-between">
                      <span className={clsx('px-2 py-1 rounded-full text-xs font-medium', column.color)}>
                        {column.label}
                      </span>
                      <span className="text-sm font-semibold text-gray-900">{column.apps.length}</span>
                    </div>

                    {/* Cards */}
                    <div
                      className="flex-1 overflow-y-auto p-2 space-y-2 min-h-[200px]"
                      role="list"
                    >
                      {provided.placeholder}
                      {column.apps.map((app, index) => (
                        <Draggable key={app.id} draggableId={app.id.toString()} index={index}>
                          {(provided, snapshot) => (
                            <div
                              ref={provided.innerRef}
                              {...provided.draggableProps}
                              {...provided.dragHandleProps}
                              className={clsx(
                                'card p-3 cursor-grab hover:shadow-md transition-shadow',
                                snapshot.isDragging && 'shadow-lg ring-2 ring-primary-500'
                              )}
                              role="listitem"
                            >
                              <div className="flex items-start justify-between gap-2">
                                <div className="flex-1 min-w-0">
                                  <Link
                                    to={`/jobs/${app.job_id}`}
                                    className="font-medium text-gray-900 hover:text-primary-600 truncate block"
                                  >
                                    {app.job?.title || 'Unknown Job'}
                                  </Link>
                                  <p className="text-sm text-gray-500 truncate">
                                    {app.job?.company || 'Unknown Company'}
                                  </p>
                                  {app.match_score !== undefined && (
                                    <div className="flex items-center gap-1 mt-1">
                                      <Target className="w-3 h-3 text-gray-400" />
                                      <span className="text-xs text-gray-500">Match: {app.match_score}%</span>
                                    </div>
                                  )}
                                  {app.applied_at && (
                                    <p className="text-xs text-gray-400 mt-1">Applied {formatDate(app.applied_at)}</p>
                                  )}
                                </div>
                                <div className="flex items-center gap-1">
                                  {app.notes && (
                                    <button
                                      onClick={() => { setShowNotesModal(app); setNotesText(app.notes || '') }}
                                      className="p-1 text-gray-400 hover:text-gray-600"
                                      title="View notes"
                                    >
                                      <MoreVertical className="w-4 h-4" />
                                    </button>
                                  )}
                                  <button
                                    onClick={() => handleDelete(app.id)}
                                    disabled={deleting[app.id]}
                                    className="p-1 text-gray-400 hover:text-red-600 disabled:opacity-50"
                                    title="Delete"
                                  >
                                    {deleting[app.id] ? (
                                      <Clock className="w-4 h-4 animate-spin" />
                                    ) : (
                                      <Trash2 className="w-4 h-4" />
                                    )}
                                  </button>
                                </div>
                              </div>
                            </div>
                          )}
                        </Draggable>
                      ))}
                    </div>
                  </div>
                )}
              </Droppable>
            ))}
          </div>
        </DragDropContext>
      )}

      {/* Table View */}
      {viewMode === 'table' && (
        <div className="card">
          <div className="overflow-x-auto">
            <table className="w-full">
              <thead>
                <tr className="border-b border-gray-200">
                  <th className="text-left p-4 font-medium text-gray-500">Job</th>
                  <th className="text-left p-4 font-medium text-gray-500">Company</th>
                  <th className="text-left p-4 font-medium text-gray-500">Status</th>
                  <th className="text-left p-4 font-medium text-gray-500 hidden md:table-cell">Match</th>
                  <th className="text-left p-4 font-medium text-gray-500 hidden lg:table-cell">Applied</th>
                  <th className="text-left p-4 font-medium text-gray-500 hidden lg:table-cell">Updated</th>
                  <th className="text-right p-4 font-medium text-gray-500">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-100">
                {applications.length === 0 ? (
                  <tr>
                    <td colSpan={7} className="text-center py-12 text-gray-500">
                      <Briefcase className="w-12 h-12 mx-auto text-gray-300 mb-3" />
                      <p>No applications yet. Click "New Application" to start tracking.</p>
                    </td>
                  </tr>
                ) : (
                  applications.map((app) => (
                    <tr key={app.id} className="hover:bg-gray-50">
                      <td className="p-4">
                        <Link to={`/jobs/${app.job_id}`} className="font-medium text-gray-900 hover:text-primary-600">
                          {app.job?.title || 'Unknown Job'}
                        </Link>
                      </td>
                      <td className="p-4 text-gray-700">{app.job?.company || 'Unknown'}</td>
                      <td className="p-4">
                        <select
                          value={app.status}
                          onChange={e => handleStatusChange(app.id, e.target.value as StatusKey)}
                          disabled={updating[app.id]}
                          className={clsx('text-sm font-medium rounded-full px-2 py-1', STATUSES.find(s => s.key === app.status)?.color)}
                        >
                          {STATUSES.map(s => (
                            <option key={s.key} value={s.key}>{s.label}</option>
                          ))}
                        </select>
                      </td>
                      <td className="p-4 hidden md:table-cell">
                        {app.match_score !== undefined ? (
                          <span className="font-medium text-primary-600">{app.match_score}%</span>
                        ) : (
                          <span className="text-gray-400">—</span>
                        )}
                      </td>
                      <td className="p-4 hidden lg:table-cell text-sm text-gray-500">{formatDate(app.applied_at)}</td>
                      <td className="p-4 hidden lg:table-cell text-sm text-gray-500">{formatDate(app.updated_at)}</td>
                      <td className="p-4 text-right">
                        <div className="flex items-center justify-end gap-2">
                          {app.notes && (
                            <button
                              onClick={() => { setShowNotesModal(app); setNotesText(app.notes || '') }}
                              className="p-2 rounded-lg text-gray-500 hover:bg-gray-100"
                              title="Notes"
                            >
                              <MoreVertical className="w-4 h-4" />
                            </button>
                          )}
                          <Link
                            to={`/jobs/${app.job_id}`}
                            className="p-2 rounded-lg text-gray-500 hover:bg-gray-100"
                            title="View Job"
                          >
                            <ArrowRight className="w-4 h-4" />
                          </Link>
                          <button
                            onClick={() => handleDelete(app.id)}
                            disabled={deleting[app.id]}
                            className="p-2 rounded-lg text-gray-500 hover:bg-red-50 hover:text-red-600 disabled:opacity-50"
                            title="Delete"
                          >
                            {deleting[app.id] ? <Clock className="w-4 h-4 animate-spin" /> : <Trash2 className="w-4 h-4" />}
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
                <h2 className="text-xl font-semibold text-gray-900">New Application</h2>
                <button onClick={() => setShowCreateModal(false)} className="text-gray-400 hover:text-gray-600">
                  <X className="w-5 h-5" />
                </button>
              </div>
              <form onSubmit={handleCreate} className="space-y-4">
                <div>
                  <label htmlFor="app_job" className="label">Job *</label>
                  <select
                    id="app_job"
                    value={createForm.job_id}
                    onChange={e => setCreateForm(prev => ({ ...prev, job_id: e.target.value }))}
                    required
                    className="input"
                  >
                    <option value="">Select a job</option>
                    {jobs.map(j => (
                      <option key={j.id} value={j.id}>{j.title} — {j.company}</option>
                    ))}
                  </select>
                </div>
                <div>
                  <label htmlFor="app_status" className="label">Initial Status</label>
                  <select
                    id="app_status"
                    value={createForm.status}
                    onChange={e => setCreateForm(prev => ({ ...prev, status: e.target.value as StatusKey }))}
                    className="input"
                  >
                    {STATUSES.map(s => (
                      <option key={s.key} value={s.key}>{s.label}</option>
                    ))}
                  </select>
                </div>
                <div>
                  <label htmlFor="app_notes" className="label">Notes</label>
                  <textarea
                    id="app_notes"
                    value={createForm.notes}
                    onChange={e => setCreateForm(prev => ({ ...prev, notes: e.target.value }))}
                    rows={3}
                    className="input"
                    placeholder="Optional notes..."
                  />
                </div>
                <div className="flex justify-end gap-3 pt-4">
                  <button type="button" onClick={() => setShowCreateModal(false)} className="btn-secondary" disabled={creating}>
                    Cancel
                  </button>
                  <button type="submit" className="btn-primary" disabled={creating || !createForm.job_id}>
                    {creating ? <><Loader2 className="animate-spin w-4 h-4 mr-2" />Creating...</> : 'Create'}
                  </button>
                </div>
              </form>
            </div>
          </div>
        </div>
      )}

      {/* Notes Modal */}
      {showNotesModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/50">
          <div className="w-full max-w-md bg-white rounded-xl shadow-xl">
            <div className="p-6">
              <div className="flex items-center justify-between mb-4">
                <h2 className="text-xl font-semibold text-gray-900">Notes</h2>
                <button onClick={() => setShowNotesModal(null)} className="text-gray-400 hover:text-gray-600">
                  <X className="w-5 h-5" />
                </button>
              </div>
              <textarea
                value={notesText}
                onChange={e => setNotesText(e.target.value)}
                rows={6}
                className="input mb-4"
                placeholder="Add notes about this application..."
              />
              <div className="flex justify-end gap-3">
                <button onClick={() => setShowNotesModal(null)} className="btn-secondary">Cancel</button>
                <button onClick={handleNotesSave} className="btn-primary">Save Notes</button>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}


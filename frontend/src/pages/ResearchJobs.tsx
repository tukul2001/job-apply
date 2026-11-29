import { useEffect, useState } from 'react'
import { Link, useSearchParams, useParams } from 'react-router-dom'
import { companyIntelligenceApi } from '../services/api'
import {
  Zap,
  Loader2,
  AlertCircle,
  ChevronLeft,
  ChevronRight,
  Eye,
  Search,
  X,
  CheckCircle,
  RefreshCw,
  Building2,
  Users,
  Trash2,
  Mail,
  ArrowLeft,
} from 'lucide-react'
import { clsx } from 'clsx'

interface ContactResearchJob {
  id: number
  user_id: number
  company_profile_id?: number
  company_name: string
  job_id?: number
  status: string
  result_summary?: Record<string, any>
  error_message?: string
  started_at?: string
  completed_at?: string
  created_at: string
  company?: { id: number; name: string }
}

export default function ResearchJobs() {
  const params = useParams<{ id: string }>()
  const [searchParams, setSearchParams] = useSearchParams()
  const [jobs, setJobs] = useState<ContactResearchJob[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [success, setSuccess] = useState('')
  const [deletingId, setDeletingId] = useState<number | null>(null)
  const [researching, setResearching] = useState(false)
  const [researchInput, setResearchInput] = useState('')
  const [researchJobId, setResearchJobId] = useState<number | null>(null)
  const [jobDetail, setJobDetail] = useState<ContactResearchJob | null>(null)

  const [filters, setFilters] = useState({
    search: searchParams.get('search') || '',
    status: searchParams.get('status') || '',
    limit: 20,
    offset: 0,
  })

  // Handle detail view
  useEffect(() => {
    if (params.id) {
      fetchJobDetail(parseInt(params.id))
    } else {
      fetchJobs()
    }
  }, [params.id, filters.search, filters.status, filters.offset])

  const fetchJobDetail = async (jobId: number) => {
    try {
      setLoading(true)
      const data = await companyIntelligenceApi.getResearchJob(jobId)
      setJobDetail(data)
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Failed to load research job detail')
    } finally {
      setLoading(false)
    }
  }

  const fetchJobs = async () => {
    try {
      setLoading(true)
      const params: Record<string, any> = { limit: filters.limit, offset: filters.offset }
      const data = await companyIntelligenceApi.listResearchJobs(params)
      setJobs(data)
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Failed to load research jobs')
    } finally {
      setLoading(false)
    }
  }

  const handleSearch = (e: React.FormEvent) => {
    e.preventDefault()
    const params: Record<string, string> = {}
    if (filters.search) params.search = filters.search
    if (filters.status) params.status = filters.status
    setSearchParams(params)
    setFilters(prev => ({ ...prev, offset: 0 }))
  }

  const handleFilterChange = (key: string, value: string) => {
    setFilters(prev => ({ ...prev, [key]: value, offset: 0 }))
  }

  const clearFilters = () => {
    setFilters({
      search: '',
      status: '',
      limit: 20,
      offset: 0,
    })
    setSearchParams({})
  }

  const handleResearch = async (e: React.FormEvent | string) => {
    if (typeof e === 'string') {
      // Called with company name directly (retry case)
      setResearching(true)
      setError('')
      try {
        const response = await companyIntelligenceApi.researchCompany({
          company_name: e,
          force_refresh: true,
        })
        setResearchJobId(response.research_job_id)
        setSuccess(`Research started for "${e}"`)
        fetchJobs()
      } catch (err: any) {
        setError(err.response?.data?.detail || 'Research failed')
      } finally {
        setResearching(false)
      }
      return
    }

    e.preventDefault()
    if (!researchInput.trim()) return

    setResearching(true)
    setError('')
    try {
      const response = await companyIntelligenceApi.researchCompany({
        company_name: researchInput.trim(),
        force_refresh: true,
      })
      setResearchInput('')
      setResearchJobId(response.research_job_id)
      setSuccess(`Research started for "${researchInput.trim()}"`)
      fetchJobs()
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Research failed')
    } finally {
      setResearching(false)
    }
  }

  const handleDelete = async (id: number) => {
    if (!confirm('Delete this research job?')) return
    setDeletingId(id)
    try {
      // Need delete endpoint - for now just show message
      setError('Delete functionality requires backend endpoint')
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Failed to delete research job')
    } finally {
      setDeletingId(null)
    }
  }

  const formatDate = (dateStr?: string) => dateStr ? new Date(dateStr).toLocaleString() : '—'

  const getStatusColor = (status: string) => {
    switch (status) {
      case 'completed': return 'bg-green-100 text-green-800'
      case 'running': return 'bg-blue-100 text-blue-800'
      case 'pending': return 'bg-yellow-100 text-yellow-800'
      case 'failed': return 'bg-red-100 text-red-800'
      default: return 'bg-gray-100 text-gray-800'
    }
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          {params.id ? (
            <div className="flex items-center gap-4">
              <Link to="/company-intelligence/research" className="btn-secondary text-sm">
                <ArrowLeft className="w-4 h-4 mr-2" />
                Back to List
              </Link>
              <div>
                <h1 className="text-2xl font-bold text-gray-900">Research Job Detail</h1>
                <p className="text-gray-600 mt-1">View detailed results for this research job</p>
              </div>
            </div>
          ) : (
            <>
              <h1 className="text-2xl font-bold text-gray-900">Research Jobs</h1>
              <p className="text-gray-600 mt-1">Track company research and contact discovery jobs</p>
            </>
          )}
        </div>
        {!params.id && (
          <button onClick={fetchJobs} disabled={loading} className="btn-secondary">
            <RefreshCw className={clsx('w-4 h-4 mr-2', loading && 'animate-spin')} />
            Refresh
          </button>
        )}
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

      {/* Research Job Detail View */}
      {params.id && jobDetail && (
        <div className="space-y-6">
          <div className="card">
            <div className="card-header flex items-center justify-between">
              <h2 className="text-lg font-semibold text-gray-900">{jobDetail.company_name}</h2>
              <span className={clsx('px-3 py-1 rounded-full text-sm font-medium', getStatusColor(jobDetail.status))}>
                {jobDetail.status.charAt(0).toUpperCase() + jobDetail.status.slice(1)}
              </span>
            </div>
            <div className="card-body space-y-4">
              <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
                <div>
                  <p className="text-sm text-gray-500">Job ID</p>
                  <p className="font-mono text-gray-900">#{jobDetail.id}</p>
                </div>
                <div>
                  <p className="text-sm text-gray-500">Status</p>
                  <p className="font-medium text-gray-900 capitalize">{jobDetail.status}</p>
                </div>
                <div>
                  <p className="text-sm text-gray-500">Started</p>
                  <p className="text-gray-900">{formatDate(jobDetail.started_at)}</p>
                </div>
                <div>
                  <p className="text-sm text-gray-500">Completed</p>
                  <p className="text-gray-900">{formatDate(jobDetail.completed_at)}</p>
                </div>
              </div>

              {jobDetail.error_message && (
                <div className="p-4 bg-red-50 border border-red-200 rounded-lg">
                  <p className="text-sm text-red-700"><strong>Error:</strong> {jobDetail.error_message}</p>
                </div>
              )}

              {jobDetail.result_summary && (
                <div className="p-4 bg-gray-50 rounded-lg">
                  <h3 className="font-medium text-gray-900 mb-3">Results Summary</h3>
                  <div className="flex flex-wrap gap-4 text-sm">
                    {jobDetail.result_summary.contacts_found !== undefined && (
                      <span className="flex items-center gap-1">
                        <Users className="w-4 h-4" />
                        {jobDetail.result_summary.contacts_found} contacts found
                      </span>
                    )}
                    {jobDetail.result_summary.emails_verified !== undefined && (
                      <span className="flex items-center gap-1">
                        <Mail className="w-4 h-4" />
                        {jobDetail.result_summary.emails_verified} emails verified
                      </span>
                    )}
                    {jobDetail.result_summary.emails_discovered !== undefined && (
                      <span className="flex items-center gap-1">
                        <Mail className="w-4 h-4" />
                        {jobDetail.result_summary.emails_discovered} emails discovered
                      </span>
                    )}
                    {jobDetail.result_summary.pages_crawled !== undefined && (
                      <span className="flex items-center gap-1">
                        <Zap className="w-4 h-4" />
                        {jobDetail.result_summary.pages_crawled} pages crawled
                      </span>
                    )}
                  </div>
                </div>
              )}

              <div className="flex gap-2">
                {jobDetail.company && (
                  <Link to={`/company-intelligence/companies/${jobDetail.company.id}`} className="btn-primary">
                    <Building2 className="w-4 h-4 mr-2" />
                    View Company Profile
                  </Link>
                )}
                {jobDetail.job_id && (
                  <Link to={`/jobs/${jobDetail.job_id}`} className="btn-secondary">
                    <Zap className="w-4 h-4 mr-2" />
                    View Job
                  </Link>
                )}
                {jobDetail.status === 'failed' && (
                  <button
                    onClick={() => handleResearch(jobDetail.company_name)}
                    className="btn-secondary text-orange-600 hover:bg-orange-50"
                  >
                    <RefreshCw className="w-4 h-4 mr-1" />
                    Retry Research
                  </button>
                )}
              </div>
            </div>
          </div>
        </div>
      )}

      {!params.id && (
        <>
          {/* Start New Research */}
          <div className="card">
        <div className="card-body">
          <h2 className="text-lg font-semibold text-gray-900 mb-4 flex items-center gap-2">
            <Zap className="w-5 h-5" />
            Start New Research
          </h2>
          <p className="text-gray-600 mb-4">
            Enter a company name to research their careers page, discover HR/recruiter contacts, and verify emails.
          </p>
          <form onSubmit={handleResearch} className="flex flex-col sm:flex-row gap-3">
            <div className="relative flex-1">
              <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-5 h-5 text-gray-400" />
              <input
                type="text"
                value={researchInput}
                onChange={e => setResearchInput(e.target.value)}
                placeholder="Enter company name (e.g., 'Stripe', 'OpenAI', 'Airbnb')..."
                className="input pl-10"
                disabled={researching}
              />
            </div>
            <button type="submit" className="btn-primary whitespace-nowrap" disabled={researching || !researchInput.trim()}>
              {researching ? (
                <>
                  <Loader2 className="animate-spin w-4 h-4 mr-2" />
                  Starting Research...
                </>
              ) : (
                <>
                  <Zap className="w-4 h-4 mr-2" />
                  Start Research
                </>
              )}
            </button>
          </form>
        </div>
      </div>

      {/* Filters */}
      <form onSubmit={handleSearch} className="card">
        <div className="card-body">
          <div className="flex flex-col lg:flex-row gap-4">
            <div className="relative flex-1">
              <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-5 h-5 text-gray-400" />
              <input
                type="text"
                value={filters.search}
                onChange={e => handleFilterChange('search', e.target.value)}
                placeholder="Search by company name..."
                className="input pl-10"
              />
            </div>
            <div className="relative w-full sm:w-48">
              <Zap className="absolute left-3 top-1/2 -translate-y-1/2 w-5 h-5 text-gray-400" />
              <select
                value={filters.status}
                onChange={e => handleFilterChange('status', e.target.value)}
                className="input pl-10 appearance-none"
              >
                <option value="">All Statuses</option>
                <option value="pending">Pending</option>
                <option value="running">Running</option>
                <option value="completed">Completed</option>
                <option value="failed">Failed</option>
              </select>
            </div>
            <button type="submit" className="btn-primary whitespace-nowrap">
              Filter
            </button>
            {(filters.search || filters.status) && (
              <button type="button" onClick={clearFilters} className="btn-secondary whitespace-nowrap">
                <X className="w-4 h-4 mr-2" />
                Clear
              </button>
            )}
          </div>
        </div>
      </form>

      {/* Research Jobs List */}
      <div className="card">
        <div className="overflow-x-auto">
          <table className="w-full">
            <thead>
              <tr className="border-b border-gray-200">
                <th className="text-left p-4 font-medium text-gray-500">Company</th>
                <th className="text-left p-4 font-medium text-gray-500">Status</th>
                <th className="text-left p-4 font-medium text-gray-500 hidden md:table-cell">Job ID</th>
                <th className="text-left p-4 font-medium text-gray-500 hidden md:table-cell">Started</th>
                <th className="text-left p-4 font-medium text-gray-500">Completed</th>
                <th className="text-left p-4 font-medium text-gray-500 hidden lg:table-cell">Duration</th>
                <th className="text-left p-4 font-medium text-gray-500 hidden xl:table-cell">Results</th>
                <th className="text-right p-4 font-medium text-gray-500">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-100">
              {loading ? (
                <tr>
                  <td colSpan={8} className="text-center py-12">
                    <div className="animate-spin rounded-full h-8 w-8 border-4 border-primary-500 border-t-transparent mx-auto" />
                  </td>
                </tr>
              ) : jobs.length === 0 ? (
                <tr>
                  <td colSpan={8} className="text-center py-12 text-gray-500">
                    <Zap className="w-12 h-12 mx-auto text-gray-300 mb-3" />
                    <p>No research jobs found. Start a new research job above.</p>
                  </td>
                </tr>
              ) : (
                jobs.map(job => (
                  <tr key={job.id} className="hover:bg-gray-50">
                    <td className="p-4">
                      <div className="flex items-center gap-3">
                        <div className="w-10 h-10 rounded-lg bg-primary-100 flex items-center justify-center">
                          <Building2 className="w-5 h-5 text-primary-600" />
                        </div>
                        <div>
                          <p className="font-medium text-gray-900">{job.company_name}</p>
                          {job.company && (
                            <Link to={`/company-intelligence/companies/${job.company.id}`} className="text-xs text-primary-600 hover:underline">
                              View company profile
                            </Link>
                          )}
                          <p className="text-xs text-gray-500">Created {formatDate(job.created_at)}</p>
                        </div>
                      </div>
                    </td>
                    <td className="p-4">
                      <div className="flex items-center gap-2">
                        <span className={clsx('px-2 py-1 rounded-full text-xs font-medium', getStatusColor(job.status))}>
                          {job.status.charAt(0).toUpperCase() + job.status.slice(1)}
                        </span>
                        {job.status === 'running' && <Loader2 className="animate-spin w-4 h-4" />}
                      </div>
                    </td>
                    <td className="p-4 hidden md:table-cell text-sm text-gray-500">
                      {job.job_id ? (
                        <Link to={`/jobs/${job.job_id}`} className="text-primary-600 hover:underline">#{job.job_id}</Link>
                      ) : '—'}
                    </td>
                    <td className="p-4 hidden md:table-cell text-sm text-gray-500">{formatDate(job.started_at)}</td>
                    <td className="p-4 text-sm text-gray-500">{formatDate(job.completed_at)}</td>
                    <td className="p-4 hidden lg:table-cell text-sm text-gray-500">
                      {job.started_at && job.completed_at ? (() => {
                          const start = new Date(job.started_at!).getTime()
                          const end = new Date(job.completed_at!).getTime()
                          const diff = end - start
                          const mins = Math.floor(diff / 60000)
                          const secs = Math.floor((diff % 60000) / 1000)
                          return mins > 0 ? `${mins}m ${secs}s` : `${secs}s`
                        })()
                      : '—'}
                    </td>
                    <td className="p-4 hidden xl:table-cell text-sm text-gray-500">
                      {job.result_summary && (
                        <div className="flex gap-2">
                          {job.result_summary.contacts_found !== undefined && (
                            <span className="flex items-center gap-1">
                              <Users className="w-3 h-3" />
                              {job.result_summary.contacts_found} contacts
                            </span>
                          )}
                          {job.result_summary.emails_verified !== undefined && (
                            <span className="flex items-center gap-1">
                              <Mail className="w-3 h-3" />
                              {job.result_summary.emails_verified} verified
                            </span>
                          )}
                        </div>
                      )}
                    </td>
                    <td className="p-4 text-right">
                      <div className="flex items-center justify-end gap-2">
                        <Link
                          to={`/company-intelligence/research/${job.id}`}
                          className="btn-secondary text-sm px-3 py-1.5"
                          title="View details"
                        >
                          <Eye className="w-4 h-4" />
                          {job.status === 'completed' ? ' View' : ' Track'}
                        </Link>
                        {job.company && (
                          <Link
                            to={`/company-intelligence/companies/${job.company.id}`}
                            className="btn-secondary text-sm px-3 py-1.5"
                            title="View company"
                          >
                            <Building2 className="w-4 h-4" />
                          </Link>
                        )}
                        {job.status === 'failed' && (
                          <button
                            onClick={() => handleResearch(job.company_name)}
                            className="btn-secondary text-sm px-3 py-1.5 text-orange-600 hover:bg-orange-50"
                            title="Retry"
                          >
                            <RefreshCw className="w-4 h-4 mr-1" />
                            Retry
                          </button>
                        )}
                        <button
                          onClick={() => handleDelete(job.id)}
                          disabled={deletingId === job.id}
                          className="btn-secondary text-sm px-3 py-1.5 text-red-600 hover:bg-red-50"
                          title="Delete"
                        >
                          {deletingId === job.id ? (
                            <Loader2 className="animate-spin w-4 h-4" />
                          ) : (
                            <Trash2 className="w-4 h-4" />
                          )}
                        </button>
                      </div>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>

        {/* Pagination */}
        {jobs.length > 0 && (
          <div className="p-4 border-t border-gray-200 flex items-center justify-between">
            <p className="text-sm text-gray-500">
              Showing {filters.offset + 1} to {Math.min(filters.offset + filters.limit, filters.offset + jobs.length)} jobs
            </p>
            <div className="flex gap-2">
              <button
                onClick={() => setFilters(prev => ({ ...prev, offset: Math.max(0, prev.offset - prev.limit) }))}
                disabled={filters.offset === 0 || loading}
                className="btn-secondary text-sm px-3 py-1.5"
              >
                <ChevronLeft className="w-4 h-4 mr-1" />
                Previous
              </button>
              <button
                onClick={() => setFilters(prev => ({ ...prev, offset: prev.offset + prev.limit }))}
                disabled={jobs.length < filters.limit || loading}
                className="btn-secondary text-sm px-3 py-1.5"
              >
                Next <ChevronRight className="w-4 h-4 ml-1" />
              </button>
            </div>
          </div>
        )}
      </div>
        </>  // End of !params.id conditional
      )}

      {/* Recent Job Detail Modal/Toast */}
      {researchJobId && (
        <div className="fixed bottom-4 right-4 z-50 animate-slide-in">
          <div className="card shadow-lg max-w-sm w-full">
            <div className="card-body">
              <div className="flex items-center gap-3">
                <div className="w-10 h-10 rounded-full bg-blue-100 flex items-center justify-center">
                  <Loader2 className="animate-spin w-5 h-5 text-blue-600" />
                </div>
                <div>
                  <p className="font-medium text-gray-900">Research Started</p>
                  <p className="text-sm text-gray-500">Job ID: {researchJobId}</p>
                </div>
              </div>
              <p className="text-sm text-gray-500 mt-2">The research is running in the background. Refresh the page to see updates.</p>
              <button
                onClick={() => setResearchJobId(null)}
                className="mt-3 text-sm text-primary-600 hover:underline"
              >
                Dismiss
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
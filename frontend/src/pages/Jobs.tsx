import { useEffect, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { jobApi } from '../services/api'
import { Search, Upload, Briefcase, Building2, MapPin, Globe, Loader2, AlertCircle, Sparkles } from 'lucide-react'

interface Job {
  id: number
  title: string
  company: string
  location?: string
  remote: boolean
  description?: string
  url?: string
  source?: string
  salary_min?: number
  salary_max?: number
  currency?: string
  posted_at?: string
  created_at: string
  jd_analysis?: {
    job_skills: string[]
    required_skills: string[]
    preferred_skills: string[]
  }
}

export default function Jobs() {
  const [searchParams, setSearchParams] = useSearchParams()
  const [jobs, setJobs] = useState<Job[]>([])
  const [loading, setLoading] = useState(true)
  const [ingesting, setIngesting] = useState(false)
  const [error, setError] = useState('')
  const [success, setSuccess] = useState('')
  const [showIngestModal, setShowIngestModal] = useState(false)
  const [ingestFile, setIngestFile] = useState<File | null>(null)

  const [filters, setFilters] = useState({
    q: searchParams.get('q') || '',
    location: searchParams.get('location') || '',
    remote: searchParams.get('remote') || '',
    limit: 20,
    offset: 0,
  })

  useEffect(() => {
    fetchJobs()
  }, [filters.q, filters.location, filters.remote])

  const fetchJobs = async () => {
    try {
      setLoading(true)
      const params = {
        q: filters.q || undefined,
        location: filters.location || undefined,
        remote: filters.remote === 'true' ? true : filters.remote === 'false' ? false : undefined,
        limit: filters.limit,
        offset: filters.offset,
      }
      const jobs = await jobApi.listJobs(params)
      setJobs(jobs)
      // Note: API doesn't return total count, so we'll estimate from results
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Failed to load jobs')
    } finally {
      setLoading(false)
    }
  }

  const handleSearch = (e: React.FormEvent) => {
    e.preventDefault()
    setSearchParams({ q: filters.q, location: filters.location, remote: filters.remote })
    setFilters(prev => ({ ...prev, offset: 0 }))
  }

  const handleFilterChange = (key: string, value: string) => {
    setFilters(prev => ({ ...prev, [key]: value, offset: 0 }))
  }

  const handleIngest = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!ingestFile) return

    setError('')
    setIngesting(true)
    try {
      const form = new FormData()
      form.append('file', ingestFile)
      await jobApi.ingestJobs(ingestFile)
      setSuccess('Jobs ingested successfully')
      setShowIngestModal(false)
      setIngestFile(null)
      fetchJobs()
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Failed to ingest jobs')
    } finally {
      setIngesting(false)
    }
  }

  const formatDate = (dateStr?: string) => dateStr ? new Date(dateStr).toLocaleDateString() : '—'

  const formatSalary = (job: Job) => {
    if (!job.salary_min && !job.salary_max) return 'Not specified'
    const currency = job.currency || 'USD'
    const formatter = new Intl.NumberFormat('en-US', { style: 'currency', currency, maximumFractionDigits: 0 })
    if (job.salary_min && job.salary_max) return `${formatter.format(job.salary_min)} - ${formatter.format(job.salary_max)}`
    if (job.salary_min) return `${formatter.format(job.salary_min)}+`
    return `Up to ${formatter.format(job.salary_max!)}`
  }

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
          <h1 className="text-2xl font-bold text-gray-900">Jobs</h1>
          <p className="text-gray-600 mt-1">Search and manage job postings</p>
        </div>
        <div className="flex gap-3">
          <button
            onClick={() => setShowIngestModal(true)}
            className="btn-secondary"
          >
            <Upload className="w-4 h-4 mr-2" />
            Ingest Jobs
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

      {/* Search & Filters */}
      <form onSubmit={handleSearch} className="card">
        <div className="card-body">
          <div className="flex flex-col lg:flex-row gap-4">
            <div className="relative flex-1">
              <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-5 h-5 text-gray-400" />
              <input
                type="text"
                value={filters.q}
                onChange={e => handleFilterChange('q', e.target.value)}
                placeholder="Search jobs (title, company, description)..."
                className="input pl-10"
              />
            </div>
            <div className="relative w-full sm:w-64">
              <MapPin className="absolute left-3 top-1/2 -translate-y-1/2 w-5 h-5 text-gray-400" />
              <input
                type="text"
                value={filters.location}
                onChange={e => handleFilterChange('location', e.target.value)}
                placeholder="Location"
                className="input pl-10"
              />
            </div>
            <div className="relative w-full sm:w-48">
              <Globe className="absolute left-3 top-1/2 -translate-y-1/2 w-5 h-5 text-gray-400" />
              <select
                value={filters.remote}
                onChange={e => handleFilterChange('remote', e.target.value)}
                className="input pl-10 appearance-none"
              >
                <option value="">All</option>
                <option value="true">Remote only</option>
                <option value="false">On-site only</option>
              </select>
            </div>
            <button type="submit" className="btn-primary whitespace-nowrap">
              Search
            </button>
          </div>
        </div>
      </form>

      {/* Jobs List */}
      <div className="card">
        <div className="overflow-x-auto">
          <table className="w-full">
            <thead>
              <tr className="border-b border-gray-200">
                <th className="text-left p-4 font-medium text-gray-500">Job</th>
                <th className="text-left p-4 font-medium text-gray-500 hidden md:table-cell">Company</th>
                <th className="text-left p-4 font-medium text-gray-500 hidden lg:table-cell">Location</th>
                <th className="text-left p-4 font-medium text-gray-500 hidden lg:table-cell">Salary</th>
                <th className="text-left p-4 font-medium text-gray-500 hidden xl:table-cell">Posted</th>
                <th className="text-left p-4 font-medium text-gray-500 hidden xl:table-cell">Skills</th>
                <th className="text-right p-4 font-medium text-gray-500">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-100">
              {jobs.length === 0 ? (
                <tr>
                  <td colSpan={7} className="text-center py-12 text-gray-500">
                    <Briefcase className="w-12 h-12 mx-auto text-gray-300 mb-3" />
                    <p>No jobs found. Try adjusting your search or ingest jobs from a file.</p>
                  </td>
                </tr>
              ) : (
                jobs.map((job) => (
                  <tr key={job.id} className="hover:bg-gray-50">
                    <td className="p-4">
                      <Link to={`/jobs/${job.id}`} className="font-medium text-gray-900 hover:text-primary-600">
                        {job.title}
                      </Link>
                    </td>
                    <td className="p-4 hidden md:table-cell">
                      <div className="flex items-center gap-2 text-gray-700">
                        <Building2 className="w-4 h-4 text-gray-400" />
                        {job.company}
                      </div>
                    </td>
                    <td className="p-4 hidden lg:table-cell">
                      <div className="flex items-center gap-2 text-gray-700">
                        {job.remote ? (
                          <span className="flex items-center gap-1 text-green-600">
                            <Globe className="w-4 h-4" />
                            Remote
                          </span>
                        ) : job.location ? (
                          <span className="flex items-center gap-1">
                            <MapPin className="w-4 h-4 text-gray-400" />
                            {job.location}
                          </span>
                        ) : (
                          <span className="text-gray-400">—</span>
                        )}
                      </div>
                    </td>
                    <td className="p-4 hidden lg:table-cell text-sm text-gray-600">{formatSalary(job)}</td>
                    <td className="p-4 hidden xl:table-cell text-sm text-gray-500">{formatDate(job.posted_at)}</td>
                    <td className="p-4 hidden xl:table-cell">
                      <div className="flex flex-wrap gap-1">
                        {job.jd_analysis?.job_skills?.slice(0, 3).map((skill) => (
                          <span key={skill} className="badge-secondary text-xs">{skill}</span>
                        ))}
                        {job.jd_analysis?.job_skills && job.jd_analysis.job_skills.length > 3 && (
                          <span className="badge-outline text-xs">+{job.jd_analysis.job_skills.length - 3}</span>
                        )}
                      </div>
                    </td>
                    <td className="p-4 text-right">
                      <div className="flex items-center justify-end gap-2">
                        <Link
                          to={`/jobs/${job.id}`}
                          className="btn-secondary text-sm px-3 py-1.5"
                        >
                          View
                        </Link>
                        <Link
                          to={`/applications/new?job_id=${job.id}`}
                          className="btn-primary text-sm px-3 py-1.5"
                        >
                          <Sparkles className="w-4 h-4 mr-1" />
                          Apply
                        </Link>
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
                disabled={filters.offset === 0}
                className="btn-secondary text-sm px-3 py-1.5"
              >
                Previous
              </button>
              <button
                onClick={() => setFilters(prev => ({ ...prev, offset: prev.offset + prev.limit }))}
                disabled={jobs.length < filters.limit}
                className="btn-secondary text-sm px-3 py-1.5"
              >
                Next
              </button>
            </div>
          </div>
        )}
      </div>

      {/* Ingest Modal */}
      {showIngestModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/50">
          <div className="w-full max-w-md bg-white rounded-xl shadow-xl">
            <div className="p-6">
              <div className="flex items-center justify-between mb-4">
                <h2 className="text-xl font-semibold text-gray-900">Ingest Jobs from File</h2>
                <button onClick={() => setShowIngestModal(false)} className="text-gray-400 hover:text-gray-600">
                  <X className="w-5 h-5" />
                </button>
              </div>
              <form onSubmit={handleIngest} className="space-y-4">
                <div>
                  <label className="label">Job Data File</label>
                  <input
                    type="file"
                    accept=".json,.csv,.txt"
                    onChange={e => setIngestFile(e.target.files?.[0] || null)}
                    required
                    className="input"
                    disabled={ingesting}
                  />
                  <p className="mt-1 text-xs text-gray-500">JSON, CSV, or TXT file with job listings</p>
                </div>
                <div className="flex justify-end gap-3 pt-4">
                  <button
                    type="button"
                    onClick={() => setShowIngestModal(false)}
                    className="btn-secondary"
                    disabled={ingesting}
                  >
                    Cancel
                  </button>
                  <button
                    type="submit"
                    className="btn-primary"
                    disabled={ingesting || !ingestFile}
                  >
                    {ingesting ? (
                      <>
                        <Loader2 className="animate-spin w-4 h-4 mr-2" />
                        Ingesting...
                      </>
                    ) : (
                      'Ingest'
                    )}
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

// Need to import CheckCircle and X
import { CheckCircle, X } from 'lucide-react'
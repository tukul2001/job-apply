import { useEffect, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { companyIntelligenceApi } from '../services/api'
import {
  Building2,
  Search,
  Plus,
  Loader2,
  AlertCircle,
  ChevronLeft,
  ChevronRight,
  Edit,
  Trash2,
  Zap,
  Eye,
  Globe,
  Linkedin,
  CheckCircle,
} from 'lucide-react'
import { clsx } from 'clsx'

interface CompanyProfile {
  id: number
  name: string
  official_website?: string
  careers_page_url?: string
  linkedin_url?: string
  company_size?: string
  industry?: string
  description?: string
  headquarters_location?: string
  founded_year?: number
  research_status: string
  last_researched_at?: string
  careers_email?: string
  recruitment_emails?: string[]
  contact_form_url?: string
  created_at: string
  updated_at?: string
}

export default function Companies() {
  const [searchParams, setSearchParams] = useSearchParams()
  const [companies, setCompanies] = useState<CompanyProfile[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [success, setSuccess] = useState('')
  const [deletingId, setDeletingId] = useState<number | null>(null)
  const [researchingId, setResearchingId] = useState<number | null>(null)

  const [filters, setFilters] = useState({
    search: searchParams.get('search') || '',
    limit: 20,
    offset: 0,
  })

  useEffect(() => {
    fetchCompanies()
  }, [filters.search, filters.offset])

  const fetchCompanies = async () => {
    try {
      setLoading(true)
      const params: Record<string, any> = { limit: filters.limit, offset: filters.offset }
      if (filters.search) params.search = filters.search
      const data = await companyIntelligenceApi.listCompanies(params)
      setCompanies(data)
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Failed to load companies')
    } finally {
      setLoading(false)
    }
  }

  const handleSearch = (e: React.FormEvent) => {
    e.preventDefault()
    setSearchParams({ search: filters.search })
    setFilters(prev => ({ ...prev, offset: 0 }))
  }

  const handleFilterChange = (key: string, value: string) => {
    setFilters(prev => ({ ...prev, [key]: value, offset: 0 }))
  }

  const handleDelete = async (id: number) => {
    if (!confirm('Are you sure you want to delete this company? This will also delete all associated contacts and research data.')) return
    setDeletingId(id)
    try {
      // Need to add delete endpoint to API - for now just show message
      setSuccess('Delete functionality requires backend endpoint')
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Failed to delete company')
    } finally {
      setDeletingId(null)
    }
  }

  const handleResearch = async (id: number) => {
    setResearchingId(id)
    try {
      const company = companies.find(c => c.id === id)
      if (!company) return
      await companyIntelligenceApi.researchCompany({
        company_name: company.name,
        force_refresh: true,
      })
      setSuccess('Research started')
      fetchCompanies()
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Research failed')
    } finally {
      setResearchingId(null)
    }
  }

  const formatDate = (dateStr?: string) => dateStr ? new Date(dateStr).toLocaleDateString() : '—'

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
          <h1 className="text-2xl font-bold text-gray-900">Companies</h1>
          <p className="text-gray-600 mt-1">Manage company profiles and research status</p>
        </div>
        <div className="flex gap-3">
          <Link to="/company-intelligence/companies/new" className="btn-primary">
            <Plus className="w-4 h-4 mr-2" />
            Add Company
          </Link>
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
                value={filters.search}
                onChange={e => handleFilterChange('search', e.target.value)}
                placeholder="Search companies by name..."
                className="input pl-10"
              />
            </div>
            <button type="submit" className="btn-primary whitespace-nowrap">
              Search
            </button>
          </div>
        </div>
      </form>

      {/* Companies List */}
      <div className="card">
        <div className="overflow-x-auto">
          <table className="w-full">
            <thead>
              <tr className="border-b border-gray-200">
                <th className="text-left p-4 font-medium text-gray-500">Company</th>
                <th className="text-left p-4 font-medium text-gray-500 hidden md:table-cell">Industry</th>
                <th className="text-left p-4 font-medium text-gray-500 hidden md:table-cell">Size</th>
                <th className="text-left p-4 font-medium text-gray-500">Research Status</th>
                <th className="text-left p-4 font-medium text-gray-500 hidden lg:table-cell">Last Researched</th>
                <th className="text-left p-4 font-medium text-gray-500 hidden xl:table-cell">Contacts</th>
                <th className="text-right p-4 font-medium text-gray-500">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-100">
              {loading ? (
                <tr>
                  <td colSpan={7} className="text-center py-12">
                    <div className="animate-spin rounded-full h-8 w-8 border-4 border-primary-500 border-t-transparent mx-auto" />
                  </td>
                </tr>
              ) : companies.length === 0 ? (
                <tr>
                  <td colSpan={7} className="text-center py-12 text-gray-500">
                    <Building2 className="w-12 h-12 mx-auto text-gray-300 mb-3" />
                    <p>No companies found. Add your first company to get started.</p>
                  </td>
                </tr>
              ) : (
                companies.map(company => (
                  <tr key={company.id} className="hover:bg-gray-50">
                    <td className="p-4">
                      <div className="flex items-center gap-3">
                        <div className="w-10 h-10 rounded-lg bg-primary-100 flex items-center justify-center">
                          <Building2 className="w-5 h-5 text-primary-600" />
                        </div>
                        <div>
                          <Link to={`/company-intelligence/companies/${company.id}`} className="font-medium text-gray-900 hover:text-primary-600">
                            {company.name}
                          </Link>
                          <div className="flex flex-wrap gap-2 mt-1 text-xs text-gray-500">
                            {company.official_website && (
                              <a href={company.official_website} target="_blank" rel="noopener noreferrer" className="flex items-center gap-1 hover:text-gray-700">
                                <Globe className="w-3 h-3" />
                                Website
                              </a>
                            )}
                            {company.linkedin_url && (
                              <a href={company.linkedin_url} target="_blank" rel="noopener noreferrer" className="flex items-center gap-1 hover:text-gray-700">
                                <Linkedin className="w-3 h-3" />
                                LinkedIn
                              </a>
                            )}
                          </div>
                        </div>
                      </div>
                    </td>
                    <td className="p-4 hidden md:table-cell text-sm text-gray-600">{company.industry || '—'}</td>
                    <td className="p-4 hidden md:table-cell text-sm text-gray-600">{company.company_size || '—'}</td>
                    <td className="p-4">
                      <span className={clsx('px-2 py-1 rounded-full text-xs font-medium', getStatusColor(company.research_status))}>
                        {company.research_status.charAt(0).toUpperCase() + company.research_status.slice(1)}
                      </span>
                    </td>
                    <td className="p-4 hidden lg:table-cell text-sm text-gray-500">{formatDate(company.last_researched_at)}</td>
                    <td className="p-4 hidden xl:table-cell text-sm text-gray-500">
                      <Link to={`/company-intelligence/companies/${company.id}`} className="text-primary-600 hover:underline">
                        View contacts
                      </Link>
                    </td>
                    <td className="p-4 text-right">
                      <div className="flex items-center justify-end gap-2">
                        <Link
                          to={`/company-intelligence/companies/${company.id}`}
                          className="btn-secondary text-sm px-3 py-1.5"
                          title="View details"
                        >
                          <Eye className="w-4 h-4" />
                        </Link>
                        <button
                          onClick={() => handleResearch(company.id)}
                          disabled={loading || researchingId === company.id}
                          className="btn-secondary text-sm px-3 py-1.5"
                          title="Research company"
                        >
                          {researchingId === company.id ? (
                            <Loader2 className="animate-spin w-4 h-4" />
                          ) : (
                            <>
                              <Zap className="w-4 h-4 mr-1" />
                              Research
                            </>
                          )}
                        </button>
                        <Link
                          to={`/company-intelligence/companies/${company.id}/edit`}
                          className="btn-secondary text-sm px-3 py-1.5"
                          title="Edit"
                        >
                          <Edit className="w-4 h-4" />
                        </Link>
                        <button
                          onClick={() => handleDelete(company.id)}
                          disabled={deletingId === company.id}
                          className="btn-secondary text-sm px-3 py-1.5 text-red-600 hover:bg-red-50"
                          title="Delete"
                        >
                          {deletingId === company.id ? (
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
        {companies.length > 0 && (
          <div className="p-4 border-t border-gray-200 flex items-center justify-between">
            <p className="text-sm text-gray-500">
              Showing {filters.offset + 1} to {Math.min(filters.offset + filters.limit, filters.offset + companies.length)} companies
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
                disabled={companies.length < filters.limit || loading}
                className="btn-secondary text-sm px-3 py-1.5"
              >
                Next <ChevronRight className="w-4 h-4 ml-1" />
              </button>
            </div>
          </div>
        )}
      </div>
    </div>
  )
}
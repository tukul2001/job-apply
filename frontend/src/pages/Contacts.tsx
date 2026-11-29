import { useEffect, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { companyIntelligenceApi } from '../services/api'
import {
  Users,
  Search,
  AlertCircle,
  ChevronLeft,
  ChevronRight,
  Eye,
  X,
  User,
  Linkedin,
} from 'lucide-react'
import { clsx } from 'clsx'

interface CompanyContact {
  id: number
  company_profile_id: number
  full_name: string
  job_title: string
  department?: string
  seniority_level?: string
  professional_email?: string
  linkedin_url?: string
  source_url: string
  source_type: string
  confidence_score: number
  email_verification_status: string
  verification_details?: Record<string, any>
  last_verified_at?: string
  is_verified: boolean
  created_at: string
  updated_at?: string
  company?: { id: number; name: string }
}

export default function Contacts() {
  const [searchParams, setSearchParams] = useSearchParams()
  const [contacts, setContacts] = useState<CompanyContact[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  const [filters, setFilters] = useState({
    search: searchParams.get('search') || '',
    company_id: searchParams.get('company_id') || '',
    verified_only: searchParams.get('verified') === 'true',
    limit: 20,
    offset: 0,
  })

  const [companies, setCompanies] = useState<Array<{ id: number; name: string }>>([])

  useEffect(() => {
    loadCompanies()
  }, [])

  useEffect(() => {
    fetchContacts()
  }, [filters.search, filters.company_id, filters.verified_only, filters.offset])

  const loadCompanies = async () => {
    try {
      const data = await companyIntelligenceApi.listCompanies({ limit: 100 })
      setCompanies(data.map(c => ({ id: c.id, name: c.name })))
    } catch {}
  }

  const fetchContacts = async () => {
    try {
      setLoading(true)
      const params: Record<string, any> = { limit: filters.limit, offset: filters.offset }
      if (filters.search) params.search = filters.search
      if (filters.company_id) params.company_id = parseInt(filters.company_id, 10)
      if (filters.verified_only) params.verified_only = true
      const data = await companyIntelligenceApi.listContacts(0, filters.verified_only) // Need proper endpoint with filters
      setContacts(data)
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Failed to load contacts')
    } finally {
      setLoading(false)
    }
  }

  const handleSearch = (e: React.FormEvent) => {
    e.preventDefault()
    const params: Record<string, string> = {}
    if (filters.search) params.search = filters.search
    if (filters.company_id) params.company_id = filters.company_id
    if (filters.verified_only) params.verified = 'true'
    setSearchParams(params)
    setFilters(prev => ({ ...prev, offset: 0 }))
  }

  const handleFilterChange = (key: string, value: string | boolean) => {
    setFilters(prev => ({ ...prev, [key]: value, offset: 0 }))
  }

  const clearFilters = () => {
    setFilters({
      search: '',
      company_id: '',
      verified_only: false,
      limit: 20,
      offset: 0,
    })
    setSearchParams({})
  }

  const getVerificationColor = (status: string) => {
    switch (status) {
      case 'source_verified': return 'bg-green-100 text-green-800'
      case 'delivery_confirmed': return 'bg-green-100 text-green-800'
      case 'domain_checked': return 'bg-blue-100 text-blue-800'
      case 'format_valid': return 'bg-gray-100 text-gray-800'
      case 'mailbox_unconfirmed': return 'bg-yellow-100 text-yellow-800'
      case 'unverified': return 'bg-gray-100 text-gray-800'
      case 'invalid': return 'bg-red-100 text-red-800'
      default: return 'bg-gray-100 text-gray-800'
    }
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">Contacts</h1>
          <p className="text-gray-600 mt-1">Discovered HR and recruiter contacts</p>
        </div>
      </div>

      {error && (
        <div className="p-4 rounded-lg bg-red-50 border border-red-200 text-red-700 flex items-center gap-2" role="alert">
          <AlertCircle className="w-5 h-5 flex-shrink-0" />
          {error}
        </div>
      )}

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
                placeholder="Search contacts (name, title, email)..."
                className="input pl-10"
              />
            </div>
            <div className="relative w-full sm:w-64">
              <Users className="absolute left-3 top-1/2 -translate-y-1/2 w-5 h-5 text-gray-400" />
              <select
                value={filters.company_id}
                onChange={e => handleFilterChange('company_id', e.target.value)}
                className="input pl-10 appearance-none"
              >
                <option value="">All Companies</option>
                {companies.map(c => (
                  <option key={c.id} value={c.id.toString()}>{c.name}</option>
                ))}
              </select>
            </div>
            <label className="flex items-center gap-2 cursor-pointer whitespace-nowrap">
              <input
                type="checkbox"
                checked={filters.verified_only}
                onChange={e => handleFilterChange('verified_only', e.target.checked)}
                className="rounded border-gray-300 text-primary-600 focus:ring-primary-500"
              />
              <span className="text-sm text-gray-700">Verified only</span>
            </label>
            <button type="submit" className="btn-primary whitespace-nowrap">
              Filter
            </button>
            {(filters.search || filters.company_id || filters.verified_only) && (
              <button type="button" onClick={clearFilters} className="btn-secondary whitespace-nowrap">
                <X className="w-4 h-4 mr-2" />
                Clear
              </button>
            )}
          </div>
        </div>
      </form>

      {/* Contacts List */}
      <div className="card">
        <div className="overflow-x-auto">
          <table className="w-full">
            <thead>
              <tr className="border-b border-gray-200">
                <th className="text-left p-4 font-medium text-gray-500">Contact</th>
                <th className="text-left p-4 font-medium text-gray-500 hidden md:table-cell">Company</th>
                <th className="text-left p-4 font-medium text-gray-500 hidden md:table-cell">Title</th>
                <th className="text-left p-4 font-medium text-gray-500 hidden lg:table-cell">Department</th>
                <th className="text-left p-4 font-medium text-gray-500 hidden lg:table-cell">Seniority</th>
                <th className="text-left p-4 font-medium text-gray-500">Email</th>
                <th className="text-left p-4 font-medium text-gray-500">Verification</th>
                <th className="text-left p-4 font-medium text-gray-500 hidden xl:table-cell">Source</th>
                <th className="text-right p-4 font-medium text-gray-500">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-100">
              {loading ? (
                <tr>
                  <td colSpan={9} className="text-center py-12">
                    <div className="animate-spin rounded-full h-8 w-8 border-4 border-primary-500 border-t-transparent mx-auto" />
                  </td>
                </tr>
              ) : contacts.length === 0 ? (
                <tr>
                  <td colSpan={9} className="text-center py-12 text-gray-500">
                    <Users className="w-12 h-12 mx-auto text-gray-300 mb-3" />
                    <p>No contacts found. Try adjusting your filters or run company research.</p>
                  </td>
                </tr>
              ) : (
                contacts.map(contact => (
                  <tr key={contact.id} className="hover:bg-gray-50">
                    <td className="p-4">
                      <div className="flex items-center gap-3">
                        <div className="w-10 h-10 rounded-lg bg-primary-100 flex items-center justify-center">
                          <User className="w-5 h-5 text-primary-600" />
                        </div>
                        <div>
                          <Link to={`/company-intelligence/contacts/${contact.id}`} className="font-medium text-gray-900 hover:text-primary-600">
                            {contact.full_name}
                          </Link>
                          {contact.linkedin_url && (
                            <a href={contact.linkedin_url} target="_blank" rel="noopener noreferrer" className="text-xs text-gray-500 hover:text-gray-700 flex items-center gap-1 mt-1">
                              <Linkedin className="w-3 h-3" />
                              LinkedIn
                            </a>
                          )}
                        </div>
                      </div>
                    </td>
                    <td className="p-4 hidden md:table-cell">
                      {contact.company && (
                        <Link to={`/company-intelligence/companies/${contact.company.id}`} className="text-gray-700 hover:text-primary-600">
                          {contact.company.name}
                        </Link>
                      )}
                    </td>
                    <td className="p-4 hidden md:table-cell text-sm text-gray-700">{contact.job_title}</td>
                    <td className="p-4 hidden lg:table-cell text-sm text-gray-600">{contact.department || '—'}</td>
                    <td className="p-4 hidden lg:table-cell text-sm text-gray-600">
                      {contact.seniority_level ? (
                        <span className="px-2 py-0.5 rounded-full text-xs bg-gray-100 text-gray-700">
                          {contact.seniority_level.charAt(0).toUpperCase() + contact.seniority_level.slice(1)}
                        </span>
                      ) : '—'}
                    </td>
                    <td className="p-4">
                      {contact.professional_email ? (
                        <a href={`mailto:${contact.professional_email}`} className="text-primary-600 hover:underline text-sm">{contact.professional_email}</a>
                      ) : (
                        <span className="text-gray-400 text-sm">—</span>
                      )}
                    </td>
                    <td className="p-4">
                      <span className={clsx('px-2 py-1 rounded-full text-xs font-medium', getVerificationColor(contact.email_verification_status))}>
                        {contact.email_verification_status.replace('_', ' ').replace(/\b\w/g, l => l.toUpperCase())}
                      </span>
                    </td>
                    <td className="p-4 hidden xl:table-cell text-sm text-gray-500 capitalize">
                      {contact.source_type.replace('_', ' ')}
                    </td>
                    <td className="p-4 text-right">
                      <Link
                        to={`/company-intelligence/contacts/${contact.id}`}
                        className="btn-secondary text-sm px-3 py-1.5"
                      >
                        <Eye className="w-4 h-4" />
                      </Link>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>

        {/* Pagination */}
        {contacts.length > 0 && (
          <div className="p-4 border-t border-gray-200 flex items-center justify-between">
            <p className="text-sm text-gray-500">
              Showing {filters.offset + 1} to {Math.min(filters.offset + filters.limit, filters.offset + contacts.length)} contacts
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
                disabled={contacts.length < filters.limit || loading}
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
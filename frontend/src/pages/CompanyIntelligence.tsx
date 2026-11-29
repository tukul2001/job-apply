import { useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { companyIntelligenceApi } from '../services/api'
import {
  Building2,
  Search,
  Users,
  Mail,
  Plus,
  Loader2,
  AlertCircle,
  ChevronRight,
  RefreshCw,
  Zap,
  Send,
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
  research_status: string
  last_researched_at?: string
  careers_email?: string
  recruitment_emails?: string[]
  created_at: string
}

interface ContactResearchJob {
  id: number
  company_name: string
  status: string
  result_summary?: Record<string, any>
  error_message?: string
  started_at?: string
  completed_at?: string
  created_at: string
}

interface CompanyIntelligenceSummary {
  total_companies: number
  total_contacts: number
  verified_contacts: number
  total_drafts: number
  recent_research_jobs: ContactResearchJob[]
  recent_companies: CompanyProfile[]
}

export default function CompanyIntelligence() {
  const navigate = useNavigate()
  const [summary, setSummary] = useState<CompanyIntelligenceSummary | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [researching, setResearching] = useState(false)
  const [researchInput, setResearchInput] = useState('')

  useEffect(() => {
    loadSummary()
  }, [])

  const loadSummary = async () => {
    try {
      setLoading(true)
      const [companies, jobs] = await Promise.all([
        companyIntelligenceApi.listCompanies({ limit: 5 }),
        companyIntelligenceApi.listResearchJobs({ limit: 5 }),
      ])

      // Get contact counts - would need a dedicated endpoint, approximating for now
      let totalContacts = 0
      let verifiedContacts = 0
      let totalDrafts = 0

      for (const company of companies) {
        try {
          const contacts = await companyIntelligenceApi.listContacts(company.id)
          totalContacts += contacts.length
          verifiedContacts += contacts.filter(c => c.is_verified).length
        } catch {}

        try {
          const drafts = await companyIntelligenceApi.listDrafts()
          totalDrafts += drafts.filter(d => d.company_contact_id).length
        } catch {}
      }

      setSummary({
        total_companies: companies.length,
        total_contacts: totalContacts,
        verified_contacts: verifiedContacts,
        total_drafts: totalDrafts,
        recent_research_jobs: jobs,
        recent_companies: companies,
      })
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Failed to load company intelligence')
    } finally {
      setLoading(false)
    }
  }

  const handleResearch = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!researchInput.trim()) return

    setResearching(true)
    setError('')
    try {
      await companyIntelligenceApi.researchCompany({
        company_name: researchInput.trim(),
        force_refresh: true,
      })
      setResearchInput('')
      loadSummary()
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Research failed')
    } finally {
      setResearching(false)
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

  if (loading) {
    return (
      <div className="flex items-center justify-center h-64">
        <div className="animate-spin rounded-full h-12 w-12 border-4 border-primary-500 border-t-transparent" />
      </div>
    )
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">Company Intelligence</h1>
          <p className="text-gray-600 mt-1">
            Research companies, discover contacts, verify emails, score relevance, and generate outreach
          </p>
        </div>
        <div className="flex gap-3">
          <button onClick={loadSummary} disabled={loading} className="btn-secondary">
            <RefreshCw className={clsx('w-4 h-4 mr-2', loading && 'animate-spin')} />
            Refresh
          </button>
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

      {/* Quick Research */}
      <div className="card">
        <div className="card-body">
          <h2 className="text-lg font-semibold text-gray-900 mb-4">Research a Company</h2>
          <p className="text-gray-600 mb-4">
            Enter a company name to research their careers page, discover HR/recruiter contacts, and verify emails.
          </p>
          <form onSubmit={handleResearch} className="flex gap-3">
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
                  Researching...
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

      {/* Stats Grid */}
      {summary && (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          <StatCard
            title="Companies Tracked"
            value={summary.total_companies}
            icon={<Building2 className="w-6 h-6" />}
            href="/company-intelligence/companies"
          />
          <StatCard
            title="Contacts Discovered"
            value={summary.total_contacts}
            icon={<Users className="w-6 h-6" />}
            href="/company-intelligence/contacts"
          />
          <StatCard
            title="Verified Contacts"
            value={summary.verified_contacts}
            icon={<Mail className="w-6 h-6" />}
            href="/company-intelligence/contacts?verified=true"
          />
          <StatCard
            title="Outreach Drafts"
            value={summary.total_drafts}
            icon={<Send className="w-6 h-6" />}
            href="/company-intelligence/outreach"
          />
        </div>
      )}

      {/* Quick Actions */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        <ActionCard
          title="Companies"
          description="Browse, add, and manage company profiles with research status"
          icon={<Building2 className="w-6 h-6" />}
          href="/company-intelligence/companies"
        />
        <ActionCard
          title="Contact Discovery"
          description="Discover HR/recruiter contacts from careers pages and company websites"
          icon={<Users className="w-6 h-6" />}
          href="/company-intelligence/contacts"
        />
        <ActionCard
          title="Outreach Generator"
          description="Generate personalized outreach emails using 7 proven templates"
          icon={<Send className="w-6 h-6" />}
          href="/company-intelligence/outreach"
        />
      </div>

      {/* Recent Research Jobs */}
      {summary?.recent_research_jobs.length && (
        <div className="card">
          <div className="card-header">
            <h2 className="text-lg font-semibold text-gray-900">Recent Research Jobs</h2>
            <Link to="/company-intelligence/research" className="text-sm text-primary-600 hover:underline">
              View all
            </Link>
          </div>
          <div className="card-body p-0">
            <div className="overflow-x-auto">
              <table className="w-full">
                <thead>
                  <tr className="border-b border-gray-200 bg-gray-50">
                    <th className="text-left p-4 font-medium text-gray-500">Company</th>
                    <th className="text-left p-4 font-medium text-gray-500">Status</th>
                    <th className="text-left p-4 font-medium text-gray-500">Started</th>
                    <th className="text-left p-4 font-medium text-gray-500">Completed</th>
                    <th className="text-right p-4 font-medium text-gray-500">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-gray-100">
                  {summary.recent_research_jobs.map(job => (
                    <tr key={job.id} className="hover:bg-gray-50">
                      <td className="p-4 font-medium text-gray-900">{job.company_name}</td>
                      <td className="p-4">
                        <span className={clsx('px-2 py-1 rounded-full text-xs font-medium', getStatusColor(job.status))}>
                          {job.status.charAt(0).toUpperCase() + job.status.slice(1)}
                        </span>
                      </td>
                      <td className="p-4 text-sm text-gray-500">{formatDate(job.started_at)}</td>
                      <td className="p-4 text-sm text-gray-500">{formatDate(job.completed_at)}</td>
                      <td className="p-4 text-right">
                        <Link
                          to={`/company-intelligence/research/${job.id}`}
                          className="btn-secondary text-sm px-3 py-1.5"
                        >
                          View
                        </Link>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}

      {/* Recent Companies */}
      {summary?.recent_companies.length && (
        <div className="card">
          <div className="card-header">
            <h2 className="text-lg font-semibold text-gray-900">Recent Companies</h2>
            <Link to="/company-intelligence/companies" className="text-sm text-primary-600 hover:underline">
              View all
            </Link>
          </div>
          <div className="card-body p-0">
            <div className="overflow-x-auto">
              <table className="w-full">
                <thead>
                  <tr className="border-b border-gray-200 bg-gray-50">
                    <th className="text-left p-4 font-medium text-gray-500">Company</th>
                    <th className="text-left p-4 font-medium text-gray-500 hidden md:table-cell">Industry</th>
                    <th className="text-left p-4 font-medium text-gray-500 hidden md:table-cell">Size</th>
                    <th className="text-left p-4 font-medium text-gray-500">Research Status</th>
                    <th className="text-left p-4 font-medium text-gray-500 hidden lg:table-cell">Last Researched</th>
                    <th className="text-right p-4 font-medium text-gray-500">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-gray-100">
                  {summary.recent_companies.map(company => (
                    <tr key={company.id} className="hover:bg-gray-50">
                      <td className="p-4">
                        <div className="flex items-center gap-3">
                          <div className="w-8 h-8 rounded-lg bg-primary-100 flex items-center justify-center">
                            <Building2 className="w-5 h-5 text-primary-600" />
                          </div>
                          <div>
                            <p className="font-medium text-gray-900">{company.name}</p>
                            {company.official_website && (
                              <p className="text-xs text-gray-500 truncate max-w-xs">{company.official_website}</p>
                            )}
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
                      <td className="p-4 text-right">
                        <Link
                          to={`/company-intelligence/companies/${company.id}`}
                          className="btn-secondary text-sm px-3 py-1.5"
                        >
                          View
                        </Link>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}

      {(!summary?.recent_companies.length && !summary?.recent_research_jobs.length) && (
        <div className="card text-center py-12">
          <div className="w-16 h-16 rounded-full bg-gray-100 flex items-center justify-center mx-auto mb-4">
            <Building2 className="w-8 h-8 text-gray-400" />
          </div>
          <h3 className="text-lg font-medium text-gray-900 mb-2">No companies yet</h3>
          <p className="text-gray-600 mb-4">Start by researching a company or adding one manually</p>
          <button onClick={() => navigate('/company-intelligence/companies/new')} className="btn-primary">
            <Plus className="w-4 h-4 mr-2" />
            Add Your First Company
          </button>
        </div>
      )}
    </div>
  )
}

function StatCard({ title, value, icon, href }: { title: string; value: number; icon: React.ReactNode; href: string }) {
  return (
    <Link to={href} className="card hover:shadow-md transition-shadow">
      <div className="card-body">
        <div className="flex items-center justify-between">
          <div>
            <p className="text-sm text-gray-500">{title}</p>
            <p className="text-3xl font-bold text-gray-900 mt-1">{value}</p>
          </div>
          <div className="w-12 h-12 rounded-xl bg-primary-100 flex items-center justify-center text-primary-600">
            {icon}
          </div>
        </div>
      </div>
    </Link>
  )
}

function ActionCard({ title, description, icon, href }: { title: string; description: string; icon: React.ReactNode; href: string }) {
  return (
    <Link to={href} className="card hover:shadow-md transition-shadow h-full">
      <div className="card-body">
        <div className="w-12 h-12 rounded-xl bg-primary-100 flex items-center justify-center text-primary-600 mb-4">
          {icon}
        </div>
        <h3 className="font-semibold text-gray-900 mb-2">{title}</h3>
        <p className="text-gray-600 text-sm">{description}</p>
        <div className="mt-4 flex items-center text-primary-600 text-sm font-medium">
          <span>Explore</span>
          <ChevronRight className="w-4 h-4 ml-1" />
        </div>
      </div>
    </Link>
  )
}
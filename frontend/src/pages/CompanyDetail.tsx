import { useEffect, useState } from 'react'
import { useParams, Link } from 'react-router-dom'
import { companyIntelligenceApi } from '../services/api'
import {
  Building2,
  Globe,
  Linkedin,
  Mail,
  Users,
  Loader2,
  AlertCircle,
  ChevronLeft,
  Edit,
  Trash2,
  Zap,
  Eye,
  Plus,
  RefreshCw,
  CheckCircle,
  Copy,
  Briefcase,
  Calendar,
  MapPin,
  User,
  FileText,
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
  contacts?: CompanyContact[]
}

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
  recruiter_profile?: any
  sources: any[]
  verification_history: any[]
}

export default function CompanyDetail() {
  const { id } = useParams<{ id: string }>()
  const companyId = parseInt(id || '0', 10)

  const [company, setCompany] = useState<CompanyProfile | null>(null)
  const [contacts, setContacts] = useState<CompanyContact[]>([])
  const [loading, setLoading] = useState(true)
  const [contactsLoading, setContactsLoading] = useState(false)
  const [error, setError] = useState('')
  const [success, setSuccess] = useState('')
  const [activeTab, setActiveTab] = useState<'details' | 'contacts' | 'research'>('details')
  const [researching, setResearching] = useState(false)
  const [deletingContactId, setDeletingContactId] = useState<number | null>(null)
  const [verifyingContactId, setVerifyingContactId] = useState<number | null>(null)
  const [discovering, setDiscovering] = useState(false)

  useEffect(() => {
    loadCompany()
  }, [companyId])

  const loadCompany = async () => {
    try {
      setLoading(true)
      const data = await companyIntelligenceApi.getCompany(companyId)
      setCompany(data)
      setContacts(data.contacts || [])
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Failed to load company')
    } finally {
      setLoading(false)
    }
  }

  const loadContacts = async () => {
    try {
      setContactsLoading(true)
      const data = await companyIntelligenceApi.listContacts(companyId)
      setContacts(data)
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Failed to load contacts')
    } finally {
      setContactsLoading(false)
    }
  }

  const handleResearch = async () => {
    if (!company) return
    setResearching(true)
    try {
      await companyIntelligenceApi.researchCompany({
        company_name: company.name,
        force_refresh: true,
      })
      setSuccess('Research started')
      loadCompany()
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Research failed')
    } finally {
      setResearching(false)
    }
  }

  const handleDiscoverContacts = async () => {
    setDiscovering(true)
    try {
      const data = await companyIntelligenceApi.discoverContacts(companyId)
      setSuccess(`Discovered ${data.length} new contacts`)
      loadContacts()
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Contact discovery failed')
    } finally {
      setDiscovering(false)
    }
  }

  const handleVerifyContact = async (contactId: number) => {
    setVerifyingContactId(contactId)
    try {
      await companyIntelligenceApi.verifyContactEmail(contactId)
      setSuccess('Email verification completed')
      loadContacts()
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Verification failed')
    } finally {
      setVerifyingContactId(null)
    }
  }

  const handleDeleteContact = async (contactId: number) => {
    if (!confirm('Delete this contact?')) return
    setDeletingContactId(contactId)
    try {
      // Need delete endpoint
      setSuccess('Delete contact requires backend endpoint')
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Failed to delete contact')
    } finally {
      setDeletingContactId(null)
    }
  }

  const copyToClipboard = (text: string) => {
    navigator.clipboard.writeText(text)
    setSuccess('Copied to clipboard')
    setTimeout(() => setSuccess(''), 2000)
  }

  const getStatusColor = (status: string) => {
    switch (status) {
      case 'completed': return 'bg-green-100 text-green-800'
      case 'running': return 'bg-blue-100 text-blue-800'
      case 'pending': return 'bg-yellow-100 text-yellow-800'
      case 'failed': return 'bg-red-100 text-red-800'
      default: return 'bg-gray-100 text-gray-800'
    }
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

  if (loading) {
    return (
      <div className="flex items-center justify-center h-64">
        <div className="animate-spin rounded-full h-12 w-12 border-4 border-primary-500 border-t-transparent" />
      </div>
    )
  }

  if (!company) {
    return (
      <div className="text-center py-12">
        <AlertCircle className="w-12 h-12 text-gray-400 mx-auto mb-4" />
        <h2 className="text-xl font-semibold text-gray-900">Company not found</h2>
        <Link to="/company-intelligence/companies" className="btn-primary mt-4 inline-block">
          Back to Companies
        </Link>
      </div>
    )
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div className="flex items-center gap-4">
          <Link
            to="/company-intelligence/companies"
            className="p-2 rounded-lg text-gray-500 hover:bg-gray-100 hover:text-gray-700"
          >
            <ChevronLeft className="w-5 h-5" />
          </Link>
          <div>
            <h1 className="text-2xl font-bold text-gray-900">{company.name}</h1>
            <p className="text-gray-600 mt-1">
              {company.industry && `${company.industry} • `}{company.company_size && `${company.company_size} • `}
              <span className={clsx('px-2 py-0.5 rounded-full text-xs font-medium', getStatusColor(company.research_status))}>
                {company.research_status.charAt(0).toUpperCase() + company.research_status.slice(1)}
              </span>
            </p>
          </div>
        </div>
        <div className="flex gap-2">
          <button onClick={handleResearch} disabled={researching} className="btn-secondary">
            {researching ? (
              <>
                <Loader2 className="animate-spin w-4 h-4 mr-2" />
                Researching...
              </>
            ) : (
              <>
                <Zap className="w-4 h-4 mr-2" />
                Research
              </>
            )}
          </button>
          <Link to={`/company-intelligence/companies/${companyId}/edit`} className="btn-secondary">
            <Edit className="w-4 h-4 mr-2" />
            Edit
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

      {/* Tabs */}
      <div className="card">
        <div className="border-b border-gray-200">
          <nav className="flex gap-1 px-4" aria-label="Company tabs">
            <button
              onClick={() => setActiveTab('details')}
              className={clsx(
                'px-4 py-3 text-sm font-medium border-b-2 transition-colors',
                activeTab === 'details'
                  ? 'border-primary-600 text-primary-600'
                  : 'border-transparent text-gray-500 hover:text-gray-700 hover:border-gray-300'
              )}
            >
              Details
            </button>
            <button
              onClick={() => setActiveTab('contacts')}
              className={clsx(
                'px-4 py-3 text-sm font-medium border-b-2 transition-colors flex items-center gap-2',
                activeTab === 'contacts'
                  ? 'border-primary-600 text-primary-600'
                  : 'border-transparent text-gray-500 hover:text-gray-700 hover:border-gray-300'
              )}
            >
              Contacts <span className="px-2 py-0.5 text-xs bg-gray-100 rounded-full">{contacts.length}</span>
            </button>
            <button
              onClick={() => setActiveTab('research')}
              className={clsx(
                'px-4 py-3 text-sm font-medium border-b-2 transition-colors',
                activeTab === 'research'
                  ? 'border-primary-600 text-primary-600'
                  : 'border-transparent text-gray-500 hover:text-gray-700 hover:border-gray-300'
              )}
            >
              Research
            </button>
          </nav>
        </div>

        <div className="card-body">
          {activeTab === 'details' && <CompanyDetailsTab company={company} copyToClipboard={copyToClipboard} />}
          {activeTab === 'contacts' && <ContactsTab
            companyId={companyId}
            contacts={contacts}
            loading={contactsLoading}
            onRefresh={loadContacts}
            onDiscover={handleDiscoverContacts}
            onVerify={handleVerifyContact}
            onDelete={handleDeleteContact}
            verifyingId={verifyingContactId}
            deletingId={deletingContactId}
            discovering={discovering}
            getVerificationColor={getVerificationColor}
            copyToClipboard={copyToClipboard}
          />}
          {activeTab === 'research' && <ResearchTab company={company} onResearch={handleResearch} researching={researching} />}
        </div>
      </div>
    </div>
  )
}

function CompanyDetailsTab({ company, copyToClipboard }: { company: CompanyProfile; copyToClipboard: (text: string) => void }) {
  return (
    <div className="space-y-6">
      {/* Basic Info */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
        <InfoCard title="Website" value={company.official_website || '—'} icon={<Globe className="w-5 h-5" />}
          action={company.official_website ? <a href={company.official_website} target="_blank" rel="noopener noreferrer" className="text-primary-600 hover:underline text-sm">Open</a> : null} />
        <InfoCard title="Careers Page" value={company.careers_page_url || '—'} icon={<Briefcase className="w-5 h-5" />}
          action={company.careers_page_url ? <a href={company.careers_page_url} target="_blank" rel="noopener noreferrer" className="text-primary-600 hover:underline text-sm">Open</a> : null} />
        <InfoCard title="LinkedIn" value={company.linkedin_url || '—'} icon={<Linkedin className="w-5 h-5" />}
          action={company.linkedin_url ? <a href={company.linkedin_url} target="_blank" rel="noopener noreferrer" className="text-primary-600 hover:underline text-sm">Open</a> : null} />
        <InfoCard title="Industry" value={company.industry || '—'} icon={<Building2 className="w-5 h-5" />} />
        <InfoCard title="Company Size" value={company.company_size || '—'} icon={<Users className="w-5 h-5" />} />
        <InfoCard title="Founded" value={company.founded_year?.toString() || '—'} icon={<Calendar className="w-5 h-5" />} />
        <InfoCard title="Headquarters" value={company.headquarters_location || '—'} icon={<MapPin className="w-5 h-5" />} />
        <InfoCard title="Careers Email" value={company.careers_email || '—'} icon={<Mail className="w-5 h-5" />}
          action={company.careers_email ? <button onClick={() => copyToClipboard(company.careers_email!)} className="text-primary-600 hover:underline text-sm">Copy</button> : null} />
        <InfoCard title="Recruitment Emails" value={company.recruitment_emails?.join(', ') || '—'} icon={<Mail className="w-5 h-5" />} />
        <InfoCard title="Contact Form" value={company.contact_form_url || '—'} icon={<FileText className="w-5 h-5" />} />
      </div>

      {/* Description */}
      {company.description && (
        <div className="card bg-gray-50">
          <div className="card-body">
            <h3 className="font-semibold text-gray-900 mb-2">Description</h3>
            <p className="text-gray-700 whitespace-pre-wrap">{company.description}</p>
          </div>
        </div>
      )}

      {/* Timestamps */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-sm text-gray-500">
        <div>
          <p className="font-medium text-gray-900">Created</p>
          <p>{new Date(company.created_at).toLocaleString()}</p>
        </div>
        <div>
          <p className="font-medium text-gray-900">Last Updated</p>
          <p>{company.updated_at ? new Date(company.updated_at).toLocaleString() : '—'}</p>
        </div>
        <div>
          <p className="font-medium text-gray-900">Last Researched</p>
          <p>{company.last_researched_at ? new Date(company.last_researched_at).toLocaleString() : 'Never'}</p>
        </div>
      </div>
    </div>
  )
}

function ContactsTab({
  contacts,
  loading,
  onRefresh,
  onDiscover,
  onVerify,
  onDelete,
  verifyingId,
  deletingId,
  discovering,
  getVerificationColor,
  copyToClipboard,
}: any) {
  return (
    <div className="space-y-4">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <h3 className="font-semibold text-gray-900">Discovered Contacts ({contacts.length})</h3>
        <div className="flex gap-2">
          <button onClick={onDiscover} disabled={discovering} className="btn-secondary">
            {discovering ? (
              <>
                <Loader2 className="animate-spin w-4 h-4 mr-2" />
                Discovering...
              </>
            ) : (
              <>
                <Plus className="w-4 h-4 mr-2" />
                Discover Contacts
              </>
            )}
          </button>
          <button onClick={onRefresh} disabled={loading} className="btn-secondary">
            <RefreshCw className={clsx('w-4 h-4 mr-2', loading && 'animate-spin')} />
            Refresh
          </button>
        </div>
      </div>

      {loading ? (
        <div className="flex items-center justify-center py-12">
          <div className="animate-spin rounded-full h-8 w-8 border-4 border-primary-500 border-t-transparent" />
        </div>
      ) : contacts.length === 0 ? (
        <div className="text-center py-12">
          <Users className="w-12 h-12 text-gray-300 mx-auto mb-4" />
          <h4 className="text-lg font-medium text-gray-900 mb-2">No contacts yet</h4>
          <p className="text-gray-600 mb-4">Click "Discover Contacts" to find HR/recruiter contacts from careers pages and company websites</p>
          <button onClick={onDiscover} disabled={discovering} className="btn-primary">
            <Plus className="w-4 h-4 mr-2" />
            Discover Contacts
          </button>
        </div>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full">
            <thead>
              <tr className="border-b border-gray-200 bg-gray-50">
                <th className="text-left p-4 font-medium text-gray-500">Name</th>
                <th className="text-left p-4 font-medium text-gray-500 hidden md:table-cell">Title</th>
                <th className="text-left p-4 font-medium text-gray-500 hidden md:table-cell">Department</th>
                <th className="text-left p-4 font-medium text-gray-500 hidden lg:table-cell">Seniority</th>
                <th className="text-left p-4 font-medium text-gray-500">Email</th>
                <th className="text-left p-4 font-medium text-gray-500">Verification</th>
                <th className="text-left p-4 font-medium text-gray-500 hidden xl:table-cell">Source</th>
                <th className="text-right p-4 font-medium text-gray-500">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-100">
              {contacts.map(contact => (
                <tr key={contact.id} className="hover:bg-gray-50">
                  <td className="p-4 font-medium text-gray-900">
                    <div className="flex items-center gap-2">
                      <div className="w-8 h-8 rounded-full bg-primary-100 flex items-center justify-center">
                        <User className="w-4 h-4 text-primary-600" />
                      </div>
                      <Link to={`/company-intelligence/contacts/${contact.id}`}>{contact.full_name}</Link>
                    </div>
                  </td>
                  <td className="p-4 hidden md:table-cell text-sm text-gray-700">{contact.job_title}</td>
                  <td className="p-4 hidden md:table-cell text-sm text-gray-600">{contact.department || '—'}</td>
                  <td className="p-4 hidden lg:table-cell text-sm text-gray-600">
                    {contact.seniority_level ? (
                      <span className="px-2 py-0.5 rounded-full text-xs bg-gray-100 text-gray-700">
                        {contact.seniority_level.charAt(0).toUpperCase() + contact.seniority_level.slice(1)}
                      </span>
                    ) : '—'}
                  </td>
                  <td className="p-4">
                    {contact.professional_email ? (
                      <div className="flex items-center gap-2">
                        <a href={`mailto:${contact.professional_email}`} className="text-primary-600 hover:underline text-sm">{contact.professional_email}</a>
                        <button onClick={() => copyToClipboard(contact.professional_email!)} className="p-1 text-gray-400 hover:text-gray-600" title="Copy email">
                          <Copy className="w-4 h-4" />
                        </button>
                      </div>
                    ) : (
                      <span className="text-gray-400 text-sm">—</span>
                    )}
                  </td>
                  <td className="p-4">
                    <span className={clsx('px-2 py-1 rounded-full text-xs font-medium', getVerificationColor(contact.email_verification_status))}>
                      {contact.email_verification_status.replace('_', ' ').replace(/\b\w/g, l => l.toUpperCase())}
                    </span>
                  </td>
                  <td className="p-4 hidden xl:table-cell text-sm text-gray-500">
                    <span className="capitalize">{contact.source_type.replace('_', ' ')}</span>
                  </td>
                  <td className="p-4 text-right">
                    <div className="flex items-center justify-end gap-2">
                      {contact.professional_email && (
                        <button
                          onClick={() => onVerify(contact.id)}
                          disabled={verifyingId === contact.id}
                          className="btn-secondary text-sm px-3 py-1.5"
                          title="Verify email"
                        >
                          {verifyingId === contact.id ? (
                            <Loader2 className="animate-spin w-4 h-4" />
                          ) : (
                            <Mail className="w-4 h-4" />
                          )}
                        </button>
                      )}
                      <Link to={`/company-intelligence/contacts/${contact.id}`} className="btn-secondary text-sm px-3 py-1.5" title="View">
                        <Eye className="w-4 h-4" />
                      </Link>
                      <button
                        onClick={() => onDelete(contact.id)}
                        disabled={deletingId === contact.id}
                        className="btn-secondary text-sm px-3 py-1.5 text-red-600 hover:bg-red-50"
                        title="Delete"
                      >
                        {deletingId === contact.id ? (
                          <Loader2 className="animate-spin w-4 h-4" />
                        ) : (
                          <Trash2 className="w-4 h-4" />
                        )}
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  )
}

function ResearchTab({ company, onResearch, researching }: { company: CompanyProfile; onResearch: () => void; researching: boolean }) {
  return (
    <div className="space-y-6">
      <div className="card bg-blue-50 border-blue-200">
        <div className="card-body">
          <h3 className="font-semibold text-gray-900 mb-2">Research This Company</h3>
          <p className="text-gray-700 mb-4">
            Run a fresh research job to discover the company's careers page, extract HR/recruiter contacts, and verify emails.
            The research will scrape the careers page, search the company website, and use AI to extract contact information.
          </p>
          <button onClick={onResearch} disabled={researching} className="btn-primary">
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
        </div>
      </div>

      <div className="card">
        <div className="card-body">
          <h3 className="font-semibold text-gray-900 mb-4">Research Process</h3>
          <div className="space-y-4">
            <ResearchStep number={1} title="Find Careers Page" description="Search for the company's official careers page using known patterns (careers.company.com, company.com/careers, etc.)" />
            <ResearchStep number={2} title="Scrape Careers Page" description="Use browser automation to load the careers page and extract visible contact information, team listings, and recruiter profiles" />
            <ResearchStep number={3} title="Search Company Website" description="Search the main company website for team pages, about pages, and leadership sections that may contain contact information" />
            <ResearchStep number={4} title="Extract Contacts with AI" description="Use LLM to analyze scraped content and extract structured contact data (names, titles, emails, departments, seniority)" />
            <ResearchStep number={5} title="Verify Emails" description="Run multi-level email verification: syntax check → domain/MX records → source verification" />
            <ResearchStep number={6} title="Store & Deduplicate" description="Save contacts with source attribution, confidence scores, and verification history. Deduplicate by email/LinkedIn." />
          </div>
        </div>
      </div>

      {company.last_researched_at && (
        <div className="card bg-gray-50">
          <div className="card-body">
            <h3 className="font-semibold text-gray-900 mb-2">Last Research</h3>
            <p className="text-gray-700">Completed on {new Date(company.last_researched_at).toLocaleString()}</p>
            <p className="text-gray-600 text-sm mt-2">Found {company.contacts?.length || 0} contacts</p>
          </div>
        </div>
      )}
    </div>
  )
}

function InfoCard({ title, value, icon, action }: { title: string; value: string; icon: React.ReactNode; action?: React.ReactNode }) {
  return (
    <div className="card">
      <div className="card-body">
        <div className="flex items-center gap-2 text-gray-500 mb-1">
          {icon}
          <p className="text-sm font-medium">{title}</p>
        </div>
        <p className="text-gray-900 font-medium">{value}</p>
        {action && <div className="mt-2">{action}</div>}
      </div>
    </div>
  )
}

function ResearchStep({ number, title, description }: { number: number; title: string; description: string }) {
  return (
    <div className="flex gap-4">
      <div className="flex-shrink-0 w-8 h-8 rounded-full bg-primary-100 text-primary-600 flex items-center justify-center font-bold text-sm">
        {number}
      </div>
      <div>
        <h4 className="font-medium text-gray-900">{title}</h4>
        <p className="text-sm text-gray-600">{description}</p>
      </div>
    </div>
  )
}
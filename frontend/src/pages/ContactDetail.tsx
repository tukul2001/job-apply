import { useEffect, useState } from 'react'
import { useParams, Link } from 'react-router-dom'
import { companyIntelligenceApi } from '../services/api'
import {
  User,
  Mail,
  Linkedin,
  Globe,
  Building2,
  Loader2,
  AlertCircle,
  ChevronLeft,
  Copy,
  CheckCircle,
  X,
  Shield,
  Clock,
  History,
  Target,
  TrendingUp,
  Send,
  Briefcase,
  Users,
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
  raw_extracted_data?: Record<string, any>
  email_verification_status: string
  verification_details?: Record<string, any>
  last_verified_at?: string
  is_verified: boolean
  created_at: string
  updated_at?: string
  recruiter_profile?: any
  sources: any[]
  verification_history: any[]
  company?: { id: number; name: string }
}

export default function ContactDetail() {
  const { id } = useParams<{ id: string }>()
  const contactId = parseInt(id || '0', 10)

  const [contact, setContact] = useState<CompanyContact | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [success, setSuccess] = useState('')
  const [verifying, setVerifying] = useState(false)

  useEffect(() => {
    loadContact()
  }, [contactId])

  const loadContact = async () => {
    try {
      setLoading(true)
      const data = await companyIntelligenceApi.getContact(contactId)
      setContact(data)
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Failed to load contact')
    } finally {
      setLoading(false)
    }
  }

  const handleVerify = async () => {
    if (!contact) return
    setVerifying(true)
    try {
      await companyIntelligenceApi.verifyContactEmail(contact.id)
      setSuccess('Email verification completed')
      loadContact()
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Verification failed')
    } finally {
      setVerifying(false)
    }
  }

  const copyToClipboard = (text: string) => {
    navigator.clipboard.writeText(text)
    setSuccess('Copied to clipboard')
    setTimeout(() => setSuccess(''), 2000)
  }

  const formatDate = (dateStr?: string) => dateStr ? new Date(dateStr).toLocaleString() : '—'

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

  const getVerificationIcon = (status: string) => {
    switch (status) {
      case 'source_verified': return <Shield className="w-4 h-4" />
      case 'delivery_confirmed': return <CheckCircle className="w-4 h-4" />
      case 'domain_checked': return <Globe className="w-4 h-4" />
      case 'format_valid': return <Mail className="w-4 h-4" />
      case 'mailbox_unconfirmed': return <Clock className="w-4 h-4" />
      case 'unverified': return <X className="w-4 h-4" />
      case 'invalid': return <AlertCircle className="w-4 h-4" />
      default: return <X className="w-4 h-4" />
    }
  }

  const getSourceTypeIcon = (type: string) => {
    switch (type) {
      case 'careers_page': return <Briefcase className="w-4 h-4" />
      case 'company_website': return <Globe className="w-4 h-4" />
      case 'linkedin': return <Linkedin className="w-4 h-4" />
      case 'public_directory': return <Users className="w-4 h-4" />
      default: return <Building2 className="w-4 h-4" />
    }
  }

  if (loading) {
    return (
      <div className="flex items-center justify-center h-64">
        <div className="animate-spin rounded-full h-12 w-12 border-4 border-primary-500 border-t-transparent" />
      </div>
    )
  }

  if (!contact) {
    return (
      <div className="text-center py-12">
        <AlertCircle className="w-12 h-12 text-gray-400 mx-auto mb-4" />
        <h2 className="text-xl font-semibold text-gray-900">Contact not found</h2>
        <Link to="/company-intelligence/contacts" className="btn-primary mt-4 inline-block">
          Back to Contacts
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
            to="/company-intelligence/contacts"
            className="p-2 rounded-lg text-gray-500 hover:bg-gray-100 hover:text-gray-700"
          >
            <ChevronLeft className="w-5 h-5" />
          </Link>
          <div className="flex items-center gap-4">
            <div className="w-16 h-16 rounded-xl bg-primary-100 flex items-center justify-center">
              <User className="w-8 h-8 text-primary-600" />
            </div>
            <div>
              <h1 className="text-2xl font-bold text-gray-900">{contact.full_name}</h1>
              <p className="text-gray-600">{contact.job_title}</p>
              {contact.company && (
                <Link to={`/company-intelligence/companies/${contact.company.id}`} className="text-primary-600 hover:underline text-sm flex items-center gap-1 mt-1">
                  <Building2 className="w-3 h-3" />
                  {contact.company.name}
                </Link>
              )}
            </div>
          </div>
        </div>
        <div className="flex gap-2">
          <button onClick={handleVerify} disabled={verifying} className="btn-secondary">
            {verifying ? (
              <>
                <Loader2 className="animate-spin w-4 h-4 mr-2" />
                Verifying...
              </>
            ) : (
              <>
                <Shield className="w-4 h-4 mr-2" />
                Verify Email
              </>
            )}
          </button>
          {contact.company && (
            <Link to={`/company-intelligence/companies/${contact.company.id}`} className="btn-secondary">
              <Building2 className="w-4 h-4 mr-2" />
              Company
            </Link>
          )}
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

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Main Info */}
        <div className="lg:col-span-2 space-y-6">
          {/* Contact Details */}
          <div className="card">
            <div className="card-header">
              <h2 className="text-lg font-semibold text-gray-900">Contact Information</h2>
            </div>
            <div className="card-body space-y-4">
              <DetailRow label="Email" icon={<Mail className="w-5 h-5" />}>
                {contact.professional_email ? (
                  <div className="flex items-center gap-2">
                    <a href={`mailto:${contact.professional_email}`} className="text-primary-600 hover:underline">{contact.professional_email}</a>
                    <button onClick={() => copyToClipboard(contact.professional_email!)} className="p-1 text-gray-400 hover:text-gray-600" title="Copy">
                      <Copy className="w-4 h-4" />
                    </button>
                  </div>
                ) : (
                  <span className="text-gray-400">Not provided</span>
                )}
              </DetailRow>

              <DetailRow label="LinkedIn" icon={<Linkedin className="w-5 h-5" />}>
                {contact.linkedin_url ? (
                  <a href={contact.linkedin_url} target="_blank" rel="noopener noreferrer" className="text-primary-600 hover:underline flex items-center gap-2">
                    {contact.linkedin_url}
                    <Copy className="w-4 h-4 text-gray-400" />
                  </a>
                ) : (
                  <span className="text-gray-400">Not provided</span>
                )}
              </DetailRow>

              <DetailRow label="Department" icon={<Building2 className="w-5 h-5" />}>
                {contact.department || <span className="text-gray-400">—</span>}
              </DetailRow>

              <DetailRow label="Seniority" icon={<TrendingUp className="w-5 h-5" />}>
                {contact.seniority_level ? (
                  <span className="px-3 py-1 rounded-full text-sm bg-gray-100 text-gray-700 capitalize">
                    {contact.seniority_level}
                  </span>
                ) : (
                  <span className="text-gray-400">—</span>
                )}
              </DetailRow>

              <DetailRow label="Confidence Score" icon={<Target className="w-5 h-5" />}>
                <div className="flex items-center gap-3">
                  <div className="flex-1 max-w-xs h-2 bg-gray-200 rounded-full overflow-hidden">
                    <div
                      className="h-full bg-primary-600 rounded-full transition-all"
                      style={{ width: `${contact.confidence_score}%` }}
                    />
                  </div>
                  <span className="text-sm font-medium text-gray-900 w-12 text-right">{contact.confidence_score.toFixed(0)}%</span>
                </div>
              </DetailRow>

              <DetailRow label="Source" icon={getSourceTypeIcon(contact.source_type)}>
                <div className="flex items-center gap-2">
                  <span className="capitalize">{contact.source_type.replace('_', ' ')}</span>
                  {contact.source_url && (
                    <a href={contact.source_url} target="_blank" rel="noopener noreferrer" className="text-primary-600 hover:underline text-sm">
                      View source
                    </a>
                  )}
                </div>
              </DetailRow>
            </div>
          </div>

          {/* Verification Status */}
          <div className="card">
            <div className="card-header">
              <h2 className="text-lg font-semibold text-gray-900 flex items-center gap-2">
                {getVerificationIcon(contact.email_verification_status)}
                Email Verification Status
              </h2>
            </div>
            <div className="card-body">
              <div className="flex items-center gap-3 mb-4">
                <span className={clsx('px-3 py-1 rounded-full text-sm font-medium', getVerificationColor(contact.email_verification_status))}>
                  {contact.email_verification_status.replace('_', ' ').replace(/\b\w/g, l => l.toUpperCase())}
                </span>
                {contact.is_verified && (
                  <span className="px-3 py-1 rounded-full text-sm font-medium bg-green-100 text-green-800 flex items-center gap-1">
                    <CheckCircle className="w-3 h-3" />
                    Verified
                  </span>
                )}
              </div>

              {contact.verification_details && (
                <div className="bg-gray-50 p-4 rounded-lg text-sm">
                  <p className="font-medium text-gray-900 mb-2">Verification Details</p>
                  <pre className="text-gray-600 overflow-auto max-h-40">{JSON.stringify(contact.verification_details, null, 2)}</pre>
                </div>
              )}

              <DetailRow label="Last Verified" icon={<Clock className="w-5 h-5" />}>
                {contact.last_verified_at ? formatDate(contact.last_verified_at) : 'Never'}
              </DetailRow>
            </div>
          </div>

          {/* Verification History */}
          {contact.verification_history && contact.verification_history.length > 0 && (
            <div className="card">
              <div className="card-header">
                <h2 className="text-lg font-semibold text-gray-900 flex items-center gap-2">
                  <History className="w-5 h-5" />
                  Verification History
                </h2>
              </div>
              <div className="card-body p-0">
                <div className="divide-y divide-gray-100">
                  {contact.verification_history.map((entry: any) => (
                    <div key={entry.id} className="p-4 hover:bg-gray-50">
                      <div className="flex items-center justify-between">
                        <div className="flex items-center gap-3">
                          {getVerificationIcon(entry.verification_level)}
                          <div>
                            <p className="font-medium text-gray-900 capitalize">{entry.verification_level.replace('_', ' ')}</p>
                            <p className="text-sm text-gray-500">{entry.verification_method.replace('_', ' ').toUpperCase()}</p>
                          </div>
                        </div>
                        <span className="text-sm text-gray-500">{formatDate(entry.verified_at)}</span>
                      </div>
                      {entry.details && (
                        <div className="mt-2 ml-7 text-sm text-gray-600">
                          <pre className="overflow-auto max-h-32">{JSON.stringify(entry.details, null, 2)}</pre>
                        </div>
                      )}
                    </div>
                  ))}
                </div>
              </div>
            </div>
          )}

          {/* Sources */}
          {contact.sources && contact.sources.length > 0 && (
            <div className="card">
              <div className="card-header">
                <h2 className="text-lg font-semibold text-gray-900 flex items-center gap-2">
                  <Globe className="w-5 h-5" />
                  Sources
                </h2>
              </div>
              <div className="card-body p-0">
                <div className="divide-y divide-gray-100">
                  {contact.sources.map((source: any) => (
                    <div key={source.id} className="p-4 hover:bg-gray-50">
                      <div className="flex items-center gap-3">
                        {getSourceTypeIcon(source.source_type)}
                        <div className="flex-1">
                          <p className="font-medium text-gray-900 capitalize">{source.source_type.replace('_', ' ')}</p>
                          <a href={source.source_url} target="_blank" rel="noopener noreferrer" className="text-sm text-primary-600 hover:underline">
                            {source.source_url}
                          </a>
                        </div>
                        <span className="text-sm text-gray-500">{formatDate(source.extracted_at)}</span>
                      </div>
                      {source.extracted_data && (
                        <div className="mt-2 ml-7 text-sm text-gray-600">
                          <pre className="overflow-auto max-h-32">{JSON.stringify(source.extracted_data, null, 2)}</pre>
                        </div>
                      )}
                    </div>
                  ))}
                </div>
              </div>
            </div>
          )}

          {/* Recruiter Profile */}
          {contact.recruiter_profile && (
            <div className="card">
              <div className="card-header">
                <h2 className="text-lg font-semibold text-gray-900 flex items-center gap-2">
                  <User className="w-5 h-5" />
                  Recruiter Profile
                </h2>
              </div>
              <div className="card-body space-y-4">
                {contact.recruiter_profile.specialization && (
                  <DetailRow label="Specialization" icon={<Target className="w-5 h-5" />}>
                    {contact.recruiter_profile.specialization}
                  </DetailRow>
                )}
                {contact.recruiter_profile.years_experience && (
                  <DetailRow label="Years Experience" icon={<Clock className="w-5 h-5" />}>
                    {contact.recruiter_profile.years_experience}
                  </DetailRow>
                )}
                {contact.recruiter_profile.notable_companies && contact.recruiter_profile.notable_companies.length > 0 && (
                  <DetailRow label="Notable Companies" icon={<Building2 className="w-5 h-5" />}>
                    <div className="flex flex-wrap gap-2">
                      {contact.recruiter_profile.notable_companies.map((c: string, i: number) => (
                        <span key={i} className="px-2 py-1 bg-gray-100 rounded text-sm">{c}</span>
                      ))}
                    </div>
                  </DetailRow>
                )}
                {contact.recruiter_profile.recruitment_focus && contact.recruiter_profile.recruitment_focus.length > 0 && (
                  <DetailRow label="Recruitment Focus" icon={<Target className="w-5 h-5" />}>
                    <div className="flex flex-wrap gap-2">
                      {contact.recruiter_profile.recruitment_focus.map((f: string, i: number) => (
                        <span key={i} className="px-2 py-1 bg-primary-100 text-primary-700 rounded text-sm">{f}</span>
                      ))}
                    </div>
                  </DetailRow>
                )}
                {contact.recruiter_profile.response_rate_estimate && (
                  <DetailRow label="Response Rate" icon={<TrendingUp className="w-5 h-5" />}>
                    {contact.recruiter_profile.response_rate_estimate}
                  </DetailRow>
                )}
                {contact.recruiter_profile.preferred_contact_method && (
                  <DetailRow label="Preferred Contact" icon={<Mail className="w-5 h-5" />}>
                    {contact.recruiter_profile.preferred_contact_method}
                  </DetailRow>
                )}
              </div>
            </div>
          )}
        </div>

        {/* Sidebar */}
        <div className="space-y-4">
          <div className="card">
            <div className="card-body">
              <h3 className="font-semibold text-gray-900 mb-4">Quick Actions</h3>
              <div className="space-y-2">
                {contact.professional_email && (
                  <a
                    href={`mailto:${contact.professional_email}`}
                    className="btn-secondary w-full justify-start"
                  >
                    <Mail className="w-4 h-4 mr-2" />
                    Send Email
                  </a>
                )}
                {contact.linkedin_url && (
                  <a
                    href={contact.linkedin_url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="btn-secondary w-full justify-start"
                  >
                    <Linkedin className="w-4 h-4 mr-2" />
                    Connect on LinkedIn
                  </a>
                )}
                <Link
                  to={`/company-intelligence/outreach/new?contact_id=${contact.id}`}
                  className="btn-primary w-full justify-center"
                >
                  <Send className="w-4 h-4 mr-2" />
                  Generate Outreach
                </Link>
              </div>
            </div>
          </div>

          <div className="card bg-gray-50">
            <div className="card-body">
              <h3 className="font-semibold text-gray-900 mb-2">Created</h3>
              <p className="text-gray-600">{formatDate(contact.created_at)}</p>
              {contact.updated_at && (
                <p className="text-xs text-gray-500 mt-1">Updated {formatDate(contact.updated_at)}</p>
              )}
            </div>
          </div>
        </div>
      </div>
    </div>
  )
}

function DetailRow({ label, icon, children }: { label: string; icon: React.ReactNode; children: React.ReactNode }) {
  return (
    <div className="flex gap-4">
      <div className="flex-shrink-0 w-10 h-10 rounded-lg bg-gray-100 flex items-center justify-center text-gray-600">
        {icon}
      </div>
      <div className="flex-1">
        <p className="text-sm text-gray-500">{label}</p>
        <div>{children}</div>
      </div>
    </div>
  )
}


import { useEffect, useState } from 'react'
import { useParams, useNavigate, Link } from 'react-router-dom'
import { jobApi, resumeApi, applicationApi, companyIntelligenceApi } from '../services/api'
import { MapPin, Globe, DollarSign, Calendar, Briefcase, Sparkles, Loader2, AlertCircle, CheckCircle, ArrowLeft, FileText, ChevronDown, ChevronUp, Bot, Target, Upload, Building2, Users, Send, Zap, Link as LinkIcon, Mail } from 'lucide-react'
import { clsx } from 'clsx'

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
    responsibilities: string[]
    experience_level?: string
    education_requirements?: string[]
  }
}

interface MatchResult {
  match_score: number
  verdict: string
  skill_match: { matched: string[]; missing: string[] }
  experience_match: string
  details: Record<string, any>
}

interface Resume {
  id: number
  title: string
  skills?: string[]
}

export default function JobDetail() {
  const { id } = useParams<{ id: string }>()
  const navigate = useNavigate()
  const [job, setJob] = useState<Job | null>(null)
  const [match, setMatch] = useState<MatchResult | null>(null)
  const [resumes, setResumes] = useState<Resume[]>([])
  const [selectedResumeId, setSelectedResumeId] = useState<number | null>(null)
  const [loading, setLoading] = useState(true)
  const [analyzing, setAnalyzing] = useState(false)
  const [matching, setMatching] = useState(false)
  const [applying, setApplying] = useState(false)
  const [error, setError] = useState('')
  const [success, setSuccess] = useState('')
  const [showAnalysis, setShowAnalysis] = useState(false)
  const [useLlm, setUseLlm] = useState(true)

  // Company Intelligence
  const [companyIntel, setCompanyIntel] = useState<any>(null)
  const [loadingCompanyIntel, setLoadingCompanyIntel] = useState(false)
  const [showCompanyIntel, setShowCompanyIntel] = useState(false)
  const [scoringContacts, setScoringContacts] = useState(false)

  useEffect(() => {
    if (id) {
      fetchJob()
      fetchResumes()
      fetchCompanyIntelligence()
    }
  }, [id])

  const fetchCompanyIntelligence = async () => {
    try {
      setLoadingCompanyIntel(true)
      const data = await companyIntelligenceApi.getJobCompanyIntelligence(parseInt(id!))
      setCompanyIntel(data)
    } catch (err) {
      // Company intelligence may not exist yet - that's ok
      setCompanyIntel(null)
    } finally {
      setLoadingCompanyIntel(false)
    }
  }

  const handleScoreContacts = async () => {
    if (!companyIntel?.company_profile?.id) {
      setError('No company profile linked to this job. Use "Link Company" first.')
      return
    }
    setScoringContacts(true)
    setError('')
    try {
      await companyIntelligenceApi.scoreContactsForJob(parseInt(id!), companyIntel.company_profile.id)
      setSuccess('Contact relevance scoring completed')
      fetchCompanyIntelligence()
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Failed to score contacts')
    } finally {
      setScoringContacts(false)
    }
  }

  const handleAutoLinkCompany = async () => {
    setError('')
    try {
      await companyIntelligenceApi.autoLinkJobToCompany(parseInt(id!))
      setSuccess('Company auto-linked successfully')
      fetchCompanyIntelligence()
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Failed to auto-link company')
    }
  }

  const fetchJob = async () => {
    try {
      setLoading(true)
      const response = await jobApi.getJob(parseInt(id!))
      setJob(response.data)
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Failed to load job')
    } finally {
      setLoading(false)
    }
  }

  const fetchResumes = async () => {
    try {
      const resumes = await resumeApi.listResumes()
      setResumes(resumes)
      if (resumes.length > 0) {
        setSelectedResumeId(resumes[0].id)
      }
    } catch (err) {
      // Ignore - resumes optional
    }
  }

  const handleAnalyze = async () => {
    setAnalyzing(true)
    setError('')
    try {
      const response = await jobApi.analyzeJob(parseInt(id!))
      setJob(prev => prev ? { ...prev, jd_analysis: response.data } : null)
      setShowAnalysis(true)
      setSuccess('Job analysis complete')
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Failed to analyze job')
    } finally {
      setAnalyzing(false)
    }
  }

  const handleMatch = async () => {
    if (!selectedResumeId) return
    setMatching(true)
    setError('')
    try {
      const response = await jobApi.matchJob(parseInt(id!), selectedResumeId)
      setMatch(response.data)
      setSuccess('Match analysis complete')
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Failed to match job')
    } finally {
      setMatching(false)
    }
  }

  const handleApply = async () => {
    setApplying(true)
    setError('')
    try {
      await applicationApi.createApplication(parseInt(id!), { status: 'interested' })
      setSuccess('Application created! View it in Applications.')
      setTimeout(() => navigate('/applications'), 1500)
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Failed to create application')
    } finally {
      setApplying(false)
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

  const getVerdictColor = (verdict: string) => {
    switch (verdict) {
      case 'strong_match': return 'bg-green-100 text-green-700'
      case 'good_match': return 'bg-blue-100 text-blue-700'
      case 'partial_match': return 'bg-yellow-100 text-yellow-700'
      case 'weak_match': return 'bg-orange-100 text-orange-700'
      case 'no_match': return 'bg-red-100 text-red-700'
      default: return 'bg-gray-100 text-gray-700'
    }
  }

  if (loading) {
    return (
      <div className="flex items-center justify-center h-64">
        <div className="animate-spin rounded-full h-12 w-12 border-4 border-primary-500 border-t-transparent" />
      </div>
    )
  }

  if (!job) {
    return (
      <div className="text-center py-12">
        <Briefcase className="w-12 h-12 mx-auto text-gray-300 mb-3" />
        <p className="text-gray-500">Job not found</p>
      </div>
    )
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex items-center gap-4">
        <button onClick={() => navigate(-1)} className="p-2 rounded-lg text-gray-500 hover:bg-gray-100">
          <ArrowLeft className="w-5 h-5" />
        </button>
        <div>
          <h1 className="text-2xl font-bold text-gray-900">{job.title}</h1>
          <p className="text-gray-600">{job.company}</p>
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

      <div className="grid lg:grid-cols-3 gap-6">
        {/* Main Content */}
        <div className="lg:col-span-2 space-y-6">
          {/* Job Meta */}
          <div className="card">
            <div className="card-body">
              <div className="flex flex-wrap items-center gap-4 mb-4">
                <span className={clsx('badge-secondary', job.remote && 'bg-green-100 text-green-700')}>
                  {job.remote ? <Globe className="w-3 h-3 mr-1" /> : <MapPin className="w-3 h-3 mr-1" />}
                  {job.remote ? 'Remote' : (job.location || 'Not specified')}
                </span>
                {job.salary_min || job.salary_max ? (
                  <span className="badge-secondary">
                    <DollarSign className="w-3 h-3 mr-1" />
                    {formatSalary(job)}
                  </span>
                ) : null}
                {job.posted_at && (
                  <span className="badge-outline">
                    <Calendar className="w-3 h-3 mr-1" />
                    Posted {formatDate(job.posted_at)}
                  </span>
                )}
                {job.source && (
                  <span className="badge-outline">
                    <Briefcase className="w-3 h-3 mr-1" />
                    {job.source}
                  </span>
                )}
              </div>

              {job.description && (
                <div className="prose prose-gray max-w-none">
                  <h3 className="text-lg font-semibold text-gray-900 mb-2">Description</h3>
                  <div className="whitespace-pre-wrap text-gray-700">{job.description}</div>
                </div>
              )}
            </div>
          </div>

          {/* JD Analysis */}
          <div className="card">
            <div className="card-body">
              <div className="flex items-center justify-between mb-4">
                <h2 className="text-lg font-semibold text-gray-900 flex items-center gap-2">
                  <Bot className="w-5 h-5" />
                  Job Analysis
                </h2>
                {!job.jd_analysis ? (
                  <button
                    onClick={handleAnalyze}
                    disabled={analyzing}
                    className="btn-primary"
                  >
                    {analyzing ? (
                      <>
                        <Loader2 className="animate-spin w-4 h-4 mr-2" />
                        Analyzing...
                      </>
                    ) : (
                      <>
                        <Sparkles className="w-4 h-4 mr-2" />
                        Analyze with AI
                      </>
                    )}
                  </button>
                ) : (
                  <button
                    onClick={() => setShowAnalysis(!showAnalysis)}
                    className="btn-secondary"
                  >
                    {showAnalysis ? <ChevronUp className="w-4 h-4" /> : <ChevronDown className="w-4 h-4" />}
                  </button>
                )}
              </div>

              {job.jd_analysis && showAnalysis && (
                <div className="space-y-4">
                  {job.jd_analysis.job_skills && job.jd_analysis.job_skills.length > 0 && (
                    <div>
                      <h4 className="font-medium text-gray-900 mb-2">Required Skills</h4>
                      <div className="flex flex-wrap gap-2">
                        {job.jd_analysis.job_skills.map((skill) => (
                          <span key={skill} className="badge-primary">{skill}</span>
                        ))}
                      </div>
                    </div>
                  )}

                  {job.jd_analysis.preferred_skills && job.jd_analysis.preferred_skills.length > 0 && (
                    <div>
                      <h4 className="font-medium text-gray-900 mb-2">Preferred Skills</h4>
                      <div className="flex flex-wrap gap-2">
                        {job.jd_analysis.preferred_skills.map((skill) => (
                          <span key={skill} className="badge-secondary">{skill}</span>
                        ))}
                      </div>
                    </div>
                  )}

                  {job.jd_analysis.responsibilities && job.jd_analysis.responsibilities.length > 0 && (
                    <div>
                      <h4 className="font-medium text-gray-900 mb-2">Key Responsibilities</h4>
                      <ul className="list-disc list-inside space-y-1 text-gray-700">
                        {job.jd_analysis.responsibilities.map((resp, i) => (
                          <li key={i}>{resp}</li>
                        ))}
                      </ul>
                    </div>
                  )}

                  {job.jd_analysis.experience_level && (
                    <div>
                      <h4 className="font-medium text-gray-900 mb-2">Experience Level</h4>
                      <p className="text-gray-700">{job.jd_analysis.experience_level}</p>
                    </div>
                  )}

                  {job.jd_analysis.education_requirements && job.jd_analysis.education_requirements.length > 0 && (
                    <div>
                      <h4 className="font-medium text-gray-900 mb-2">Education Requirements</h4>
                      <div className="flex flex-wrap gap-2">
                        {job.jd_analysis.education_requirements.map((edu, i) => (
                          <span key={i} className="badge-outline">{edu}</span>
                        ))}
                      </div>
                    </div>
                  )}
                </div>
              )}

              {!job.jd_analysis && !analyzing && (
                <p className="text-gray-500 text-center py-4">Click "Analyze with AI" to extract skills, responsibilities, and requirements from the job description.</p>
              )}
            </div>
          </div>

          {/* Match Analysis */}
          {match && (
            <div className="card">
              <div className="card-body">
                <h2 className="text-lg font-semibold text-gray-900 mb-4 flex items-center gap-2">
                  <Target className="w-5 h-5" />
                  Match Analysis
                </h2>
                <div className="grid md:grid-cols-4 gap-4 mb-6">
                  <div className="text-center p-4 rounded-xl bg-primary-50">
                    <p className="text-4xl font-bold text-primary-600">{match.match_score}%</p>
                    <p className="text-sm text-gray-500">Match Score</p>
                  </div>
                  <div className="text-center p-4 rounded-xl bg-gray-50">
                    <span className={clsx('px-3 py-1 rounded-full text-sm font-medium', getVerdictColor(match.verdict))}>
                      {match.verdict.replace('_', ' ')}
                    </span>
                    <p className="text-sm text-gray-500 mt-1">Verdict</p>
                  </div>
                  <div className="text-center p-4 rounded-xl bg-gray-50">
                    <p className="text-2xl font-bold text-gray-900">{match.skill_match.matched.length}</p>
                    <p className="text-sm text-gray-500">Skills Matched</p>
                  </div>
                  <div className="text-center p-4 rounded-xl bg-gray-50">
                    <p className="text-2xl font-bold text-gray-900">{match.skill_match.missing.length}</p>
                    <p className="text-sm text-gray-500">Skills Missing</p>
                  </div>
                </div>

                {match.skill_match.missing.length > 0 && (
                  <div className="mb-4">
                    <h4 className="font-medium text-gray-900 mb-2">Missing Skills</h4>
                    <div className="flex flex-wrap gap-2">
                      {match.skill_match.missing.map((skill) => (
                        <span key={skill} className="badge-outline border-red-200 text-red-700">{skill}</span>
                      ))}
                    </div>
                  </div>
                )}

                {match.experience_match && (
                  <div>
                    <h4 className="font-medium text-gray-900 mb-2">Experience Match</h4>
                    <p className="text-gray-700">{match.experience_match}</p>
                  </div>
                )}
              </div>
            </div>
          )}

          {/* Company Intelligence */}
          <div className="card">
            <div className="card-header flex items-center justify-between">
              <h2 className="text-lg font-semibold text-gray-900 flex items-center gap-2">
                <Zap className="w-5 h-5" />
                Company Intelligence
              </h2>
              <button
                onClick={() => setShowCompanyIntel(!showCompanyIntel)}
                className="btn-secondary text-sm"
              >
                {showCompanyIntel ? <ChevronUp className="w-4 h-4" /> : <ChevronDown className="w-4 h-4" />}
              </button>
            </div>
            {showCompanyIntel && (
              <div className="card-body">
                {loadingCompanyIntel ? (
                  <div className="flex items-center justify-center py-8">
                    <div className="animate-spin rounded-full h-8 w-8 border-4 border-primary-500 border-t-transparent" />
                  </div>
                ) : companyIntel ? (
                  <div className="space-y-6">
                    {/* Company Profile */}
                    {companyIntel.company_profile && (
                      <div className="p-4 bg-gray-50 rounded-lg">
                        <div className="flex items-center gap-3 mb-3">
                          <div className="w-10 h-10 rounded-lg bg-primary-100 flex items-center justify-center">
                            <Building2 className="w-5 h-5 text-primary-600" />
                          </div>
                          <div>
                            <h3 className="font-semibold text-gray-900">{companyIntel.company_profile.name}</h3>
                            <p className="text-sm text-gray-500">{companyIntel.company_profile.industry || 'Unknown industry'} • {companyIntel.company_profile.company_size || 'Unknown size'}</p>
                          </div>
                        </div>
                        <div className="flex flex-wrap gap-4 text-sm text-gray-600">
                          {companyIntel.company_profile.official_website && (
                            <a href={companyIntel.company_profile.official_website} target="_blank" rel="noopener noreferrer" className="flex items-center gap-1 hover:text-primary-600">
                              <Globe className="w-4 h-4" />
                              Website
                            </a>
                          )}
                          {companyIntel.company_profile.linkedin_url && (
                            <a href={companyIntel.company_profile.linkedin_url} target="_blank" rel="noopener noreferrer" className="flex items-center gap-1 hover:text-primary-600">
                              <LinkIcon className="w-4 h-4" />
                              LinkedIn
                            </a>
                          )}
                          <span className="flex items-center gap-1">
                            <Zap className="w-4 h-4" />
                            Research: {companyIntel.company_profile.research_status}
                          </span>
                        </div>
                      </div>
                    )}

                    {/* Contacts */}
                    {companyIntel.contacts && companyIntel.contacts.length > 0 && (
                      <div>
                        <h4 className="font-medium text-gray-900 mb-3 flex items-center gap-2">
                          <Users className="w-5 h-5" />
                          Discovered Contacts ({companyIntel.contacts.length})
                        </h4>
                        <div className="grid gap-2 sm:grid-cols-2">
                          {companyIntel.contacts.map((contact: any) => (
                            <Link
                              key={contact.id}
                              to={`/company-intelligence/contacts/${contact.id}`}
                              className="p-3 border border-gray-200 rounded-lg hover:bg-gray-50 hover:border-gray-300 transition-colors"
                            >
                              <div className="flex items-center gap-3">
                                <div className="w-8 h-8 rounded-lg bg-primary-100 flex items-center justify-center">
                                  <Users className="w-4 h-4 text-primary-600" />
                                </div>
                                <div className="flex-1 min-w-0">
                                  <p className="font-medium text-gray-900 truncate">{contact.full_name}</p>
                                  <p className="text-sm text-gray-500 truncate">{contact.job_title}</p>
                                </div>
                                <div className="flex items-center gap-2">
                                  {contact.professional_email && (
                                    <span className="flex items-center gap-1 text-xs text-gray-500">
                                      <Mail className="w-3 h-3" />
                                      {contact.professional_email}
                                    </span>
                                  )}
                                  <span className={clsx('px-2 py-0.5 rounded-full text-xs font-medium',
                                    contact.email_verification_status === 'source_verified' || contact.email_verification_status === 'delivery_confirmed' ? 'bg-green-100 text-green-800' :
                                    contact.email_verification_status === 'domain_checked' ? 'bg-blue-100 text-blue-800' :
                                    contact.email_verification_status === 'format_valid' ? 'bg-gray-100 text-gray-800' :
                                    contact.email_verification_status === 'mailbox_unconfirmed' ? 'bg-yellow-100 text-yellow-800' :
                                    'bg-red-100 text-red-800'
                                  )}>
                                    {contact.email_verification_status.replace('_', ' ')}
                                  </span>
                                </div>
                              </div>
                            </Link>
                          ))}
                        </div>
                      </div>
                    )}

                    {/* Scored Contacts */}
                    {companyIntel.scored_contacts && companyIntel.scored_contacts.length > 0 && (
                      <div>
                        <div className="flex items-center justify-between mb-3">
                          <h4 className="font-medium text-gray-900 flex items-center gap-2">
                            <Target className="w-5 h-5" />
                            Scored Contacts for This Job
                          </h4>
                          <button
                            onClick={handleScoreContacts}
                            disabled={scoringContacts || !companyIntel.company_profile}
                            className="btn-secondary text-sm"
                          >
                            {scoringContacts ? (
                              <>
                                <Loader2 className="animate-spin w-4 h-4 mr-1" />
                                Scoring...
                              </>
                            ) : (
                              <>
                                <Zap className="w-4 h-4 mr-1" />
                                Re-score Contacts
                              </>
                            )}
                          </button>
                        </div>
                        <div className="space-y-2">
                          {companyIntel.scored_contacts.map((scored: any) => (
                            <div key={scored.id} className="p-3 border border-gray-200 rounded-lg">
                              <div className="flex items-start justify-between gap-4">
                                <div className="flex-1 min-w-0">
                                  {scored.contact && (
                                    <p className="font-medium text-gray-900">{scored.contact.full_name}</p>
                                  )}
                                  <p className="text-sm text-gray-500">{scored.contact?.job_title || 'Unknown role'}</p>
                                  <p className="text-xs text-gray-400 mt-1">{scored.relevance_reason || 'No reason provided'}</p>
                                </div>
                                <div className="text-right flex-shrink-0">
                                  <p className="text-2xl font-bold text-primary-600">{scored.relevance_score}%</p>
                                  <p className="text-xs text-gray-500">Relevance</p>
                                  {scored.is_primary_contact && (
                                    <span className="px-2 py-0.5 rounded-full text-xs font-medium bg-primary-100 text-primary-700">Primary</span>
                                  )}
                                </div>
                              </div>
                            </div>
                          ))}
                        </div>
                      </div>
                    )}

                    {/* Templates */}
                    {companyIntel.templates && companyIntel.templates.length > 0 && (
                      <div>
                        <h4 className="font-medium text-gray-900 mb-3 flex items-center gap-2">
                          <Send className="w-5 h-5" />
                          Available Outreach Templates
                        </h4>
                        <div className="flex flex-wrap gap-2">
                          {companyIntel.templates.map((template: any) => (
                            <Link
                              key={template.template_type}
                              to={`/company-intelligence/outreach?template=${template.template_type}&job_id=${id}`}
                              className="px-3 py-1.5 bg-primary-50 text-primary-700 rounded-full text-sm hover:bg-primary-100 transition-colors"
                            >
                              {template.name}
                            </Link>
                          ))}
                        </div>
                      </div>
                    )}

                    {!companyIntel.company_profile && (
                      <div className="text-center py-8">
                        <Building2 className="w-12 h-12 mx-auto text-gray-300 mb-3" />
                        <p className="text-gray-500 mb-4">No company profile linked to this job yet.</p>
                        <button
                          onClick={handleAutoLinkCompany}
                          className="btn-primary"
                        >
                          <Zap className="w-4 h-4 mr-2" />
                          Auto-Link Company
                        </button>
                        <p className="text-xs text-gray-500 mt-2">Or go to <Link to="/company-intelligence/companies" className="text-primary-600 hover:underline">Companies</Link> to create a profile first.</p>
                      </div>
                    )}
                  </div>
                ) : (
                  <div className="text-center py-8">
                    <Zap className="w-12 h-12 mx-auto text-gray-300 mb-3" />
                    <p className="text-gray-500 mb-4">No company intelligence data available for this job.</p>
                    <button
                      onClick={handleAutoLinkCompany}
                      className="btn-primary"
                    >
                      <Zap className="w-4 h-4 mr-2" />
                      Auto-Link Company
                    </button>
                    <p className="text-xs text-gray-500 mt-2">This will attempt to match the job's company to an existing profile or create a new one.</p>
                  </div>
                )}
              </div>
            )}
          </div>
        </div>

        {/* Sidebar Actions */}
        <div className="space-y-4">
          {/* Quick Apply */}
          <div className="card">
            <div className="card-body">
              <h3 className="font-semibold text-gray-900 mb-4">Apply to this Job</h3>

              {resumes.length === 0 ? (
                <div className="text-center py-4">
                  <FileText className="w-12 h-12 mx-auto text-gray-300 mb-3" />
                  <p className="text-gray-500 mb-4">Upload a resume first to apply</p>
                  <a href="/resumes" className="btn-primary">
                    <Upload className="w-4 h-4 mr-2" />
                    Upload Resume
                  </a>
                </div>
              ) : (
                <div className="space-y-4">
                  <div>
                    <label className="label">Select Resume</label>
                    <select
                      value={selectedResumeId || ''}
                      onChange={e => setSelectedResumeId(parseInt(e.target.value) || null)}
                      className="input"
                    >
                      {resumes.map((r) => (
                        <option key={r.id} value={r.id}>{r.title} {r.skills && `(${r.skills.length} skills)`}</option>
                      ))}
                    </select>
                  </div>

                  <label className="flex items-center gap-2">
                    <input
                      type="checkbox"
                      checked={useLlm}
                      onChange={e => setUseLlm(e.target.checked)}
                      className="w-4 h-4 text-primary-600 border-gray-300 rounded focus:ring-primary-500"
                    />
                    <span className="text-sm text-gray-700">Use AI for matching (uncheck for deterministic)</span>
                  </label>

                  {!match && (
                    <button
                      onClick={handleMatch}
                      disabled={matching || !selectedResumeId}
                      className="btn-secondary w-full"
                    >
                      {matching ? (
                        <>
                          <Loader2 className="animate-spin w-4 h-4 mr-2" />
                          Matching...
                        </>
                      ) : (
                        <>
                          <Target className="w-4 h-4 mr-2" />
                          Analyze Match
                        </>
                      )}
                    </button>
                  )}

                  <button
                    onClick={handleApply}
                    disabled={applying}
                    className="btn-primary w-full"
                  >
                    {applying ? (
                      <>
                        <Loader2 className="animate-spin w-4 h-4 mr-2" />
                        Applying...
                      </>
                    ) : (
                      <>
                        <Sparkles className="w-4 h-4 mr-2" />
                        Apply Now
                      </>
                    )}
                  </button>

                  {job.url && (
                    <a
                      href={job.url}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="btn-outline w-full"
                    >
                      <Globe className="w-4 h-4 mr-2" />
                      View Original Posting
                    </a>
                  )}
                </div>
              )}
            </div>
          </div>

          {/* Quick Stats */}
          <div className="card">
            <div className="card-body">
              <h3 className="font-semibold text-gray-900 mb-4">Quick Stats</h3>
              <div className="space-y-3">
                <div className="flex items-center justify-between text-sm">
                  <span className="text-gray-500">Match Score</span>
                  <span className="font-semibold text-gray-900">{match?.match_score ?? '—'}</span>
                </div>
                <div className="flex items-center justify-between text-sm">
                  <span className="text-gray-500">Skills Matched</span>
                  <span className="font-semibold text-gray-900">{match?.skill_match.matched.length ?? 0}</span>
                </div>
                <div className="flex items-center justify-between text-sm">
                  <span className="text-gray-500">Skills Missing</span>
                  <span className="font-semibold text-gray-900">{match?.skill_match.missing.length ?? 0}</span>
                </div>
                <div className="flex items-center justify-between text-sm">
                  <span className="text-gray-500">Verdict</span>
                  <span className={clsx('font-semibold', match ? getVerdictColor(match.verdict) : 'text-gray-900')}>
                    {match?.verdict?.replace('_', ' ') ?? '—'}
                  </span>
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  )
}
import { useEffect, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { companyIntelligenceApi } from '../services/api'
import {
  Send,
  Loader2,
  AlertCircle,
  CheckCircle,
  Mail,
  FileText,
  Trash2,
  Copy,
  Zap,
  X,
  ChevronDown,
  ChevronUp,
  RefreshCw,
  Download,
} from 'lucide-react'
import { clsx } from 'clsx'
import type {
  OutreachTemplateType,
  OutreachTemplateInfo,
  OutreachEmailDraftOut,
  JobOut,
  CompanyContactOut,
  ResumeOut,
} from '../types/companyIntelligence'

interface OutreachDraft extends OutreachEmailDraftOut {}

interface OutreachGenerationRequest {
  template_type: OutreachTemplateType
  job_id: number
  resume_id?: number
  company_contact_id?: number
  custom_context?: Record<string, any>
  use_llm?: boolean
}

interface Job extends JobOut {}

interface Contact extends CompanyContactOut {}

interface Resume extends ResumeOut {}

interface Contact {
  id: number
  full_name: string
  job_title: string
  professional_email?: string
  company?: { name: string }
}

interface Resume {
  id: number
  title: string
  parsed_skills?: string[]
}

export default function Outreach() {
  const [searchParams, setSearchParams] = useSearchParams()
  const [templates, setTemplates] = useState<OutreachTemplateInfo[]>([])
  const [drafts, setDrafts] = useState<OutreachDraft[]>([])
  const [jobs, setJobs] = useState<Job[]>([])
  const [contacts, setContacts] = useState<Contact[]>([])
  const [resumes, setResumes] = useState<Resume[]>([])

  const [loading, setLoading] = useState(true)
  const [generating, setGenerating] = useState(false)
  const [saving, setSaving] = useState(false)
  const [deletingId, setDeletingId] = useState<number | null>(null)
  const [error, setError] = useState('')
  const [success, setSuccess] = useState('')

  const [selectedTemplate, setSelectedTemplate] = useState<OutreachTemplateType | ''>(searchParams.get('template') as OutreachTemplateType | '' || '')
  const [selectedJobId, setSelectedJobId] = useState(searchParams.get('job_id') ? parseInt(searchParams.get('job_id')!) : null)
  const [selectedContactId, setSelectedContactId] = useState(searchParams.get('contact_id') ? parseInt(searchParams.get('contact_id')!) : null)
  const [selectedResumeId, setSelectedResumeId] = useState<number | null>(null)
  const [useLlm, setUseLlm] = useState(true)
  const [customContext, setCustomContext] = useState('{}')

  const [showGenerated, setShowGenerated] = useState(false)
  const [generatedSubject, setGeneratedSubject] = useState('')
  const [generatedBody, setGeneratedBody] = useState('')
  const [generationSource, setGenerationSource] = useState('')
  const [generationDetail, setGenerationDetail] = useState('')

  const [expandedDraftId, setExpandedDraftId] = useState<number | null>(null)

  useEffect(() => {
    loadInitialData()
  }, [])

  useEffect(() => {
    if (searchParams.get('template')) {
      setSelectedTemplate(searchParams.get('template')! as OutreachTemplateType)
    }
    if (searchParams.get('job_id')) {
      setSelectedJobId(parseInt(searchParams.get('job_id')!))
    }
    if (searchParams.get('contact_id')) {
      setSelectedContactId(parseInt(searchParams.get('contact_id')!))
    }
  }, [searchParams])

  const loadInitialData = async () => {
    try {
      setLoading(true)
      const [templatesData, jobsData, contactsData, resumesData] = await Promise.all([
        companyIntelligenceApi.getTemplates(),
        companyIntelligenceApi.listJobs().catch(() => []),
        companyIntelligenceApi.listContacts(0).catch(() => []),
        companyIntelligenceApi.listResumes().catch(() => []),
      ])
      setTemplates(templatesData)
      setJobs(jobsData)
      setContacts(contactsData)
      setResumes(resumesData)
      loadDrafts()
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Failed to load data')
    } finally {
      setLoading(false)
    }
  }

  const loadDrafts = async () => {
    try {
      const data = await companyIntelligenceApi.listDrafts()
      setDrafts(data)
    } catch (err) {
      // Ignore draft loading errors
    }
  }

  const handleGenerate = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!selectedTemplate || !selectedJobId) {
      setError('Please select a template and job')
      return
    }

    setGenerating(true)
    setError('')
    try {
      let customContextObj: Record<string, any> = {}
      try {
        customContextObj = JSON.parse(customContext)
      } catch {
        customContextObj = {}
      }

      const request: OutreachGenerationRequest = {
        template_type: selectedTemplate,
        job_id: selectedJobId,
        resume_id: selectedResumeId || undefined,
        company_contact_id: selectedContactId || undefined,
        custom_context: customContextObj,
        use_llm: useLlm,
      }

      const response = await companyIntelligenceApi.generateOutreach(request)
      setGeneratedSubject(response.subject)
      setGeneratedBody(response.body)
      setGenerationSource(response.source)
      setGenerationDetail(response.detail)
      setShowGenerated(true)
      setSuccess('Email generated successfully')
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Failed to generate email')
    } finally {
      setGenerating(false)
    }
  }

  const handleSaveDraft = async () => {
    if (!generatedSubject || !generatedBody || !selectedTemplate) return

    setSaving(true)
    try {
      await companyIntelligenceApi.saveDraft({
        template_type: selectedTemplate,
        subject: generatedSubject,
        body: generatedBody,
        job_id: selectedJobId || undefined,
        company_contact_id: selectedContactId || undefined,
        resume_id: selectedResumeId || undefined,
        context_snapshot: {
          template_type: selectedTemplate,
          generation_source: generationSource,
          generation_detail: generationDetail,
          custom_context: customContext,
        },
      })
      setSuccess('Draft saved successfully')
      loadDrafts()
      setShowGenerated(false)
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Failed to save draft')
    } finally {
      setSaving(false)
    }
  }

  const handleDeleteDraft = async (draftId: number) => {
    if (!confirm('Delete this draft?')) return
    setDeletingId(draftId)
    try {
      await companyIntelligenceApi.deleteDraft(draftId)
      setSuccess('Draft deleted')
      loadDrafts()
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Failed to delete draft')
    } finally {
      setDeletingId(null)
    }
  }

  const copyToClipboard = (text: string, label: string) => {
    navigator.clipboard.writeText(text)
    setSuccess(`${label} copied to clipboard`)
    setTimeout(() => setSuccess(''), 2000)
  }

  const getTemplateInfo = (templateType: string) => {
    return templates.find(t => t.template_type === templateType)
  }

  const getStatusColor = (status: string) => {
    switch (status) {
      case 'sent': return 'bg-green-100 text-green-800'
      case 'archived': return 'bg-gray-100 text-gray-800'
      default: return 'bg-blue-100 text-blue-800'
    }
  }

  const templateIcons: Record<string, React.ReactNode> = {
    application_intro: <FileText className="w-5 h-5" />,
    resume_share: <FileText className="w-5 h-5" />,
    follow_up: <RefreshCw className="w-5 h-5" />,
    connection_request: <Mail className="w-5 h-5" />,
    interview_followup: <CheckCircle className="w-5 h-5" />,
    referral_request: <Send className="w-5 h-5" />,
    hiring_manager_intro: <Mail className="w-5 h-5" />,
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
          <h1 className="text-2xl font-bold text-gray-900">Outreach Generator</h1>
          <p className="text-gray-600 mt-1">Generate personalized outreach emails using 7 proven templates</p>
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
        {/* Left: Generator Form */}
        <div className="lg:col-span-2 space-y-6">
          {/* Template Selection */}
          <div className="card">
            <div className="card-header">
              <h2 className="text-lg font-semibold text-gray-900 flex items-center gap-2">
                <Send className="w-5 h-5" />
                Select Template
              </h2>
            </div>
            <div className="card-body">
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                {templates.map(template => (
                  <button
                    key={template.template_type}
                    onClick={() => {
                      setSelectedTemplate(template.template_type)
                      setShowGenerated(false)
                      setSearchParams({ ...Object.fromEntries(searchParams), template: template.template_type })
                    }}
                    className={clsx(
                      'p-4 rounded-lg border-2 text-left transition-all',
                      selectedTemplate === template.template_type
                        ? 'border-primary-500 bg-primary-50'
                        : 'border-gray-200 hover:border-gray-300 hover:bg-gray-50'
                    )}
                  >
                    <div className="flex items-center gap-3 mb-2">
                      <div className="w-10 h-10 rounded-lg bg-primary-100 flex items-center justify-center text-primary-600">
                        {templateIcons[template.template_type] || <Send className="w-5 h-5" />}
                      </div>
                      <div>
                        <h4 className="font-medium text-gray-900">{template.name}</h4>
                        <p className="text-xs text-gray-500 capitalize">{template.template_type.replace('_', ' ')}</p>
                      </div>
                    </div>
                    <p className="text-sm text-gray-600">{template.description}</p>
                    <p className="text-xs text-gray-400 mt-1">Use case: {template.use_case}</p>
                  </button>
                ))}
              </div>
            </div>
          </div>

          {/* Context Selection */}
          <div className="card">
            <div className="card-header">
              <h2 className="text-lg font-semibold text-gray-900 flex items-center gap-2">
                <FileText className="w-5 h-5" />
                Context (Required)
              </h2>
            </div>
            <div className="card-body space-y-4">
              <div>
                <label className="label">Job *</label>
                <select
                  value={selectedJobId || ''}
                  onChange={e => {
                    const val = e.target.value ? parseInt(e.target.value) : null
                    setSelectedJobId(val)
                    setSearchParams({ ...Object.fromEntries(searchParams), job_id: val ? String(val) : '' })
                  }}
                  className="input"
                  required
                >
                  <option value="">Select a job...</option>
                  {jobs.map(job => (
                    <option key={job.id} value={job.id}>{job.title} @ {job.company}</option>
                  ))}
                </select>
              </div>

              <div>
                <label className="label">Contact (Optional)</label>
                <select
                  value={selectedContactId || ''}
                  onChange={e => {
                    const val = e.target.value ? parseInt(e.target.value) : null
                    setSelectedContactId(val)
                    setSearchParams({ ...Object.fromEntries(searchParams), contact_id: val ? String(val) : '' })
                  }}
                  className="input"
                >
                  <option value="">No specific contact</option>
                  {contacts.map(contact => (
                    <option key={contact.id} value={contact.id}>
                      {contact.full_name} - {contact.job_title} {contact.company ? `@ ${contact.company.name}` : ''}
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label className="label">Resume (Optional)</label>
                <select
                  value={selectedResumeId || ''}
                  onChange={e => setSelectedResumeId(e.target.value ? parseInt(e.target.value) : null)}
                  className="input"
                >
                  <option value="">No resume attached</option>
                  {resumes.map(resume => (
                    <option key={resume.id} value={resume.id}>{resume.title} {resume.parsed_skills ? `(${resume.parsed_skills.length} skills)` : ''}</option>
                  ))}
                </select>
              </div>

              <div>
                <label className="flex items-center gap-2 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={useLlm}
                    onChange={e => setUseLlm(e.target.checked)}
                    className="w-4 h-4 text-primary-600 border-gray-300 rounded focus:ring-primary-500"
                  />
                  <span className="text-sm text-gray-700">Use AI for generation (uncheck for deterministic fallback)</span>
                </label>
              </div>

              <div>
                <label className="label">Custom Context (JSON, Optional)</label>
                <textarea
                  value={customContext}
                  onChange={e => setCustomContext(e.target.value)}
                  rows={4}
                  className="input font-mono text-sm"
                  placeholder='{"hiring_manager_name": "John", "specific_project": "API redesign"}'
                />
                <p className="text-xs text-gray-500 mt-1">Additional context to personalize the email</p>
              </div>
            </div>
          </div>

          {/* Generate Button */}
          <div className="card">
            <div className="card-body">
              <button
                onClick={handleGenerate}
                disabled={generating || !selectedTemplate || !selectedJobId}
                className="btn-primary w-full py-3 text-lg"
              >
                {generating ? (
                  <>
                    <Loader2 className="animate-spin w-5 h-5 mr-2" />
                    Generating...
                  </>
                ) : (
                  <>
                    <Zap className="w-5 h-5 mr-2" />
                    Generate Outreach Email
                  </>
                )}
              </button>
            </div>
          </div>

          {/* Generated Email Preview */}
          {showGenerated && (
            <div className="card border-2 border-primary-200 bg-primary-50">
              <div className="card-header flex items-center justify-between">
                <h2 className="text-lg font-semibold text-gray-900 flex items-center gap-2">
                  <CheckCircle className="w-5 h-5 text-green-600" />
                  Generated Email
                </h2>
                <span className={clsx('px-2 py-1 rounded-full text-xs font-medium', generationSource === 'llm' ? 'bg-purple-100 text-purple-800' : 'bg-gray-100 text-gray-800')}>
                  {generationSource === 'llm' ? 'AI Generated' : 'Deterministic Fallback'}
                </span>
              </div>
              <div className="card-body space-y-4">
                <div>
                  <label className="label">Subject</label>
                  <div className="flex gap-2">
                    <input
                      type="text"
                      value={generatedSubject}
                      onChange={e => setGeneratedSubject(e.target.value)}
                      className="input flex-1"
                    />
                    <button
                      onClick={() => copyToClipboard(generatedSubject, 'Subject')}
                      className="btn-secondary"
                      title="Copy subject"
                    >
                      <Copy className="w-4 h-4" />
                    </button>
                  </div>
                </div>

                <div>
                  <label className="label">Body</label>
                  <div className="flex gap-2 mb-2">
                    <textarea
                      value={generatedBody}
                      onChange={e => setGeneratedBody(e.target.value)}
                      rows={12}
                      className="input font-mono text-sm flex-1"
                    />
                    <div className="flex flex-col gap-1">
                      <button
                        onClick={() => copyToClipboard(generatedBody, 'Body')}
                        className="btn-secondary"
                        title="Copy body"
                      >
                        <Copy className="w-4 h-4" />
                      </button>
                      <button
                        onClick={() => {
                          const blob = new Blob([generatedBody], { type: 'text/plain' })
                          const url = URL.createObjectURL(blob)
                          const a = document.createElement('a')
                          a.href = url
                          a.download = `outreach-${Date.now()}.txt`
                          a.click()
                          URL.revokeObjectURL(url)
                        }}
                        className="btn-secondary"
                        title="Download"
                      >
                        <Download className="w-4 h-4" />
                      </button>
                    </div>
                  </div>
                </div>

                <div className="flex gap-3 pt-4 border-t border-gray-200">
                  <button onClick={handleSaveDraft} disabled={saving} className="btn-primary flex-1">
                    {saving ? (
                      <>
                        <Loader2 className="animate-spin w-4 h-4 mr-2" />
                        Saving...
                      </>
                    ) : (
                      <>
                        <FileText className="w-4 h-4 mr-2" />
                        Save as Draft
                      </>
                    )}
                  </button>
                  <button
                    onClick={() => setShowGenerated(false)}
                    className="btn-secondary"
                  >
                    <X className="w-4 h-4 mr-2" />
                    Discard
                  </button>
                </div>

                {generationDetail && (
                  <details className="text-sm text-gray-500">
                    <summary className="cursor-pointer">Generation Details</summary>
                    <pre className="mt-2 p-3 bg-gray-100 rounded overflow-auto max-h-32">{generationDetail}</pre>
                  </details>
                )}
              </div>
            </div>
          )}
        </div>

        {/* Right: Saved Drafts */}
        <div className="space-y-6">
          <div className="card">
            <div className="card-header flex items-center justify-between">
              <h2 className="text-lg font-semibold text-gray-900 flex items-center gap-2">
                <FileText className="w-5 h-5" />
                Saved Drafts
              </h2>
              <span className="text-sm text-gray-500">{drafts.length} drafts</span>
            </div>
            <div className="card-body p-0">
              {drafts.length === 0 ? (
                <div className="p-8 text-center text-gray-500">
                  <FileText className="w-12 h-12 mx-auto text-gray-300 mb-3" />
                  <p>No drafts yet. Generate and save an email to see it here.</p>
                </div>
              ) : (
                <div className="divide-y divide-gray-100">
                  {drafts.map(draft => (
                    <div
                      key={draft.id}
                      className={clsx('p-4 hover:bg-gray-50 transition-colors', expandedDraftId === draft.id && 'bg-primary-50')}
                    >
                      <div className="flex items-start justify-between gap-4">
                        <div className="flex-1 min-w-0">
                          <div className="flex items-center gap-2 mb-1">
                            <h4 className="font-medium text-gray-900 truncate">{draft.subject}</h4>
                            <span className={clsx('px-2 py-0.5 rounded-full text-xs font-medium', getStatusColor(draft.status))}>
                              {draft.status}
                            </span>
                          </div>
                          <p className="text-sm text-gray-500 truncate">{draft.body.substring(0, 100)}...</p>
                          <div className="flex flex-wrap gap-2 mt-2 text-xs text-gray-400">
                            {draft.job && (
                              <span className="flex items-center gap-1">
                                <FileText className="w-3 h-3" />
                                {draft.job.title} @ {draft.job.company}
                              </span>
                            )}
                            {draft.contact && (
                              <span className="flex items-center gap-1">
                                <Mail className="w-3 h-3" />
                                {draft.contact.full_name} ({draft.contact.job_title})
                              </span>
                            )}
                            {draft.resume && (
                              <span className="flex items-center gap-1">
                                <FileText className="w-3 h-3" />
                                {draft.resume.title}
                              </span>
                            )}
                            <span className="flex items-center gap-1">
                              <Mail className="w-3 h-3" />
                              {getTemplateInfo(draft.template_type)?.name || draft.template_type}
                            </span>
                          </div>
                        </div>
                        <div className="flex items-center gap-1 flex-shrink-0">
                          <button
                            onClick={() => setExpandedDraftId(expandedDraftId === draft.id ? null : draft.id)}
                            className="p-2 text-gray-400 hover:text-gray-600 rounded-lg hover:bg-gray-100"
                            title={expandedDraftId === draft.id ? 'Collapse' : 'Expand'}
                          >
                            {expandedDraftId === draft.id ? <ChevronUp className="w-4 h-4" /> : <ChevronDown className="w-4 h-4" />}
                          </button>
                          <button
                            onClick={() => copyToClipboard(draft.subject, 'Subject')}
                            className="p-2 text-gray-400 hover:text-gray-600 rounded-lg hover:bg-gray-100"
                            title="Copy subject"
                          >
                            <Copy className="w-4 h-4" />
                          </button>
                          <button
                            onClick={() => copyToClipboard(draft.body, 'Body')}
                            className="p-2 text-gray-400 hover:text-gray-600 rounded-lg hover:bg-gray-100"
                            title="Copy body"
                          >
                            <Copy className="w-4 h-4" />
                          </button>
                          <button
                            onClick={() => handleDeleteDraft(draft.id)}
                            disabled={deletingId === draft.id}
                            className="p-2 text-gray-400 hover:text-red-600 rounded-lg hover:bg-red-50"
                            title="Delete"
                          >
                            {deletingId === draft.id ? <Loader2 className="animate-spin w-4 h-4" /> : <Trash2 className="w-4 h-4" />}
                          </button>
                        </div>
                      </div>

                      {expandedDraftId === draft.id && (
                        <div className="mt-4 p-4 bg-gray-50 rounded-lg border border-gray-200 space-y-3">
                          <div>
                            <p className="text-xs font-medium text-gray-500">Subject</p>
                            <p className="font-mono text-sm text-gray-900 bg-white p-2 rounded">{draft.subject}</p>
                          </div>
                          <div>
                            <p className="text-xs font-medium text-gray-500">Body</p>
                            <pre className="font-mono text-sm text-gray-900 bg-white p-2 rounded overflow-auto max-h-64 whitespace-pre-wrap">{draft.body}</pre>
                          </div>
                          {draft.context_snapshot && (
                            <details className="text-sm text-gray-500">
                              <summary className="cursor-pointer">Context Snapshot</summary>
                              <pre className="mt-2 p-3 bg-white rounded overflow-auto max-h-32">{JSON.stringify(draft.context_snapshot, null, 2)}</pre>
                            </details>
                          )}
                          <div className="flex gap-2 pt-2">
                            <button
                              onClick={() => copyToClipboard(draft.subject, 'Subject')}
                              className="btn-secondary text-sm"
                            >
                              <Copy className="w-4 h-4 mr-1" />
                              Copy Subject
                            </button>
                            <button
                              onClick={() => copyToClipboard(draft.body, 'Body')}
                              className="btn-secondary text-sm"
                            >
                              <Copy className="w-4 h-4 mr-1" />
                              Copy Body
                            </button>
                          </div>
                        </div>
                      )}
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>

          {/* Template Reference */}
          <div className="card">
            <div className="card-header">
              <h2 className="text-lg font-semibold text-gray-900 flex items-center gap-2">
                <Send className="w-5 h-5" />
                Template Reference
              </h2>
            </div>
            <div className="card-body">
              <div className="space-y-2">
                {templates.map(template => (
                  <details key={template.template_type} className="group">
                    <summary className="flex items-center gap-3 cursor-pointer p-3 rounded-lg hover:bg-gray-50">
                      <div className="w-8 h-8 rounded-lg bg-primary-100 flex items-center justify-center text-primary-600 flex-shrink-0">
                        {templateIcons[template.template_type] || <Send className="w-4 h-4" />}
                      </div>
                      <div className="flex-1">
                        <p className="font-medium text-gray-900">{template.name}</p>
                        <p className="text-xs text-gray-500">{template.use_case}</p>
                      </div>
                      <ChevronDown className="w-4 h-4 text-gray-400 group-open:rotate-180 transition-transform" />
                    </summary>
                    <div className="mt-2 ml-11 space-y-2 text-sm text-gray-600">
                      <p>{template.description}</p>
                      <div>
                        <p className="font-medium text-gray-900">Required fields:</p>
                        <ul className="list-disc list-inside ml-4">
                          {template.required_fields.map(f => <li key={f}>{f}</li>)}
                        </ul>
                      </div>
                      {template.optional_fields.length > 0 && (
                        <div>
                          <p className="font-medium text-gray-900">Optional fields:</p>
                          <ul className="list-disc list-inside ml-4">
                            {template.optional_fields.map(f => <li key={f}>{f}</li>)}
                          </ul>
                        </div>
                      )}
                    </div>
                  </details>
                ))}
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  )
}
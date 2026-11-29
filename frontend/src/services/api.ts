import axios from 'axios'
import type { AxiosInstance, InternalAxiosRequestConfig } from 'axios'
import type {
  CompanyProfileCreate,
  CompanyProfileUpdate,
  CompanyProfileOut,
  CompanyProfileWithContacts,
  CompanyContactOut,
  CompanyContactUpdate,
  ContactResearchJobOut,
  JobCompanyRelationshipCreate,
  JobCompanyRelationshipOut,
  JobContactRelationshipOut,
  OutreachEmailDraftCreate,
  OutreachEmailDraftUpdate,
  OutreachEmailDraftOut,
  OutreachGenerationRequest,
  OutreachGenerationResponse,
  OutreachTemplateInfo,
  EmailVerificationRequest,
  EmailVerificationResult,
  CompanyResearchRequest,
  CompanyResearchResponse,
  JobCompanyIntelligence,
  BulkContactVerifyResponse,
} from '../types/companyIntelligence'

const API_BASE = import.meta.env.VITE_API_BASE || '/api/v1'

class ApiClient {
  private client: AxiosInstance
  private tokens: { access_token: string; token_type: string } | null = null

  constructor() {
    this.client = axios.create({
      baseURL: API_BASE,
      headers: { 'Content-Type': 'application/json' },
    })

    this.client.interceptors.request.use((config: InternalAxiosRequestConfig) => {
      if (this.tokens) {
        config.headers.Authorization = `${this.tokens.token_type} ${this.tokens.access_token}`
      }
      return config
    })

    this.client.interceptors.response.use(
      response => response,
      error => {
        // Only redirect on 401 if we have tokens (were previously authenticated)
        // Don't redirect on failed login attempts (which return 401 for invalid credentials)
        if (error.response?.status === 401 && this.tokens) {
          this.clearTokens()
          // Also clear persisted auth so a reload doesn't restore the stale token
          // and cause a /login -> 401 -> /login redirect loop
          localStorage.removeItem('auth_tokens')
          localStorage.removeItem('auth_user')
          window.location.href = '/login'
        }
        return Promise.reject(error)
      }
    )
  }

  setTokens(tokens: { access_token: string; token_type: string }) {
    this.tokens = tokens
  }

  clearTokens() {
    this.tokens = null
  }

  // Auth
  async login(credentials: { email: string; password: string }) {
    const form = new URLSearchParams()
    form.append('username', credentials.email)
    form.append('password', credentials.password)
    const response = await this.client.post('/auth/token', form, {
      headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
    })
    return response.data
  }

  async register(data: { email: string; password: string; full_name?: string }) {
    return this.client.post('/auth/register', data)
  }

  async getMe() {
    const response = await this.client.get('/auth/me')
    return response.data
  }

  // Profile
  async getProfile() {
    const response = await this.client.get('/profiles')
    return response.data
  }

  async updateProfile(data: any) {
    const response = await this.client.put('/profiles', data)
    return response.data
  }

  // Resumes
  async listResumes() {
    const response = await this.client.get('/resumes')
    return response.data
  }

  async uploadResume(file: File, title: string) {
    const form = new FormData()
    form.append('file', file)
    form.append('title', title)
    const response = await this.client.post('/resumes', form, {
      headers: { 'Content-Type': 'multipart/form-data' },
    })
    return response.data
  }

  async getResume(id: number) {
    const response = await this.client.get(`/resumes/${id}`)
    return response.data
  }

  async deleteResume(id: number) {
    return this.client.delete(`/resumes/${id}`)
  }

  async tailorResume(resumeId: number, jobId: number, useLlm = true) {
    const response = await this.client.post(`/resumes/${resumeId}/tailor/${jobId}`, { use_llm: useLlm })
    return response.data
  }

  async generateCoverLetter(resumeId: number, jobId: number, useLlm = true) {
    const response = await this.client.post(`/resumes/${resumeId}/cover-letter/${jobId}`, { use_llm: useLlm })
    return response.data
  }

  async listCoverLetters(jobId?: number) {
    const response = await this.client.get('/resumes/cover-letters', { params: { job_id: jobId } })
    return response.data
  }

  // Jobs
  async listJobs(params?: { q?: string; source?: string; location?: string; remote?: boolean; limit?: number; offset?: number }) {
    // Map frontend params to backend params (backend expects: search, source, limit, offset)
    const backendParams: Record<string, any> = {}
    if (params?.q) backendParams.search = params.q
    if (params?.source) backendParams.source = params.source
    if (params?.limit) backendParams.limit = params.limit
    if (params?.offset) backendParams.offset = params.offset
    const response = await this.client.get('/jobs', { params: backendParams })
    return response.data
  }

  async getJob(id: number) {
    const response = await this.client.get(`/jobs/${id}`)
    return response.data
  }

  async ingestJobs(file: File) {
    const form = new FormData()
    form.append('file', file)
    const response = await this.client.post('/jobs/ingest-file', form, {
      headers: { 'Content-Type': 'multipart/form-data' },
    })
    return response.data
  }

  // JD Analysis
  async analyzeJob(jobId: number) {
    const response = await this.client.get(`/jobs/${jobId}/jd-analysis`)
    return response.data
  }

  async matchJob(jobId: number, resumeId?: number, weights?: Record<string, number>) {
    const response = await this.client.post(`/jobs/${jobId}/match`, { resume_id: resumeId, weights })
    return response.data
  }

  // Applications
  async listApplications(params?: { status?: string; limit?: number; offset?: number }) {
    const response = await this.client.get('/applications', { params })
    return response.data
  }

  async getApplication(id: number) {
    const response = await this.client.get(`/applications/${id}`)
    return response.data
  }

  async createApplication(jobId: number, data?: { status?: string; notes?: string }) {
    const response = await this.client.post(`/applications/${jobId}`, data)
    return response.data
  }

  async updateApplication(id: number, data: { status?: string; notes?: string }) {
    const response = await this.client.patch(`/applications/${id}`, data)
    return response.data
  }

  async deleteApplication(id: number) {
    return this.client.delete(`/applications/${id}`)
  }

  async getBoard() {
    const response = await this.client.get('/applications/board')
    return response.data
  }

  async getStatuses() {
    const response = await this.client.get('/applications/statuses')
    return response.data
  }

  // Browser Automation
  async createBrowserSession(data: { application_id: number; url?: string }) {
    const response = await this.client.post('/browser/sessions', data)
    return response.data
  }

  async approveBrowserSession(sessionId: number, token: string) {
    const response = await this.client.post(`/browser/sessions/${sessionId}/approve`, { token })
    return response.data
  }

  async runBrowserSession(sessionId: number) {
    const response = await this.client.post(`/browser/sessions/${sessionId}/run`)
    return response.data
  }

  async confirmBrowserSession(sessionId: number, confirmedByHuman = true) {
    const response = await this.client.post(`/browser/sessions/${sessionId}/confirm`, { confirmed_by_human: confirmedByHuman })
    return response.data
  }

  async cancelBrowserSession(sessionId: number) {
    const response = await this.client.post(`/browser/sessions/${sessionId}/cancel`)
    return response.data
  }

  async listBrowserSessions() {
    const response = await this.client.get('/browser/sessions')
    return response.data
  }

  async getBrowserSession(sessionId: number) {
    const response = await this.client.get(`/browser/sessions/${sessionId}`)
    return response.data
  }

  async getBrowserScreenshot(sessionId: number) {
    const response = await this.client.get(`/browser/sessions/${sessionId}/screenshot`, {
      responseType: 'blob',
    })
    return response.data
  }

  // Interview
  async createInterviewSession(data: { job_id?: number; topic?: string; count?: number; use_llm?: boolean }) {
    const response = await this.client.post('/interview/sessions', data)
    return response.data
  }

  async listInterviewSessions() {
    const response = await this.client.get('/interview/sessions')
    return response.data
  }

  async getInterviewSession(sessionId: number) {
    const response = await this.client.get(`/interview/sessions/${sessionId}`)
    return response.data
  }

  async answerQuestion(sessionId: number, questionId: number, answer: string, useLlm = true) {
    const response = await this.client.post(`/interview/sessions/${sessionId}/answer/${questionId}`, {
      answer,
      use_llm: useLlm,
    })
    return response.data
  }

  async completeSession(sessionId: number, score?: number) {
    const response = await this.client.post(`/interview/sessions/${sessionId}/complete`, { score })
    return response.data
  }

  async deleteInterviewSession(sessionId: number) {
    return this.client.delete(`/interview/sessions/${sessionId}`)
  }

  // Assistant
  async askAssistant(message: string, useLlm = true) {
    const response = await this.client.post('/assistant/ask', { message, use_llm: useLlm })
    return response.data
  }

  async getAssistantHistory(limit = 50) {
    const response = await this.client.get('/assistant/history', { params: { limit } })
    return response.data
  }

  async clearAssistantHistory() {
    return this.client.delete('/assistant/history')
  }

  async getAssistantStatus() {
    const response = await this.client.get('/assistant/status')
    return response.data
  }

  // Analytics
  async getOverview() {
    const response = await this.client.get('/analytics/overview')
    return response.data
  }

  async getSkillCoverage() {
    const response = await this.client.get('/analytics/skills')
    return response.data
  }

  async getTimeline() {
    const response = await this.client.get('/analytics/timeline')
    return response.data
  }

  // AI Settings
  async getProviders() {
    const response = await this.client.get('/ai/providers')
    return response.data
  }

  async updateProvider(provider: string, data: { enabled?: boolean; api_key?: string; model?: string; base_url?: string }) {
    const response = await this.client.put(`/ai/providers/${provider}`, data)
    return response.data
  }

  async getRouting() {
    const response = await this.client.get('/ai/routing')
    return response.data
  }

  async updateRouting(routing: Record<string, string | null>) {
    // Backend expects individual routing updates (task + provider_name), not a bulk object
    // Send each routing update sequentially
    for (const [task, provider] of Object.entries(routing)) {
      await this.client.put('/ai/routing', { task, provider_name: provider })
    }
    return routing
  }

  // Company Intelligence
  async listCompanies(params?: { search?: string; limit?: number; offset?: number }) {
    const response = await this.client.get('/company-intelligence/companies', { params })
    return response.data as CompanyProfileOut[]
  }

  async createCompany(data: CompanyProfileCreate) {
    const response = await this.client.post('/company-intelligence/companies', data)
    return response.data as CompanyProfileOut
  }

  async getCompany(companyId: number) {
    const response = await this.client.get(`/company-intelligence/companies/${companyId}`)
    return response.data as CompanyProfileWithContacts
  }

  async updateCompany(companyId: number, data: CompanyProfileUpdate) {
    const response = await this.client.patch(`/company-intelligence/companies/${companyId}`, data)
    return response.data as CompanyProfileOut
  }

  async researchCompany(data: CompanyResearchRequest) {
    const response = await this.client.post('/company-intelligence/research', data)
    return response.data as CompanyResearchResponse
  }

  async listResearchJobs(params?: { limit?: number; offset?: number }) {
    const response = await this.client.get('/company-intelligence/research/jobs', { params })
    return response.data as ContactResearchJobOut[]
  }

  async getResearchJob(jobId: number) {
    const response = await this.client.get(`/company-intelligence/research/jobs/${jobId}`)
    return response.data as ContactResearchJobOut
  }

  async listContacts(companyId: number, verifiedOnly = false) {
    const response = await this.client.get(`/company-intelligence/companies/${companyId}/contacts`, {
      params: { verified_only: verifiedOnly },
    })
    return response.data as CompanyContactOut[]
  }

  async getContact(contactId: number) {
    const response = await this.client.get(`/company-intelligence/contacts/${contactId}`)
    return response.data as CompanyContactOut
  }

  async updateContact(contactId: number, data: CompanyContactUpdate) {
    const response = await this.client.patch(`/company-intelligence/contacts/${contactId}`, data)
    return response.data as CompanyContactOut
  }

  async verifyContactEmail(contactId: number) {
    const response = await this.client.post(`/company-intelligence/contacts/${contactId}/verify`)
    return response.data as CompanyContactOut
  }

  async bulkVerifyContacts(contactIds: number[]) {
    const response = await this.client.post('/company-intelligence/contacts/bulk-verify', {
      contact_ids: contactIds,
    })
    return response.data as BulkContactVerifyResponse
  }

  async discoverContacts(companyId: number, sourceUrls?: string[]) {
    const response = await this.client.post(
      `/company-intelligence/companies/${companyId}/discover-contacts`,
      { source_urls: sourceUrls },
    )
    return response.data as CompanyContactOut[]
  }

  async scoreContactsForJob(jobId: number, companyProfileId?: number) {
    const response = await this.client.post(
      `/company-intelligence/jobs/${jobId}/score-contacts`,
      null,
      { params: { company_profile_id: companyProfileId } },
    )
    return response.data as JobContactRelationshipOut[]
  }

  async getScoredContacts(jobId: number) {
    const response = await this.client.get(`/company-intelligence/jobs/${jobId}/scored-contacts`)
    return response.data as JobContactRelationshipOut[]
  }

  async linkJobToCompany(jobId: number, data: JobCompanyRelationshipCreate) {
    const response = await this.client.post(`/company-intelligence/jobs/${jobId}/link-company`, data)
    return response.data as JobCompanyRelationshipOut
  }

  async autoLinkJobToCompany(jobId: number) {
    const response = await this.client.post(`/company-intelligence/jobs/${jobId}/auto-link-company`)
    return response.data as JobCompanyRelationshipOut
  }

  async getTemplates() {
    const response = await this.client.get('/company-intelligence/outreach/templates')
    return response.data as OutreachTemplateInfo[]
  }

  async generateOutreach(data: OutreachGenerationRequest) {
    const response = await this.client.post('/company-intelligence/outreach/generate', data)
    return response.data as OutreachGenerationResponse
  }

  async saveDraft(data: OutreachEmailDraftCreate) {
    const response = await this.client.post('/company-intelligence/outreach/drafts', data)
    return response.data as OutreachEmailDraftOut
  }

  async listDrafts(params?: { job_id?: number; contact_id?: number }) {
    const response = await this.client.get('/company-intelligence/outreach/drafts', { params })
    return response.data as OutreachEmailDraftOut[]
  }

  async updateDraft(draftId: number, data: OutreachEmailDraftUpdate) {
    const response = await this.client.patch(`/company-intelligence/outreach/drafts/${draftId}`, data)
    return response.data as OutreachEmailDraftOut
  }

  async deleteDraft(draftId: number) {
    return this.client.delete(`/company-intelligence/outreach/drafts/${draftId}`)
  }

  async verifyEmail(data: EmailVerificationRequest) {
    const response = await this.client.post('/company-intelligence/verify-email', data)
    return response.data as EmailVerificationResult
  }

  async getJobCompanyIntelligence(jobId: number) {
    const response = await this.client.get(`/company-intelligence/jobs/${jobId}/company-intelligence`)
    return response.data as JobCompanyIntelligence
  }
}

export const api = new ApiClient()

// Named exports for specific APIs (used by components)
export const authApi = api
export const profileApi = api
export const resumeApi = api
export const jobApi = api
export const applicationApi = api
export const browserApi = api
export const interviewApi = api
export const assistantApi = api
export const analyticsApi = api
export const aiSettingsApi = api
export const companyIntelligenceApi = api
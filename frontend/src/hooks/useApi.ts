import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { api } from '../services/api'

// Query keys for proper cache invalidation
export const QUERY_KEYS = {
  auth: {
    me: ['auth', 'me'],
  },
  profile: {
    profile: ['profile'],
  },
  resumes: {
    all: ['resumes'],
    list: ['resumes', 'list'],
    detail: (id: number) => ['resumes', id],
  },
  jobs: {
    all: ['jobs'],
    list: (params?: any) => ['jobs', 'list', params || {}],
    detail: (id: number) => ['jobs', id],
    search: (params?: any) => ['jobs', 'search', params || {}],
  },
  applications: {
    all: ['applications'],
    list: (params?: any) => ['applications', 'list', params || {}],
    detail: (id: number) => ['applications', id],
    board: ['applications', 'board'],
  },
  interview: {
    sessions: ['interview', 'sessions'],
    session: (id: number) => ['interview', 'sessions', id],
  },
  assistant: {
    history: ['assistant', 'history'],
    status: ['assistant', 'status'],
  },
  analytics: {
    overview: ['analytics', 'overview'],
    skills: ['analytics', 'skills'],
    timeline: ['analytics', 'timeline'],
  },
  companyIntelligence: {
    companies: ['companies'],
    company: (id: number) => ['companies', id],
    contacts: (companyId: number) => ['companies', companyId, 'contacts'],
    contact: (id: number) => ['contacts', id],
    researchJobs: ['research', 'jobs'],
    outreach: {
      drafts: ['outreach', 'drafts'],
      templates: ['outreach', 'templates'],
    },
  },
}

// Auth hooks
export function useAuth() {
  const queryClient = useQueryClient()

  const loginMutation = useMutation({
    mutationFn: (credentials: { email: string; password: string }) =>
      api.login(credentials),
    onSuccess: (data) => {
      api.setTokens(data)
      queryClient.setQueryData([...QUERY_KEYS.auth.me], data.user)
    },
  })

  const registerMutation = useMutation({
    mutationFn: (data: { email: string; password: string; full_name?: string }) =>
      api.register(data),
  })

  const getMe = () => {
    return useQuery({
      queryKey: QUERY_KEYS.auth.me,
      queryFn: () => api.getMe(),
      staleTime: Infinity,
    })
  }

  const logout = () => {
    api.clearTokens()
    queryClient.clear()
  }

  return {
    login: loginMutation.mutate,
    loginAsync: loginMutation.mutateAsync,
    loginStatus: loginMutation.status,
    register: registerMutation.mutate,
    registerAsync: registerMutation.mutateAsync,
    registerStatus: registerMutation.status,
    getMe,
    logout,
    isAuthenticated: !!api['tokens'],
  }
}

// Profile hooks
export function useProfile() {
  const queryClient = useQueryClient()

  const profileQuery = useQuery({
    queryKey: QUERY_KEYS.profile.profile,
    queryFn: () => api.getProfile(),
    staleTime: 5 * 60 * 1000, // 5 minutes
  })

  const updateMutation = useMutation({
    mutationFn: ({ data }: { id: number; data: any }) => api.updateProfile(data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: QUERY_KEYS.profile.profile })
    },
  })

  return {
    profile: profileQuery.data,
    loading: profileQuery.isLoading,
    error: profileQuery.error,
    updateProfile: updateMutation.mutateAsync,
  }
}

// Resume hooks
export function useResumes() {
  const queryClient = useQueryClient()

  const resumesQuery = useQuery({
    queryKey: QUERY_KEYS.resumes.list,
    queryFn: () => api.listResumes(),
    staleTime: 5 * 60 * 1000,
  })

  const uploadMutation = useMutation({
    mutationFn: ({ file, title }: { file: File; title: string }) => api.uploadResume(file, title),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: QUERY_KEYS.resumes.list })
    },
  })

  const deleteMutation = useMutation({
    mutationFn: (id: number) => api.deleteResume(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: QUERY_KEYS.resumes.list })
    },
  })

  return {
    resumes: resumesQuery.data || [],
    loading: resumesQuery.isLoading,
    error: resumesQuery.error,
    uploadResume: uploadMutation.mutateAsync,
    deleteResume: deleteMutation.mutateAsync,
    uploadStatus: uploadMutation.status,
    deleteStatus: deleteMutation.status,
  }
}

// Job hooks with pagination
export function useJobs(params?: { q?: string; source?: string; location?: string; remote?: boolean; limit?: number; offset?: number }) {
  const queryClient = useQueryClient()

  const jobsQuery = useQuery({
    queryKey: QUERY_KEYS.jobs.list(params),
    queryFn: () => api.listJobs(params),
    staleTime: 2 * 60 * 1000, // 2 minutes
  })

  const fetchNextPage = (pageParams: { offset?: number; limit?: number }) => {
    return queryClient.fetchQuery({
      queryKey: QUERY_KEYS.jobs.list({ ...params, ...pageParams }),
      queryFn: () => api.listJobs({ ...params, ...pageParams }),
    })
  }

  return {
    jobs: jobsQuery.data || [],
    loading: jobsQuery.isLoading,
    error: jobsQuery.error,
    fetchNextPage,
    hasNextPage: jobsQuery.data && jobsQuery.data.length >= (params?.limit || 20),
  }
}

export function useJob(id: number) {
  return useQuery({
    queryKey: QUERY_KEYS.jobs.detail(id),
    queryFn: () => api.getJob(id),
    staleTime: 5 * 60 * 1000,
  })
}

// Application hooks with pagination
export function useApplications(params?: { status?: string; limit?: number; offset?: number }) {
  const queryClient = useQueryClient()

  const applicationsQuery = useQuery({
    queryKey: QUERY_KEYS.applications.list(params),
    queryFn: () => api.listApplications(params),
    staleTime: 2 * 60 * 1000,
  })

  const createMutation = useMutation({
    mutationFn: ({ jobId, data }: { jobId: number; data?: { status?: string; notes?: string } }) =>
      api.createApplication(jobId, data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: QUERY_KEYS.applications.all })
      queryClient.invalidateQueries({ queryKey: QUERY_KEYS.applications.board })
    },
  })

  const updateMutation = useMutation({
    mutationFn: ({ id, data }: { id: number; data: { status?: string; notes?: string } }) =>
      api.updateApplication(id, data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: QUERY_KEYS.applications.all })
    },
  })

  const deleteMutation = useMutation({
    mutationFn: (id: number) => api.deleteApplication(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: QUERY_KEYS.applications.all })
    },
  })

  const boardQuery = useQuery({
    queryKey: QUERY_KEYS.applications.board,
    queryFn: () => api.getBoard(),
    staleTime: 5 * 60 * 1000,
  })

  return {
    applications: applicationsQuery.data || [],
    board: boardQuery.data,
    loading: applicationsQuery.isLoading,
    error: applicationsQuery.error,
    boardLoading: boardQuery.isLoading,
    createApplication: createMutation.mutateAsync,
    updateApplication: updateMutation.mutateAsync,
    deleteApplication: deleteMutation.mutateAsync,
    createStatus: createMutation.status,
    updateStatus: updateMutation.status,
    deleteStatus: deleteMutation.status,
  }
}

// Interview hooks
export function useInterviewSessions() {
  const queryClient = useQueryClient()

  const sessionsQuery = useQuery({
    queryKey: QUERY_KEYS.interview.sessions,
    queryFn: () => api.listInterviewSessions(),
    staleTime: 5 * 60 * 1000,
  })

  const createSessionMutation = useMutation({
    mutationFn: (data: { job_id?: number; topic?: string; count?: number; use_llm?: boolean }) =>
      api.createInterviewSession(data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: QUERY_KEYS.interview.sessions })
    },
  })

  return {
    sessions: sessionsQuery.data || [],
    loading: sessionsQuery.isLoading,
    error: sessionsQuery.error,
    createSession: createSessionMutation.mutateAsync,
  }
}

// Analytics hooks
export function useAnalytics() {
  const queryClient = useQueryClient()

  const overviewQuery = useQuery({
    queryKey: QUERY_KEYS.analytics.overview,
    queryFn: () => api.getOverview(),
    staleTime: 5 * 60 * 1000,
  })

  const skillsQuery = useQuery({
    queryKey: QUERY_KEYS.analytics.skills,
    queryFn: () => api.getSkillCoverage(),
    staleTime: 5 * 60 * 1000,
  })

  const timelineQuery = useQuery({
    queryKey: QUERY_KEYS.analytics.timeline,
    queryFn: () => api.getTimeline(),
    staleTime: 5 * 60 * 1000,
  })

  const refreshAll = () => {
    queryClient.invalidateQueries({ queryKey: QUERY_KEYS.analytics.overview })
    queryClient.invalidateQueries({ queryKey: QUERY_KEYS.analytics.skills })
    queryClient.invalidateQueries({ queryKey: QUERY_KEYS.analytics.timeline })
  }

  return {
    overview: overviewQuery.data,
    skills: skillsQuery.data,
    timeline: timelineQuery.data,
    loading: overviewQuery.isLoading,
    error: overviewQuery.error,
    refresh: refreshAll,
  }
}

// Company Intelligence hooks
export function useCompanies(params?: { search?: string; limit?: number; offset?: number }) {
  const companiesQuery = useQuery({
    queryKey: QUERY_KEYS.companyIntelligence.companies,
    queryFn: () => api.listCompanies(params),
    staleTime: 5 * 60 * 1000,
  })

  return {
    companies: companiesQuery.data || [],
    loading: companiesQuery.isLoading,
    error: companiesQuery.error,
  }
}

export function useCompany(id: number) {
  return useQuery({
    queryKey: QUERY_KEYS.companyIntelligence.company(id),
    queryFn: () => api.getCompany(id),
    staleTime: 5 * 60 * 1000,
  })
}

// Request deduplication helper
export function deduplicateRequests<T>(fetcher: () => Promise<T>): Promise<T> {
  // This is handled automatically by React Query's caching
  return fetcher()
}
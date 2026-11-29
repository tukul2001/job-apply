import { render, screen, waitFor, act } from '@testing-library/react'
import { vi, describe, it, expect, beforeEach } from 'vitest'
import { AuthProvider } from '../contexts/AuthContext'
import Analytics from './Analytics'
import { BrowserRouter } from 'react-router-dom'

// Use vi.hoisted to define mock functions before vi.mock
const { mockGetOverview, mockGetSkillCoverage, mockGetTimeline, mockGetMe } = vi.hoisted(() => ({
  mockGetOverview: vi.fn(),
  mockGetSkillCoverage: vi.fn(),
  mockGetTimeline: vi.fn(),
  mockGetMe: vi.fn(),
}))

vi.mock('../services/api', () => ({
  api: {
    getOverview: mockGetOverview,
    getSkillCoverage: mockGetSkillCoverage,
    getTimeline: mockGetTimeline,
    getMe: mockGetMe,
    setTokens: vi.fn(),
    clearTokens: vi.fn(),
  },
  analyticsApi: {
    getOverview: mockGetOverview,
    getSkillCoverage: mockGetSkillCoverage,
    getTimeline: mockGetTimeline,
  },
  authApi: {
    getMe: mockGetMe,
    setTokens: vi.fn(),
    clearTokens: vi.fn(),
  },
}))

function TestWrapper() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <Analytics />
      </BrowserRouter>
    </AuthProvider>
  )
}

describe('Analytics Page', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    localStorage.clear()
  })

  it('renders loading state initially', async () => {
    // Use promises that don't resolve immediately to test loading state
    let resolveOverview: (value: any) => void
    let resolveSkills: (value: any) => void
    let resolveTimeline: (value: any) => void
    const overviewPromise = new Promise((resolve) => { resolveOverview = resolve })
    const skillsPromise = new Promise((resolve) => { resolveSkills = resolve })
    const timelinePromise = new Promise((resolve) => { resolveTimeline = resolve })

    mockGetOverview.mockReturnValue(overviewPromise)
    mockGetSkillCoverage.mockReturnValue(skillsPromise)
    mockGetTimeline.mockReturnValue(timelinePromise)
    mockGetMe.mockResolvedValue({ id: 1, email: 'test@test.com', full_name: 'Test' })

    await act(async () => {
      render(<TestWrapper />)
    })

    // Loading spinner should be visible while promises are pending
    await waitFor(() => {
      expect(screen.getByTestId('loading-spinner')).toBeInTheDocument()
    }, { timeout: 5000 })

    // Resolve the promises with minimal valid data to avoid null errors
    const mockOverview = {
      source: 'database',
      applications: {
        total: 0,
        by_status: {},
        reached_stages: [],
        response_rate_pct: null,
        interview_rate_pct: null,
      },
      matches: {
        computed: 0,
        avg_score: null,
        best_score: null,
        worst_score: null,
        verdicts: {},
      },
      jobs: { total: 0, analyzed: 0 },
      artifacts: { resumes: 0, interview_sessions: 0, browser_runs: 0 },
      hired: 0,
    }
    const mockSkillCoverage = {
      source: 'database',
      profile_skills: [],
      job_demand: [],
      covered: [],
      gaps: [],
      coverage_pct: null,
      analyzed_jobs: 0,
    }
    const mockTimeline: any[] = []

    await act(async () => {
      resolveOverview!(mockOverview)
      resolveSkills!(mockSkillCoverage)
      resolveTimeline!(mockTimeline)
    })

    await waitFor(() => {
      expect(screen.queryByTestId('loading-spinner')).not.toBeInTheDocument()
    }, { timeout: 5000 })
  })

  it('renders analytics with overview data', async () => {
    const mockOverview = {
      source: 'database',
      applications: {
        total: 25,
        by_status: {
          INTERESTED: 5,
          APPLIED: 10,
          SCREENING_CALL: 3,
          TECHNICAL_INTERVIEW: 4,
          OFFER_RECEIVED: 2,
          HIRED: 1,
        },
        reached_stages: ['APPLIED'],
        response_rate_pct: 40.0,
        interview_rate_pct: 28.0,
      },
      matches: {
        computed: 25,
        avg_score: 72.5,
        best_score: 95,
        worst_score: 45,
        verdicts: {
          strong_match: 3,
          likely_match: 8,
          weak_match: 14,
        },
      },
      jobs: { total: 10, analyzed: 5 },
      artifacts: { resumes: 1, interview_sessions: 0, browser_runs: 0 },
      hired: 1,
    }
    const mockSkillCoverage = {
      source: 'database',
      profile_skills: ['Python', 'TypeScript', 'React', 'PostgreSQL', 'AWS'],
      job_demand: [
        { skill: 'Python', jobs: 20 },
        { skill: 'TypeScript', jobs: 18 },
        { skill: 'React', jobs: 15 },
        { skill: 'PostgreSQL', jobs: 12 },
        { skill: 'AWS', jobs: 10 },
        { skill: 'Docker', jobs: 8 },
        { skill: 'Kubernetes', jobs: 5 },
      ],
      covered: ['python', 'typescript', 'react', 'postgresql', 'aws'],
      gaps: [
        { skill: 'docker', jobs: 8 },
        { skill: 'kubernetes', jobs: 5 },
      ],
      coverage_pct: 71.4,
      analyzed_jobs: 5,
    }
    const mockTimeline = [
      { ts: '2024-01-15T10:00:00', type: 'application', detail: 'APPLIED: Job A' },
      { ts: '2024-01-16T10:00:00', type: 'application', detail: 'SCREENING_CALL: Job B' },
      { ts: '2024-01-17T10:00:00', type: 'application', detail: 'APPLIED: Job C' },
    ]

    mockGetOverview.mockResolvedValue(mockOverview)
    mockGetSkillCoverage.mockResolvedValue(mockSkillCoverage)
    mockGetTimeline.mockResolvedValue(mockTimeline)
    mockGetMe.mockResolvedValue({ id: 1, email: 'test@test.com', full_name: 'Test' })

    render(<TestWrapper />)

    // Wait for API calls to be made
    await waitFor(() => {
      expect(mockGetOverview).toHaveBeenCalled()
    }, { timeout: 10000 })

    // Wait for loading to complete
    await waitFor(() => {
      expect(screen.queryByTestId('loading-spinner')).not.toBeInTheDocument()
    }, { timeout: 10000 })

    // Check key metrics - use findBy for async rendering
    await waitFor(() => {
      expect(screen.getByText('Total Applications')).toBeInTheDocument()
    }, { timeout: 15000 })
    expect(screen.getByText('25')).toBeInTheDocument()

    await waitFor(() => {
      expect(screen.getByText('Response Rate')).toBeInTheDocument()
    }, { timeout: 15000 })
    expect(screen.getByText('40.0%')).toBeInTheDocument()

    await waitFor(() => {
      expect(screen.getByText('Interview Rate')).toBeInTheDocument()
    }, { timeout: 15000 })
    expect(screen.getByText('28.0%')).toBeInTheDocument()

    await waitFor(() => {
      expect(screen.getByText('Avg Match Score')).toBeInTheDocument()
    }, { timeout: 15000 })
    // 72.5 appears in both the Avg Match Score card and Match Score Stats card
    expect(screen.getAllByText('72.5').length).toBeGreaterThanOrEqual(1)

    // Check pipeline funnel chart area
    await waitFor(() => {
      expect(screen.getByText('Application Pipeline')).toBeInTheDocument()
    }, { timeout: 15000 })
    expect(screen.getByText('Applied: 10')).toBeInTheDocument()
    expect(screen.getByText('Interested: 5')).toBeInTheDocument()

    // Check verdict distribution
    await waitFor(() => {
      expect(screen.getByText('Match Verdicts')).toBeInTheDocument()
    }, { timeout: 15000 })

    // Check skill coverage
    await waitFor(() => {
      expect(screen.getByText('Skill Coverage')).toBeInTheDocument()
    }, { timeout: 15000 })
    expect(screen.getByText('71.4%')).toBeInTheDocument()
    expect(screen.getByText('Your Skills')).toBeInTheDocument()
    expect(screen.getByText('Python')).toBeInTheDocument()
    expect(screen.getByText('TypeScript')).toBeInTheDocument()

    // Check timeline
    await waitFor(() => {
      expect(screen.getByText('Recent Activity')).toBeInTheDocument()
    }, { timeout: 15000 })

    // Check match score stats
    await waitFor(() => {
      expect(screen.getByText('Match Score Stats')).toBeInTheDocument()
    }, { timeout: 15000 })
    expect(screen.getByText('Average')).toBeInTheDocument()
    // The min/max values are rendered in the card grid
    expect(screen.getByText('95.0')).toBeInTheDocument()
    expect(screen.getByText('45.0')).toBeInTheDocument()
  }, { timeout: 60000 })

  it('shows error when analytics fetch fails', async () => {
    mockGetOverview.mockRejectedValue({ response: { status: 500, data: { detail: 'Server error' } } })
    mockGetSkillCoverage.mockResolvedValue(null)
    mockGetTimeline.mockResolvedValue([])
    mockGetMe.mockResolvedValue({ id: 1, email: 'test@test.com', full_name: 'Test' })

    render(<TestWrapper />)

    // Wait for loading to complete
    await waitFor(() => {
      expect(screen.queryByTestId('loading-spinner')).not.toBeInTheDocument()
    })

    await waitFor(() => {
      expect(screen.getByText(/server error/i)).toBeInTheDocument()
    })
  })

  it('renders empty state when no data', async () => {
    const mockOverview = {
      source: 'database',
      applications: {
        total: 0,
        by_status: {},
        reached_stages: [],
        response_rate_pct: null,
        interview_rate_pct: null,
      },
      matches: {
        computed: 0,
        avg_score: null,
        best_score: null,
        worst_score: null,
        verdicts: {},
      },
      jobs: { total: 0, analyzed: 0 },
      artifacts: { resumes: 0, interview_sessions: 0, browser_runs: 0 },
      hired: 0,
    }
    const mockSkillCoverage = {
      source: 'database',
      profile_skills: [],
      job_demand: [],
      covered: [],
      gaps: [],
      coverage_pct: null,
      analyzed_jobs: 0,
    }
    const mockTimeline: any[] = []

    mockGetOverview.mockResolvedValue(mockOverview)
    mockGetSkillCoverage.mockResolvedValue(mockSkillCoverage)
    mockGetTimeline.mockResolvedValue(mockTimeline)
    mockGetMe.mockResolvedValue({ id: 1, email: 'test@test.com', full_name: 'Test' })

    render(<TestWrapper />)

    // Wait for API calls to be made
    await waitFor(() => {
      expect(mockGetOverview).toHaveBeenCalled()
    })

    // Wait for loading to complete
    await waitFor(() => {
      expect(screen.queryByTestId('loading-spinner')).not.toBeInTheDocument()
    })

    // Check key metrics
    await waitFor(() => {
      expect(screen.getByText('Total Applications')).toBeInTheDocument()
    })
    expect(screen.getByText('0')).toBeInTheDocument()
    // Check that at least one "—" is shown for null values
    const dashElements = screen.getAllByText('—')
    expect(dashElements.length).toBeGreaterThanOrEqual(1)

    await waitFor(() => {
      expect(screen.getByText('No activity data available yet')).toBeInTheDocument()
    })
  })
})

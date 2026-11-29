import { render, screen, waitFor } from '@testing-library/react'
import { vi, describe, it, expect, beforeEach } from 'vitest'
import { AuthProvider } from '../contexts/AuthContext'
import Dashboard from './Dashboard'
import { BrowserRouter } from 'react-router-dom'

// Use vi.hoisted to define mock functions before vi.mock
const { mockGetOverview, mockGetTimeline, mockGetMe } = vi.hoisted(() => ({
  mockGetOverview: vi.fn(),
  mockGetTimeline: vi.fn(),
  mockGetMe: vi.fn(),
}))

vi.mock('../services/api', () => ({
  api: {
    getOverview: mockGetOverview,
    getTimeline: mockGetTimeline,
    getMe: mockGetMe,
    setTokens: vi.fn(),
    clearTokens: vi.fn(),
  },
  analyticsApi: {
    getOverview: mockGetOverview,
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
        <Dashboard />
      </BrowserRouter>
    </AuthProvider>
  )
}

describe('Dashboard Page', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    localStorage.clear()
  })

  it('renders loading state initially', () => {
    mockGetOverview.mockRejectedValue({ response: { status: 404 } })
    mockGetTimeline.mockResolvedValue([])
    mockGetMe.mockResolvedValue({ id: 1, email: 'test@test.com', full_name: 'Test' })
    render(<TestWrapper />)
    // The loading state shows a spinner div
    expect(screen.getByTestId('loading-spinner')).toBeInTheDocument()
  })

  it('renders dashboard with overview data', async () => {
    const mockOverview = {
      source: 'database',
      applications: {
        total: 15,
        by_status: {
          APPLIED: 5,
          SCREENING_CALL: 3,
          TECHNICAL_INTERVIEW: 2,
          OFFER_RECEIVED: 1,
          REJECTED: 4,
        },
        response_rate_pct: 40.0,
        interview_rate_pct: 20.0,
      },
      matches: {
        computed: 15,
        avg_score: 75.5,
        best_score: 95,
        worst_score: 45,
        verdicts: { strong_match: 3, likely_match: 5, weak_match: 7 },
      },
      jobs: { total: 5, analyzed: 3 },
      artifacts: { resumes: 1, interview_sessions: 0, browser_runs: 0 },
      hired: 0,
    }
    const mockTimeline = [
      { ts: '2024-01-15T10:00:00', type: 'application', detail: 'APPLIED: Job A' },
      { ts: '2024-01-14T10:00:00', type: 'interview', detail: 'SCREENING_CALL: Job B' },
    ]
    mockGetOverview.mockResolvedValue(mockOverview)
    mockGetTimeline.mockResolvedValue(mockTimeline)
    mockGetMe.mockResolvedValue({ id: 1, email: 'test@test.com', full_name: 'Test' })

    render(<TestWrapper />)

    await waitFor(() => {
      expect(mockGetOverview).toHaveBeenCalled()
    })

    await waitFor(() => {
      expect(screen.getByText('15')).toBeInTheDocument() // Total Applications
    })

    await waitFor(() => {
      expect(screen.getByText('40.0%')).toBeInTheDocument() // Response Rate
    })

    await waitFor(() => {
      expect(screen.getByText('20.0%')).toBeInTheDocument() // Interview Rate
    })

    await waitFor(() => {
      expect(screen.getByText('75.5%')).toBeInTheDocument() // Avg Match Score
    })
  })

  it('shows error when overview fetch fails', async () => {
    mockGetOverview.mockRejectedValue({ response: { status: 500, data: { detail: 'Server error' } } })
    mockGetTimeline.mockResolvedValue([])
    mockGetMe.mockResolvedValue({ id: 1, email: 'test@test.com', full_name: 'Test' })

    render(<TestWrapper />)

    await waitFor(() => {
      expect(screen.getByText(/server error/i)).toBeInTheDocument()
    })
  })

  it('renders quick action links', async () => {
    const mockOverview = {
      source: 'database',
      applications: {
        total: 0,
        by_status: {},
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
    mockGetOverview.mockResolvedValue(mockOverview)
    mockGetTimeline.mockResolvedValue([])
    mockGetMe.mockResolvedValue({ id: 1, email: 'test@test.com', full_name: 'Test' })

    render(<TestWrapper />)

    await waitFor(() => {
      expect(screen.getByRole('link', { name: /browse jobs/i })).toBeInTheDocument()
      expect(screen.getByRole('link', { name: /new application/i })).toBeInTheDocument()
    })

    // Quick action links
    expect(screen.getByRole('link', { name: /tailor resume/i })).toBeInTheDocument()
    expect(screen.getByRole('link', { name: /interview prep/i })).toBeInTheDocument()
    expect(screen.getByRole('link', { name: /ai assistant/i })).toBeInTheDocument()
    expect(screen.getByRole('link', { name: /view analytics/i })).toBeInTheDocument()
  })

  it('renders application pipeline with status counts', async () => {
    const mockOverview = {
      source: 'database',
      applications: {
        total: 10,
        by_status: {
          APPLIED: 4,
          SCREENING_CALL: 2,
          TECHNICAL_INTERVIEW: 1,
          OFFER_RECEIVED: 1,
          REJECTED: 2,
        },
        response_rate_pct: 30.0,
        interview_rate_pct: 20.0,
      },
      matches: {
        computed: 10,
        avg_score: 70.0,
        best_score: 90,
        worst_score: 50,
        verdicts: {},
      },
      jobs: { total: 3, analyzed: 2 },
      artifacts: { resumes: 1, interview_sessions: 0, browser_runs: 0 },
      hired: 0,
    }
    mockGetOverview.mockResolvedValue(mockOverview)
    mockGetTimeline.mockResolvedValue([])
    mockGetMe.mockResolvedValue({ id: 1, email: 'test@test.com', full_name: 'Test' })

    render(<TestWrapper />)

    await waitFor(() => {
      expect(screen.getByText('Applied')).toBeInTheDocument()
      expect(screen.getByText('4 applications')).toBeInTheDocument()
    })

    await waitFor(() => {
      expect(screen.getByText('Offers')).toBeInTheDocument()
      // Use queryAllByText and check for at least one "1 application" element
      const elements = screen.queryAllByText('1 application')
      expect(elements.length).toBeGreaterThan(0)
    })
  })
})
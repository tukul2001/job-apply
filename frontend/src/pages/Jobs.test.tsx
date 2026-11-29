import { render, screen, waitFor, act } from '@testing-library/react'
import { vi, describe, it, expect, beforeEach } from 'vitest'
import { AuthProvider } from '../contexts/AuthContext'
import Jobs from './Jobs'
import { BrowserRouter } from 'react-router-dom'

// Use vi.hoisted to define mock functions before vi.mock
const { mockListJobs, mockIngestJobs, mockGetMe } = vi.hoisted(() => ({
  mockListJobs: vi.fn(),
  mockIngestJobs: vi.fn(),
  mockGetMe: vi.fn(),
}))

vi.mock('../services/api', () => ({
  api: {
    listJobs: mockListJobs,
    ingestJobs: mockIngestJobs,
    getMe: mockGetMe,
    setTokens: vi.fn(),
    clearTokens: vi.fn(),
  },
  jobApi: {
    listJobs: mockListJobs,
    ingestJobs: mockIngestJobs,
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
        <Jobs />
      </BrowserRouter>
    </AuthProvider>
  )
}

describe('Jobs Page', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    localStorage.clear()
  })

  it('renders loading state initially', () => {
    mockListJobs.mockRejectedValue({ response: { status: 404 } })
    mockGetMe.mockResolvedValue({ id: 1, email: 'test@test.com', full_name: 'Test' })
    render(<TestWrapper />)
    expect(screen.getByTestId('loading-spinner')).toBeInTheDocument()
  })

  it('renders empty state when no jobs', async () => {
    mockListJobs.mockResolvedValue([])
    mockGetMe.mockResolvedValue({ id: 1, email: 'test@test.com', full_name: 'Test' })

    render(<TestWrapper />)

    await waitFor(() => {
      expect(mockListJobs).toHaveBeenCalled()
    })

    await waitFor(() => {
      expect(screen.getByText(/no jobs found/i)).toBeInTheDocument()
    })

    expect(screen.getByRole('button', { name: /ingest jobs/i })).toBeInTheDocument()
  })

  it('renders job list with data', async () => {
    const mockJobs = [
      {
        id: 1,
        title: 'Senior Software Engineer',
        company: 'Tech Corp',
        location: 'San Francisco, CA',
        remote: false,
        description: 'Build amazing things',
        url: 'https://example.com/job1',
        source: 'linkedin',
        salary_min: 120000,
        salary_max: 180000,
        currency: 'USD',
        posted_at: '2024-01-15T10:00:00Z',
        created_at: '2024-01-15T10:00:00Z',
        jd_analysis: {
          job_skills: ['Python', 'TypeScript', 'React', 'PostgreSQL', 'AWS'],
          required_skills: ['Python', 'TypeScript'],
          preferred_skills: ['React', 'AWS'],
        },
      },
      {
        id: 2,
        title: 'Backend Developer',
        company: 'Data Inc',
        location: '',
        remote: true,
        salary_min: 100000,
        salary_max: 150000,
        currency: 'USD',
        posted_at: '2024-01-10T10:00:00Z',
        created_at: '2024-01-10T10:00:00Z',
        jd_analysis: {
          job_skills: ['Java', 'Spring', 'PostgreSQL', 'Kubernetes'],
          required_skills: ['Java', 'Spring'],
          preferred_skills: ['Kubernetes'],
        },
      },
    ]

    mockListJobs.mockResolvedValue(mockJobs)
    mockGetMe.mockResolvedValue({ id: 1, email: 'test@test.com', full_name: 'Test' })

    render(<TestWrapper />)

    await waitFor(() => {
      expect(screen.getByText('Senior Software Engineer')).toBeInTheDocument()
      expect(screen.getByText('Backend Developer')).toBeInTheDocument()
    })

    await waitFor(() => {
      expect(screen.getByText('Tech Corp')).toBeInTheDocument()
      expect(screen.getByText('Data Inc')).toBeInTheDocument()
    })

    await waitFor(() => {
      expect(screen.getByText('San Francisco, CA')).toBeInTheDocument()
      expect(screen.getByText('Remote')).toBeInTheDocument()
    })

    await waitFor(() => {
      expect(screen.getByText('$120,000 - $180,000')).toBeInTheDocument()
      expect(screen.getByText('$100,000 - $150,000')).toBeInTheDocument()
    })
  })

  it('shows error when job fetch fails', async () => {
    mockListJobs.mockRejectedValue({ response: { status: 500, data: { detail: 'Server error' } } })
    mockGetMe.mockResolvedValue({ id: 1, email: 'test@test.com', full_name: 'Test' })

    render(<TestWrapper />)

    await waitFor(() => {
      expect(screen.getByText(/server error/i)).toBeInTheDocument()
    })
  })

  it('renders search and filter inputs', async () => {
    mockListJobs.mockResolvedValue([])
    mockGetMe.mockResolvedValue({ id: 1, email: 'test@test.com', full_name: 'Test' })

    render(<TestWrapper />)

    await waitFor(() => {
      expect(screen.getByPlaceholderText(/search jobs/i)).toBeInTheDocument()
      expect(screen.getByPlaceholderText(/location/i)).toBeInTheDocument()
      expect(screen.getByRole('combobox')).toBeInTheDocument()
      expect(screen.getByRole('button', { name: /search/i })).toBeInTheDocument()
    })
  })

  it('opens ingest modal when button clicked', async () => {
    mockListJobs.mockResolvedValue([])
    mockGetMe.mockResolvedValue({ id: 1, email: 'test@test.com', full_name: 'Test' })

    render(<TestWrapper />)

    await waitFor(() => {
      expect(screen.getByRole('button', { name: /ingest jobs/i })).toBeInTheDocument()
    })

    await act(async () => {
      screen.getByRole('button', { name: /ingest jobs/i }).click()
    })

    await waitFor(() => {
      expect(screen.getByRole('heading', { name: /ingest jobs from file/i })).toBeInTheDocument()
      expect(screen.getByText(/job data file/i)).toBeInTheDocument()
    })
  })

  it('handles remote filter', async () => {
    mockListJobs.mockResolvedValue([])
    mockGetMe.mockResolvedValue({ id: 1, email: 'test@test.com', full_name: 'Test' })

    render(<TestWrapper />)

    await waitFor(() => {
      const remoteSelect = screen.getByRole('combobox')
      expect(remoteSelect).toBeInTheDocument()
    })

    // Test that the select has the right options
    const remoteSelect = screen.getByRole('combobox')
    expect(remoteSelect).toHaveTextContent('All')
    expect(remoteSelect).toHaveTextContent('Remote only')
    expect(remoteSelect).toHaveTextContent('On-site only')
  })
})
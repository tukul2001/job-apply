import { render, screen, waitFor, act } from '@testing-library/react'
import { vi, describe, it, expect, beforeEach } from 'vitest'
import { AuthProvider } from '../contexts/AuthContext'
import Interview from './Interview'
import { BrowserRouter } from 'react-router-dom'

// Use vi.hoisted to define mock functions before vi.mock
const {
  mockListInterviewSessions,
  mockCreateInterviewSession,
  mockAnswerQuestion,
  mockCompleteSession,
  mockDeleteInterviewSession,
  mockListJobs,
  mockGetMe
} = vi.hoisted(() => ({
  mockListInterviewSessions: vi.fn(),
  mockCreateInterviewSession: vi.fn(),
  mockAnswerQuestion: vi.fn(),
  mockCompleteSession: vi.fn(),
  mockDeleteInterviewSession: vi.fn(),
  mockListJobs: vi.fn(),
  mockGetMe: vi.fn(),
}))

vi.mock('../services/api', () => ({
  api: {
    getMe: mockGetMe,
    setTokens: vi.fn(),
    clearTokens: vi.fn(),
  },
  interviewApi: {
    listInterviewSessions: mockListInterviewSessions,
    createInterviewSession: mockCreateInterviewSession,
    answerQuestion: mockAnswerQuestion,
    completeSession: mockCompleteSession,
    deleteInterviewSession: mockDeleteInterviewSession,
  },
  jobApi: {
    listJobs: mockListJobs,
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
        <Interview />
      </BrowserRouter>
    </AuthProvider>
  )
}

describe('Interview Page', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    localStorage.clear()
  })

  it('renders loading state initially', async () => {
    // Use promises that don't resolve immediately to test loading state
    let resolveSessions: (value: any) => void
    let resolveJobs: (value: any) => void
    const sessionsPromise = new Promise((resolve) => { resolveSessions = resolve })
    const jobsPromise = new Promise((resolve) => { resolveJobs = resolve })

    mockListInterviewSessions.mockReturnValue(sessionsPromise)
    mockListJobs.mockReturnValue(jobsPromise)
    mockGetMe.mockResolvedValue({ id: 1, email: 'test@test.com', full_name: 'Test' })

    await act(async () => {
      render(<TestWrapper />)
    })

    // Loading spinner should be visible while promises are pending
    await waitFor(() => {
      expect(screen.getByRole('status')).toBeInTheDocument()
    }, { timeout: 10000 })

    // Resolve the promises
    await act(async () => {
      resolveSessions!([])
      resolveJobs!([])
    })

    // Wait for loading to complete
    await waitFor(() => {
      expect(screen.getByText('No interview sessions yet. Click "New Session" to start practicing.')).toBeInTheDocument()
    }, { timeout: 10000 })
  }, { timeout: 15000 })

  it('renders empty state when no sessions', async () => {
    mockListInterviewSessions.mockResolvedValue([])
    mockListJobs.mockResolvedValue([])
    mockGetMe.mockResolvedValue({ id: 1, email: 'test@test.com', full_name: 'Test' })

    render(<TestWrapper />)

    await waitFor(() => {
      expect(screen.getByText('No interview sessions yet. Click "New Session" to start practicing.')).toBeInTheDocument()
    }, { timeout: 5000 })

    expect(screen.getByText('New Session')).toBeInTheDocument()
  })

  it('renders sessions list with data', async () => {
    const mockSessions = [
      {
        id: 1,
        job_id: 1,
        topic: 'System Design',
        questions: [
          { id: 1, question: 'Design a URL shortener', category: 'technical' },
          { id: 2, question: 'How would you handle scale?', category: 'technical' },
        ],
        current_question: 0,
        status: 'in_progress',
        created_at: '2024-01-15T10:00:00Z',
        job: { id: 1, title: 'Senior Engineer', company: 'TechCorp' },
      },
      {
        id: 2,
        job_id: 2,
        topic: 'Behavioral',
        questions: [
          { id: 3, question: 'Tell me about a challenge', category: 'behavioral' },
        ],
        current_question: 1,
        status: 'completed',
        readiness_score: 85,
        debrief_summary: 'Great session',
        created_at: '2024-01-14T10:00:00Z',
        job: { id: 2, title: 'Lead Developer', company: 'StartupInc' },
      },
    ]

    mockListInterviewSessions.mockResolvedValue(mockSessions)
    mockListJobs.mockResolvedValue([])
    mockGetMe.mockResolvedValue({ id: 1, email: 'test@test.com', full_name: 'Test' })

    render(<TestWrapper />)

    await waitFor(() => {
      expect(screen.getByText('Senior Engineer at TechCorp')).toBeInTheDocument()
    }, { timeout: 5000 })

    expect(screen.getByText('Lead Developer at StartupInc')).toBeInTheDocument()
    expect(screen.getByText('Lead Developer')).toBeInTheDocument()  // job title in second column
    expect(screen.getByText('Senior Engineer')).toBeInTheDocument()  // job title in second column
    expect(screen.getByText('85%')).toBeInTheDocument()
    expect(screen.getByText('Completed')).toBeInTheDocument()
    expect(screen.getByText('1 / 2')).toBeInTheDocument()
  })

  it('opens create session modal when clicking New Session', async () => {
    mockListInterviewSessions.mockResolvedValue([])
    mockListJobs.mockResolvedValue([])
    mockGetMe.mockResolvedValue({ id: 1, email: 'test@test.com', full_name: 'Test' })

    render(<TestWrapper />)

    await waitFor(() => {
      expect(screen.getByText('No interview sessions yet. Click "New Session" to start practicing.')).toBeInTheDocument()
    }, { timeout: 5000 })

    // Click New Session button
    await act(async () => {
      screen.getByText('New Session').click()
    })

    await waitFor(() => {
      expect(screen.getByText('New Interview Session')).toBeInTheDocument()
    }, { timeout: 5000 })

    expect(screen.getByText('Custom topic instead')).toBeInTheDocument()
    expect(screen.getByPlaceholderText('e.g., System Design, Behavioral, Python')).toBeInTheDocument()
    expect(screen.getByText('Use AI for questions & feedback (uncheck for deterministic)')).toBeInTheDocument()
  })

  it('creates a new session with job', async () => {
    const mockJobs = [
      { id: 1, title: 'Senior Engineer', company: 'TechCorp' },
      { id: 2, title: 'Lead Developer', company: 'StartupInc' },
    ]

    mockListInterviewSessions.mockResolvedValue([])
    mockListJobs.mockResolvedValue(mockJobs)
    mockGetMe.mockResolvedValue({ id: 1, email: 'test@test.com', full_name: 'Test' })
    mockCreateInterviewSession.mockResolvedValue({
        id: 3,
        job_id: 1,
        topic: 'System Design',
        questions: [{ id: 1, question: 'Design a cache', category: 'technical' }],
        current_question: 0,
        status: 'in_progress',
        created_at: '2024-01-15T10:00:00Z',
        job: { id: 1, title: 'Senior Engineer', company: 'TechCorp' },
      })

    render(<TestWrapper />)

    await waitFor(() => {
      expect(screen.getByText('No interview sessions yet. Click "New Session" to start practicing.')).toBeInTheDocument()
    }, { timeout: 5000 })

    // Open modal
    await act(async () => {
      screen.getByText('New Session').click()
    })

    await waitFor(() => {
      expect(screen.getByText('New Interview Session')).toBeInTheDocument()
    }, { timeout: 5000 })

    // Select job
    await act(async () => {
      screen.getByLabelText('Job (Optional)').click()
    })
    await act(async () => {
      screen.getByText('Senior Engineer — TechCorp').click()
    })

    // Fill topic
    await act(async () => {
      screen.getByLabelText('Custom Topic').click()
    })
    await act(async () => {
      const input = screen.getByLabelText('Custom Topic') as HTMLInputElement
      input.value = 'System Design'
      input.dispatchEvent(new Event('change', { bubbles: true }))
    })

    // Set count
    await act(async () => {
      const countInput = screen.getByLabelText('Number of Questions') as HTMLInputElement
      countInput.value = '5'
      countInput.dispatchEvent(new Event('change', { bubbles: true }))
    })

    // Submit
    await act(async () => {
      screen.getByText('Create Session').click()
    })

    await waitFor(() => {
      expect(mockCreateInterviewSession).toHaveBeenCalled()
    }, { timeout: 5000 })
  })

  it('opens session detail when clicking on session', async () => {
    const mockSessions = [
      {
        id: 1,
        job_id: 1,
        topic: 'System Design',
        questions: [
          { id: 1, question: 'Design a URL shortener', category: 'technical', user_answer: '', feedback: '' },
          { id: 2, question: 'How would you handle scale?', category: 'technical', user_answer: '', feedback: '' },
        ],
        current_question: 0,
        status: 'in_progress',
        created_at: '2024-01-15T10:00:00Z',
        job: { id: 1, title: 'Senior Engineer', company: 'TechCorp' },
      },
    ]

    mockListInterviewSessions.mockResolvedValue(mockSessions)
    mockListJobs.mockResolvedValue([])
    mockGetMe.mockResolvedValue({ id: 1, email: 'test@test.com', full_name: 'Test' })

    render(<TestWrapper />)

    await waitFor(() => {
      expect(screen.getByText('Senior Engineer at TechCorp')).toBeInTheDocument()
    }, { timeout: 5000 })

    // Click on session to open detail
    await act(async () => {
      screen.getByText('Senior Engineer at TechCorp').click()
    })

    await waitFor(() => {
      expect(screen.getByText('Question 1 of 2')).toBeInTheDocument()
    }, { timeout: 5000 })

    expect(screen.getByText('Design a URL shortener')).toBeInTheDocument()
    expect(screen.getByText('Current')).toBeInTheDocument()
    expect(screen.getByText('Your Answer')).toBeInTheDocument()
  })

  it('shows error when session fetch fails', async () => {
    mockListInterviewSessions.mockRejectedValue({ response: { status: 500, data: { detail: 'Server error' } } })
    mockListJobs.mockResolvedValue([])
    mockGetMe.mockResolvedValue({ id: 1, email: 'test@test.com', full_name: 'Test' })

    render(<TestWrapper />)

    await waitFor(() => {
      expect(screen.getByText(/server error/i)).toBeInTheDocument()
    }, { timeout: 5000 })
  })

  it('can delete a session', async () => {
    const mockSessions = [
      {
        id: 1,
        job_id: 1,
        topic: 'System Design',
        questions: [{ id: 1, question: 'Design a URL shortener', category: 'technical' }],
        current_question: 0,
        status: 'in_progress',
        created_at: '2024-01-15T10:00:00Z',
        job: { id: 1, title: 'Senior Engineer', company: 'TechCorp' },
      },
    ]

    mockListInterviewSessions.mockResolvedValue(mockSessions)
    mockListJobs.mockResolvedValue([])
    mockGetMe.mockResolvedValue({ id: 1, email: 'test@test.com', full_name: 'Test' })
    mockDeleteInterviewSession.mockResolvedValue({})

    // Mock confirm to return true
    const originalConfirm = window.confirm
    window.confirm = vi.fn(() => true)

    render(<TestWrapper />)

    await waitFor(() => {
      expect(screen.getByText('Senior Engineer at TechCorp')).toBeInTheDocument()
    }, { timeout: 5000 })

    // Click delete button (trash icon) - use the button with title "Delete"
    await waitFor(() => {
      const deleteBtn = screen.getByTitle('Delete')
      deleteBtn.click()
    }, { timeout: 5000 })

    // Confirm the deletion in the browser confirm dialog
    await waitFor(() => {
      expect(mockDeleteInterviewSession).toHaveBeenCalledWith(1)
    }, { timeout: 5000 })

    // Restore confirm
    window.confirm = originalConfirm
  }, { timeout: 15000 })
})
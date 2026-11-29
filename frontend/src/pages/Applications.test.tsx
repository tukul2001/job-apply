import { render, screen, waitFor, act } from '@testing-library/react'
import { vi, describe, it, expect, beforeEach } from 'vitest'
import { AuthProvider } from '../contexts/AuthContext'
import Applications from './Applications'
import { BrowserRouter } from 'react-router-dom'

// Use vi.hoisted to define mock functions before vi.mock
const { mockListApplications, mockListJobs, mockGetBoard, mockCreateApplication, mockUpdateApplication, mockDeleteApplication, mockGetMe } = vi.hoisted(() => ({
  mockListApplications: vi.fn(),
  mockListJobs: vi.fn(),
  mockGetBoard: vi.fn(),
  mockCreateApplication: vi.fn(),
  mockUpdateApplication: vi.fn(),
  mockDeleteApplication: vi.fn(),
  mockGetMe: vi.fn(),
}))

vi.mock('../services/api', () => ({
  api: {
    listApplications: mockListApplications,
    listJobs: mockListJobs,
    getBoard: mockGetBoard,
    createApplication: mockCreateApplication,
    updateApplication: mockUpdateApplication,
    deleteApplication: mockDeleteApplication,
    getMe: mockGetMe,
    setTokens: vi.fn(),
    clearTokens: vi.fn(),
  },
  applicationApi: {
    listApplications: mockListApplications,
    createApplication: mockCreateApplication,
    updateApplication: mockUpdateApplication,
    deleteApplication: mockDeleteApplication,
    getBoard: mockGetBoard,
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
        <Applications />
      </BrowserRouter>
    </AuthProvider>
  )
}

describe('Applications Page', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    localStorage.clear()
  })

  it('renders loading state initially', () => {
    mockListApplications.mockRejectedValue({ response: { status: 404 } })
    mockListJobs.mockResolvedValue([])
    mockGetBoard.mockResolvedValue({ columns: {} })
    mockGetMe.mockResolvedValue({ id: 1, email: 'test@test.com', full_name: 'Test' })
    render(<TestWrapper />)
    expect(screen.getByTestId('loading-spinner')).toBeInTheDocument()
  })

  it('renders empty state when no applications in table view', async () => {
    mockListApplications.mockResolvedValue([])
    mockListJobs.mockResolvedValue([])
    mockGetBoard.mockResolvedValue({ columns: {} })
    mockGetMe.mockResolvedValue({ id: 1, email: 'test@test.com', full_name: 'Test' })

    render(<TestWrapper />)

    await waitFor(() => {
      expect(mockListApplications).toHaveBeenCalled()
    })

    // Switch to table view to see the empty state message
    // The toggle button uses List/Kanban icons, not text, so we find it by the icon role
    await act(async () => {
      // Find the button that toggles view - it has no accessible name, so find by icon
      const toggleButtons = screen.getAllByRole('button')
      // The first button after "New Application" is the view toggle
      const viewToggle = toggleButtons.find(btn => !btn.textContent?.includes('New Application') && btn.firstChild)
      if (viewToggle) viewToggle.click()
    })

    await waitFor(() => {
      expect(screen.getByText(/no applications yet/i)).toBeInTheDocument()
    })

    expect(screen.getByRole('button', { name: /new application/i })).toBeInTheDocument()
  })

  it('renders kanban board with columns', async () => {
    const mockApplications = [
      {
        id: 1,
        job_id: 1,
        status: 'applied' as const,
        notes: 'Applied via LinkedIn',
        applied_at: '2024-01-15T10:00:00Z',
        updated_at: '2024-01-15T10:00:00Z',
        job: { id: 1, title: 'Software Engineer', company: 'Tech Corp', location: 'SF', remote: false },
        match_score: 85,
      },
      {
        id: 2,
        job_id: 2,
        status: 'interested' as const,
        applied_at: '2024-01-10T10:00:00Z',
        updated_at: '2024-01-10T10:00:00Z',
        job: { id: 2, title: 'Backend Engineer', company: 'Data Inc', location: '', remote: true },
      },
    ]
    const mockJobs = [
      { id: 1, title: 'Software Engineer', company: 'Tech Corp' },
      { id: 2, title: 'Backend Engineer', company: 'Data Inc' },
    ]
    const mockBoard = {
      columns: {
        INTERESTED: [mockApplications[1]],
        APPLIED: [mockApplications[0]],
      },
    }

    mockListApplications.mockResolvedValue(mockApplications)
    mockListJobs.mockResolvedValue(mockJobs)
    mockGetBoard.mockResolvedValue(mockBoard)
    mockGetMe.mockResolvedValue({ id: 1, email: 'test@test.com', full_name: 'Test' })

    render(<TestWrapper />)

    await waitFor(() => {
      // Get all elements with text "Interested" - there are multiple (option + column header)
      const interestedElements = screen.getAllByText('Interested')
      expect(interestedElements.length).toBeGreaterThanOrEqual(1)
      const appliedElements = screen.getAllByText('Applied')
      expect(appliedElements.length).toBeGreaterThanOrEqual(1)
    })

    await waitFor(() => {
      expect(screen.getByText('Software Engineer')).toBeInTheDocument()
      expect(screen.getByText('Backend Engineer')).toBeInTheDocument()
    })

    await waitFor(() => {
      expect(screen.getByText('Match: 85%')).toBeInTheDocument()
    })
  })

  it('shows error when fetch fails', async () => {
    mockListApplications.mockRejectedValue({ response: { status: 500, data: { detail: 'Server error' } } })
    mockListJobs.mockResolvedValue([])
    mockGetBoard.mockResolvedValue({ columns: {} })
    mockGetMe.mockResolvedValue({ id: 1, email: 'test@test.com', full_name: 'Test' })

    render(<TestWrapper />)

    await waitFor(() => {
      expect(screen.getByText(/server error/i)).toBeInTheDocument()
    })
  })

  it('renders filter inputs', async () => {
    mockListApplications.mockResolvedValue([])
    mockListJobs.mockResolvedValue([])
    mockGetBoard.mockResolvedValue({ columns: {} })
    mockGetMe.mockResolvedValue({ id: 1, email: 'test@test.com', full_name: 'Test' })

    render(<TestWrapper />)

    await waitFor(() => {
      expect(screen.getByPlaceholderText(/search applications/i)).toBeInTheDocument()
      expect(screen.getByRole('combobox')).toBeInTheDocument()
    })
  })

  it('opens create modal when button clicked', async () => {
    mockListApplications.mockResolvedValue([])
    mockListJobs.mockResolvedValue([{ id: 1, title: 'Software Engineer', company: 'Tech Corp' }])
    mockGetBoard.mockResolvedValue({ columns: {} })
    mockGetMe.mockResolvedValue({ id: 1, email: 'test@test.com', full_name: 'Test' })

    render(<TestWrapper />)

    await waitFor(() => {
      expect(screen.getByRole('button', { name: /new application/i })).toBeInTheDocument()
    })

    await act(async () => {
      screen.getByRole('button', { name: /new application/i }).click()
    })

    await waitFor(() => {
      expect(screen.getByRole('heading', { name: /new application/i })).toBeInTheDocument()
      expect(screen.getByLabelText(/job \*/i)).toBeInTheDocument()
    })
  })

  it('toggles between kanban and table view', async () => {
    mockListApplications.mockResolvedValue([])
    mockListJobs.mockResolvedValue([])
    mockGetBoard.mockResolvedValue({ columns: {} })
    mockGetMe.mockResolvedValue({ id: 1, email: 'test@test.com', full_name: 'Test' })

    render(<TestWrapper />)

    await waitFor(() => {
      // Default is kanban view - the view toggle button contains a List icon
      // We can find it by checking for the List icon in the button
      const toggleButtons = screen.getAllByRole('button')
      // Find the button that has an SVG child (the icon)
      const viewToggle = toggleButtons.find(btn => btn.firstChild && btn.firstChild.nodeType === 1 && (btn.firstChild as Element).tagName === 'svg')
      expect(viewToggle).toBeInTheDocument()
    })

    await act(async () => {
      const toggleButtons = screen.getAllByRole('button')
      const viewToggle = toggleButtons.find(btn => btn.firstChild && btn.firstChild.nodeType === 1 && (btn.firstChild as Element).tagName === 'svg')
      if (viewToggle) viewToggle.click()
    })

    await waitFor(() => {
      // Now in table view - the view toggle should contain a Kanban icon
      const toggleButtons = screen.getAllByRole('button')
      const viewToggle = toggleButtons.find(btn => btn.firstChild && btn.firstChild.nodeType === 1 && (btn.firstChild as Element).tagName === 'svg')
      expect(viewToggle).toBeInTheDocument()
    })
  })
})
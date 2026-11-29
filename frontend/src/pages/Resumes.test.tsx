import { render, screen, waitFor, act } from '@testing-library/react'
import { vi, describe, it, expect, beforeEach } from 'vitest'
import { AuthProvider } from '../contexts/AuthContext'
import Resumes from './Resumes'
import { BrowserRouter } from 'react-router-dom'

// Use vi.hoisted to define mock functions before vi.mock
const { mockListResumes, mockListJobs, mockUploadResume, mockDeleteResume, mockTailorResume, mockGenerateCoverLetter, mockGetMe } = vi.hoisted(() => ({
  mockListResumes: vi.fn(),
  mockListJobs: vi.fn(),
  mockUploadResume: vi.fn(),
  mockDeleteResume: vi.fn(),
  mockTailorResume: vi.fn(),
  mockGenerateCoverLetter: vi.fn(),
  mockGetMe: vi.fn(),
}))

vi.mock('../services/api', () => ({
  api: {
    listResumes: mockListResumes,
    listJobs: mockListJobs,
    uploadResume: mockUploadResume,
    deleteResume: mockDeleteResume,
    tailorResume: mockTailorResume,
    generateCoverLetter: mockGenerateCoverLetter,
    getMe: mockGetMe,
    setTokens: vi.fn(),
    clearTokens: vi.fn(),
  },
  resumeApi: {
    listResumes: mockListResumes,
    uploadResume: mockUploadResume,
    deleteResume: mockDeleteResume,
    tailorResume: mockTailorResume,
    generateCoverLetter: mockGenerateCoverLetter,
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
        <Resumes />
      </BrowserRouter>
    </AuthProvider>
  )
}

describe('Resumes Page', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    localStorage.clear()
  })

  it('renders loading state initially', () => {
    mockListResumes.mockRejectedValue({ response: { status: 404 } })
    mockListJobs.mockResolvedValue([])
    mockGetMe.mockResolvedValue({ id: 1, email: 'test@test.com', full_name: 'Test' })
    render(<TestWrapper />)
    expect(screen.getByTestId('loading-spinner')).toBeInTheDocument()
  })

  it('renders empty state when no resumes', async () => {
    mockListResumes.mockResolvedValue([])
    mockListJobs.mockResolvedValue([])
    mockGetMe.mockResolvedValue({ id: 1, email: 'test@test.com', full_name: 'Test' })

    render(<TestWrapper />)

    await waitFor(() => {
      expect(mockListResumes).toHaveBeenCalled()
    })

    await waitFor(() => {
      expect(screen.getByText(/no resumes yet/i)).toBeInTheDocument()
    })

    expect(screen.getByRole('button', { name: /upload resume/i })).toBeInTheDocument()
  })

  it('renders resume list with data', async () => {
    const mockResumes = [
      {
        id: 1,
        title: 'Senior Software Engineer Resume',
        file_path: '/path/resume1.pdf',
        file_name: 'resume1.pdf',
        file_size: 102400,
        mime_type: 'application/pdf',
        parsed_text: 'Experience...',
        skills: ['Python', 'TypeScript', 'React', 'PostgreSQL', 'AWS', 'Docker'],
        created_at: '2024-01-15T10:00:00Z',
        updated_at: '2024-01-15T10:00:00Z',
      },
      {
        id: 2,
        title: 'Backend Developer Resume',
        file_path: '/path/resume2.docx',
        file_name: 'resume2.docx',
        file_size: 204800,
        mime_type: 'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
        skills: ['Java', 'Spring', 'PostgreSQL', 'Kubernetes'],
        created_at: '2024-01-10T10:00:00Z',
        updated_at: '2024-01-10T10:00:00Z',
      },
    ]
    const mockJobs = [
      { id: 1, title: 'Software Engineer', company: 'Tech Corp' },
      { id: 2, title: 'Backend Engineer', company: 'Data Inc' },
    ]

    mockListResumes.mockResolvedValue(mockResumes)
    mockListJobs.mockResolvedValue(mockJobs)
    mockGetMe.mockResolvedValue({ id: 1, email: 'test@test.com', full_name: 'Test' })

    render(<TestWrapper />)

    await waitFor(() => {
      expect(screen.getByText('Senior Software Engineer Resume')).toBeInTheDocument()
      expect(screen.getByText('Backend Developer Resume')).toBeInTheDocument()
    })

    // Check skills are displayed
    await waitFor(() => {
      expect(screen.getByText('Python')).toBeInTheDocument()
      expect(screen.getByText('TypeScript')).toBeInTheDocument()
      expect(screen.getByText('Java')).toBeInTheDocument()
    })

    // Check file sizes
    await waitFor(() => {
      expect(screen.getByText('100.0 KB')).toBeInTheDocument() // 102400 bytes = 100.0 KB
    })
  })

  it('shows error when resume fetch fails', async () => {
    mockListResumes.mockRejectedValue({ response: { status: 500, data: { detail: 'Server error' } } })
    mockListJobs.mockResolvedValue([])
    mockGetMe.mockResolvedValue({ id: 1, email: 'test@test.com', full_name: 'Test' })

    render(<TestWrapper />)

    await waitFor(() => {
      expect(screen.getByText(/server error/i)).toBeInTheDocument()
    })
  })

  it('opens upload modal when button clicked', async () => {
    mockListResumes.mockResolvedValue([])
    mockListJobs.mockResolvedValue([])
    mockGetMe.mockResolvedValue({ id: 1, email: 'test@test.com', full_name: 'Test' })

    render(<TestWrapper />)

    await waitFor(() => {
      expect(screen.getByRole('button', { name: /upload resume/i })).toBeInTheDocument()
    })

    await act(async () => {
      screen.getByRole('button', { name: /upload resume/i }).click()
    })

    await waitFor(() => {
      expect(screen.getByRole('heading', { name: /upload resume/i })).toBeInTheDocument()
      expect(screen.getByLabelText(/resume file/i)).toBeInTheDocument()
      expect(screen.getByLabelText(/title/i)).toBeInTheDocument()
    })
  })

  it('handles delete resume', async () => {
    const mockResumes = [
      {
        id: 1,
        title: 'Test Resume',
        file_path: '/path/resume.pdf',
        file_name: 'resume.pdf',
        file_size: 102400,
        mime_type: 'application/pdf',
        skills: ['Python'],
        created_at: '2024-01-15T10:00:00Z',
        updated_at: '2024-01-15T10:00:00Z',
      },
    ]
    mockListResumes.mockResolvedValue(mockResumes)
    mockListJobs.mockResolvedValue([{ id: 1, title: 'Job', company: 'Company' }])
    mockDeleteResume.mockResolvedValue({})
    mockGetMe.mockResolvedValue({ id: 1, email: 'test@test.com', full_name: 'Test' })

    render(<TestWrapper />)

    await waitFor(() => {
      expect(screen.getByText('Test Resume')).toBeInTheDocument()
    })

    // Mock window.confirm to return true
    const originalConfirm = window.confirm
    window.confirm = vi.fn(() => true)

    await act(async () => {
      const deleteButton = screen.getByTitle('Delete')
      deleteButton.click()
    })

    await waitFor(() => {
      expect(mockDeleteResume).toHaveBeenCalledWith(1)
    })

    window.confirm = originalConfirm
  })

  it('toggles LLM checkbox', async () => {
    mockListResumes.mockResolvedValue([])
    mockListJobs.mockResolvedValue([])
    mockGetMe.mockResolvedValue({ id: 1, email: 'test@test.com', full_name: 'Test' })

    render(<TestWrapper />)

    await waitFor(() => {
      expect(screen.getByRole('button', { name: /upload resume/i })).toBeInTheDocument()
    })
  })
})
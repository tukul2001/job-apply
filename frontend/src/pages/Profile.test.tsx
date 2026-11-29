import { render, screen, waitFor, act } from '@testing-library/react'
import { vi, describe, it, expect, beforeEach } from 'vitest'
import { AuthProvider } from '../contexts/AuthContext'
import Profile from './Profile'
import { BrowserRouter } from 'react-router-dom'

// Use vi.hoisted to define mock functions before vi.mock
const { mockGetProfile, mockUpdateProfile, mockGetMe } = vi.hoisted(() => ({
  mockGetProfile: vi.fn(),
  mockUpdateProfile: vi.fn(),
  mockGetMe: vi.fn(),
}))

// Mock the entire api module - profileApi is an alias to the api instance
vi.mock('../services/api', () => ({
  api: {
    getProfile: mockGetProfile,
    updateProfile: mockUpdateProfile,
    getMe: mockGetMe,
    setTokens: vi.fn(),
    clearTokens: vi.fn(),
  },
  profileApi: {
    getProfile: mockGetProfile,
    updateProfile: mockUpdateProfile,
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
        <Profile />
      </BrowserRouter>
    </AuthProvider>
  )
}

describe('Profile Page', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    localStorage.clear()
  })

  it('renders loading state initially', async () => {
    // Use a promise that doesn't resolve immediately to test loading state
    let resolveProfile: (value: any) => void
    const profilePromise = new Promise((resolve) => {
      resolveProfile = resolve
    })
    mockGetProfile.mockReturnValue(profilePromise)
    mockGetMe.mockResolvedValue({ id: 1, email: 'test@test.com', full_name: 'Test' })

    await act(async () => {
      render(<TestWrapper />)
    })

    // Loading spinner should be visible while promise is pending
    await waitFor(() => {
      expect(screen.getByTestId('loading')).toBeInTheDocument()
    })

    // Resolve the promise
    await act(async () => {
      resolveProfile!({ data: null })
    })

    await waitFor(() => {
      expect(screen.queryByTestId('loading')).not.toBeInTheDocument()
    })
  })

  it('renders profile form when loaded', async () => {
    const mockProfile = {
      id: 1,
      email: 'test@test.com',
      full_name: 'Test User',
      headline: 'Software Engineer',
      location: 'San Francisco, CA',
      remote_ok: true,
      phone: '+1-555-123-4567',
      linkedin_url: 'https://linkedin.com/in/test',
      github_url: 'https://github.com/test',
      portfolio_url: 'https://test.com',
      years_experience: 5,
      desired_roles: ['Software Engineer', 'Backend Engineer'],
      desired_locations: ['San Francisco', 'Remote'],
      skills: ['Python', 'TypeScript', 'React'],
      salary_min: 120000,
      salary_max: 180000,
      currency: 'USD',
      notice_period_weeks: 2,
      summary: 'Experienced engineer',
      work_auth: 'US Citizen',
      created_at: '2024-01-01T00:00:00Z',
      updated_at: '2024-01-01T00:00:00Z',
    }
    mockGetProfile.mockResolvedValue({ data: mockProfile })
    mockGetMe.mockResolvedValue({ id: 1, email: 'test@test.com', full_name: 'Test' })

    render(<TestWrapper />)

    // Wait for the mock to be called
    await waitFor(() => {
      expect(mockGetProfile).toHaveBeenCalled()
    })

    // Wait for the form to be loaded with data - wait for actual form values
    await waitFor(() => {
      expect(screen.getByLabelText('Full Name')).toHaveValue('Test User')
    })

    expect(screen.getByLabelText('Headline')).toHaveValue('Software Engineer')
    expect(screen.getByLabelText('Location')).toHaveValue('San Francisco, CA')
  })

  it('shows error when profile fetch fails with 500', async () => {
    mockGetProfile.mockRejectedValue({ response: { status: 500, data: { detail: 'Server error' } } })
    mockGetMe.mockResolvedValue({ id: 1, email: 'test@test.com', full_name: 'Test' })

    render(<TestWrapper />)

    await waitFor(() => {
      expect(screen.getByText(/server error/i)).toBeInTheDocument()
    })
  })

  it('submits profile update', async () => {
    const mockProfile = {
      id: 1,
      email: 'test@test.com',
      full_name: 'Test User',
      headline: 'Software Engineer',
      location: 'San Francisco, CA',
      remote_ok: true,
      phone: '',
      linkedin_url: '',
      github_url: '',
      portfolio_url: '',
      years_experience: 5,
      desired_roles: ['Software Engineer'],
      desired_locations: ['San Francisco'],
      skills: ['Python'],
      salary_min: 120000,
      salary_max: 180000,
      currency: 'USD',
      notice_period_weeks: 2,
      summary: 'Experienced engineer',
      work_auth: 'US Citizen',
      created_at: '2024-01-01T00:00:00Z',
      updated_at: '2024-01-01T00:00:00Z',
    }
    mockGetProfile.mockResolvedValue({ data: mockProfile })
    mockUpdateProfile.mockResolvedValue(mockProfile)
    mockGetMe.mockResolvedValue({ id: 1, email: 'test@test.com', full_name: 'Test' })

    render(<TestWrapper />)

    // Wait for form to load
    await waitFor(() => {
      expect(mockGetProfile).toHaveBeenCalled()
    })
    await waitFor(() => {
      expect(screen.getByLabelText('Full Name')).toHaveValue('Test User')
    })

    // Update name
    const nameInput = screen.getByLabelText('Full Name') as HTMLInputElement
    await act(async () => {
      nameInput.focus()
      nameInput.value = 'Updated User'
      nameInput.dispatchEvent(new Event('change', { bubbles: true }))
    })

    // Submit
    const saveButton = screen.getByRole('button', { name: /save profile/i })
    await act(async () => {
      saveButton.click()
    })

    await waitFor(() => {
      expect(mockUpdateProfile).toHaveBeenCalled()
    })
  })
})
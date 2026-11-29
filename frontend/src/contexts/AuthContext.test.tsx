import { render, screen, waitFor, act } from '@testing-library/react'
import { AuthProvider, useAuth } from './AuthContext'
import { vi, describe, it, expect, beforeEach } from 'vitest'
import { mockGet, mockPost } from '../test/setup'

function TestComponent() {
  const { user, isAuthenticated, loading, login, logout } = useAuth()
  return (
    <div>
      <div data-testid="loading">{loading ? 'true' : 'false'}</div>
      <div data-testid="authenticated">{isAuthenticated ? 'true' : 'false'}</div>
      <div data-testid="user">{user?.email || 'none'}</div>
      <button onClick={() => login({ email: 'test@test.com', password: 'password' })} data-testid="login-btn">Login</button>
      <button onClick={logout} data-testid="logout-btn">Logout</button>
    </div>
  )
}

describe('AuthContext', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    localStorage.clear()
  })

  it('provides initial unauthenticated state (loading completes)', async () => {
    render(
      <AuthProvider>
        <TestComponent />
      </AuthProvider>
    )

    // In jsdom, useEffect runs synchronously so loading becomes false immediately
    // Wait for the effect to complete
    await waitFor(() => {
      expect(screen.getByTestId('loading')).toHaveTextContent('false')
    })
    expect(screen.getByTestId('authenticated')).toHaveTextContent('false')
    expect(screen.getByTestId('user')).toHaveTextContent('none')
  })

  it('loads stored auth on mount', async () => {
    const storedTokens = { access_token: 'test-token', token_type: 'bearer' }
    const storedUser = { id: 1, email: 'test@test.com', full_name: 'Test' }
    vi.spyOn(localStorage, 'getItem').mockImplementation((key) => {
      if (key === 'auth_tokens') return JSON.stringify(storedTokens)
      if (key === 'auth_user') return JSON.stringify(storedUser)
      return null
    })

    mockGet.mockResolvedValue({ data: storedUser })

    render(
      <AuthProvider>
        <TestComponent />
      </AuthProvider>
    )

    await waitFor(() => {
      expect(screen.getByTestId('loading')).toHaveTextContent('false')
      expect(screen.getByTestId('authenticated')).toHaveTextContent('true')
      expect(screen.getByTestId('user')).toHaveTextContent('test@test.com')
    })
  })

  it('login stores tokens and user', async () => {
    const tokens = { access_token: 'new-token', token_type: 'bearer' }
    const user = { id: 2, email: 'new@test.com', full_name: 'New User' }

    mockPost.mockResolvedValue({ data: tokens })
    mockGet.mockResolvedValue({ data: user })

    render(
      <AuthProvider>
        <TestComponent />
      </AuthProvider>
    )

    await waitFor(() => {
      expect(screen.getByTestId('loading')).toHaveTextContent('false')
    })

    await act(async () => {
      screen.getByTestId('login-btn').click()
    })

    await waitFor(() => {
      expect(localStorage.setItem).toHaveBeenCalledWith('auth_tokens', JSON.stringify(tokens))
      expect(localStorage.setItem).toHaveBeenCalledWith('auth_user', JSON.stringify(user))
      expect(screen.getByTestId('authenticated')).toHaveTextContent('true')
      expect(screen.getByTestId('user')).toHaveTextContent('new@test.com')
    })
  })

  it('logout clears storage and state', async () => {
    const tokens = { access_token: 'test-token', token_type: 'bearer' }
    const user = { id: 1, email: 'test@test.com', full_name: 'Test' }
    vi.spyOn(localStorage, 'getItem').mockImplementation((key) => {
      if (key === 'auth_tokens') return JSON.stringify(tokens)
      if (key === 'auth_user') return JSON.stringify(user)
      return null
    })

    mockGet.mockResolvedValue({ data: user })

    render(
      <AuthProvider>
        <TestComponent />
      </AuthProvider>
    )

    await waitFor(() => {
      expect(screen.getByTestId('authenticated')).toHaveTextContent('true')
    })

    await act(async () => {
      screen.getByTestId('logout-btn').click()
    })

    expect(localStorage.removeItem).toHaveBeenCalledWith('auth_tokens')
    expect(localStorage.removeItem).toHaveBeenCalledWith('auth_user')
    expect(screen.getByTestId('authenticated')).toHaveTextContent('false')
    expect(screen.getByTestId('user')).toHaveTextContent('none')
  })
})
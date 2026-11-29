import React, { createContext, useContext, useState, useEffect, useCallback } from 'react'
import type { AuthState, User, AuthTokens, LoginCredentials, RegisterData } from '../types/auth'
import { authApi } from '../services/api'

interface AuthContextType extends AuthState {
  login: (credentials: LoginCredentials) => Promise<void>
  register: (data: RegisterData) => Promise<void>
  logout: () => void
  refreshUser: () => Promise<void>
}

const AuthContext = createContext<AuthContextType | undefined>(undefined)

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [state, setState] = useState<AuthState>({
    user: null,
    tokens: null,
    isAuthenticated: false,
    loading: true,
  })

  const loadStoredAuth = useCallback(() => {
    const storedTokens = localStorage.getItem('auth_tokens')
    const storedUser = localStorage.getItem('auth_user')
    if (storedTokens && storedUser) {
      try {
        const tokens = JSON.parse(storedTokens) as AuthTokens
        const user = JSON.parse(storedUser) as User
        setState({ user, tokens, isAuthenticated: true, loading: false })
        authApi.setTokens(tokens)
      } catch (err) {
        console.error('[AuthContext] Error parsing auth data:', err)
        localStorage.removeItem('auth_tokens')
        localStorage.removeItem('auth_user')
        setState(prev => ({ ...prev, loading: false }))
      }
    } else {
      setState(prev => ({ ...prev, loading: false }))
    }
  }, [])

  useEffect(() => {
    loadStoredAuth()
  }, [loadStoredAuth])

  const login = async (credentials: LoginCredentials) => {
    const response = await authApi.login(credentials)
    const tokens = { access_token: response.access_token, token_type: response.token_type }
    // Set tokens BEFORE calling getMe() so the API client has auth for the request
    authApi.setTokens(tokens)
    const user = await authApi.getMe()
    localStorage.setItem('auth_tokens', JSON.stringify(tokens))
    localStorage.setItem('auth_user', JSON.stringify(user))
    setState({ user, tokens, isAuthenticated: true, loading: false })
  }

  const register = async (data: RegisterData) => {
    await authApi.register(data)
    // Login with just email and password
    await login({ email: data.email, password: data.password })
  }

  const logout = () => {
    localStorage.removeItem('auth_tokens')
    localStorage.removeItem('auth_user')
    authApi.clearTokens()
    setState({ user: null, tokens: null, isAuthenticated: false, loading: false })
  }

  const refreshUser = async () => {
    if (!state.tokens) return
    try {
      const user = await authApi.getMe()
      localStorage.setItem('auth_user', JSON.stringify(user))
      setState(prev => ({ ...prev, user }))
    } catch {
      logout()
    }
  }

  return (
    <AuthContext.Provider value={{ ...state, login, register, logout, refreshUser }}>
      {children}
    </AuthContext.Provider>
  )
}

export function useAuth() {
  const context = useContext(AuthContext)
  if (!context) {
    throw new Error('useAuth must be used within an AuthProvider')
  }
  return context
}
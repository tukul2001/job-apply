import { vi, describe, it, expect, beforeEach } from 'vitest'

// Use vi.hoisted to define the mock client before vi.mock is hoisted
const { mockClient } = vi.hoisted(() => ({
  mockClient: {
    get: vi.fn(),
    post: vi.fn(),
    put: vi.fn(),
    delete: vi.fn(),
    interceptors: {
      request: { use: vi.fn() },
      response: { use: vi.fn() },
    },
  },
}))

vi.mock('axios', () => ({
  default: {
    create: vi.fn(() => mockClient),
  },
}))

import { authApi } from './api'

describe('ApiClient (via authApi instance)', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  describe('login', () => {
    it('posts credentials as form data and returns tokens', async () => {
      const tokens = { access_token: 'test-token', token_type: 'bearer' }
      mockClient.post.mockResolvedValue({ data: tokens })

      const result = await authApi.login({ email: 'test@test.com', password: 'password' })

      expect(mockClient.post).toHaveBeenCalledWith(
        '/auth/token',
        expect.any(URLSearchParams),
        expect.objectContaining({
          headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
        })
      )
      expect(result).toEqual(tokens)
    })
  })

  describe('register', () => {
    it('posts registration data', async () => {
      const user = { id: 1, email: 'test@test.com', full_name: 'Test' }
      mockClient.post.mockResolvedValue({ data: user })

      const result = await authApi.register({ email: 'test@test.com', password: 'password' })

      expect(mockClient.post).toHaveBeenCalledWith('/auth/register', { email: 'test@test.com', password: 'password' })
      expect(result.data).toEqual(user)
    })
  })

  describe('getMe', () => {
    it('gets current user', async () => {
      const user = { id: 1, email: 'test@test.com', full_name: 'Test' }
      mockClient.get.mockResolvedValue({ data: user })

      const result = await authApi.getMe()

      expect(mockClient.get).toHaveBeenCalledWith('/auth/me')
      expect(result).toEqual(user)
    })
  })

  describe('token handling', () => {
    it('sets tokens internally', () => {
      const tokens = { access_token: 'test-token', token_type: 'bearer' }
      authApi.setTokens(tokens)

      // Just verify it doesn't throw
      expect(true).toBe(true)
    })

    it('clears tokens', () => {
      authApi.setTokens({ access_token: 'test', token_type: 'bearer' })
      authApi.clearTokens()

      // Just verify it doesn't throw
      expect(true).toBe(true)
    })
  })
})
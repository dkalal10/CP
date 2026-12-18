import { useCallback, useRef, useState, type ReactNode } from 'react'
import { AuthContext, type Session, type User } from './auth-context'

function backendFetch(path: string, token: string | null, init: RequestInit = {}) {
  if (!/^\/(?:auth|devices|analytics|alerts)(?:\/|\?|$)/.test(path)) {
    throw new Error('Invalid backend path')
  }
  const headers = new Headers(init.headers)
  if (token) headers.set('Authorization', `Bearer ${token}`)
  return fetch(path, { ...init, headers })
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [session, setSession] = useState<Session | null>(null)
  const currentToken = useRef<string | null>(null)
  const generation = useRef(0)
  const logout = useCallback(() => {
    generation.current += 1
    currentToken.current = null
    setSession(null)
  }, [])
  const login = useCallback(async (username: string, password: string) => {
    const attempt = ++generation.current
    const response = await backendFetch('/auth/login', null, {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ username, password }),
    })
    if (!response.ok) throw new Error('Unable to sign in. Check your credentials.')
    const result = await response.json() as { access_token: string }
    const profile = await backendFetch('/auth/me', result.access_token)
    if (!profile.ok) throw new Error('Unable to sign in. Check your credentials.')
    const user = await profile.json() as User
    if (attempt === generation.current) {
      currentToken.current = result.access_token
      setSession({ token: result.access_token, user })
    }
  }, [])
  const request = useCallback(async (path: string, init?: RequestInit) => {
    const token = currentToken.current
    if (!token) throw new Error('Sign in required.')
    const response = await backendFetch(path, token, init)
    if (response.status === 401 && currentToken.current === token) logout()
    return response
  }, [logout])
  return <AuthContext.Provider value={{ session, login, logout, request }}>{children}</AuthContext.Provider>
}

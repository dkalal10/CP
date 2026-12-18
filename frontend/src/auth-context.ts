import { createContext, useContext } from 'react'

export type User = { username: string; role: 'admin' | 'viewer'; is_active: boolean; created_at: string }
export type Session = { token: string; user: User }
export type Auth = {
  session: Session | null
  login: (username: string, password: string) => Promise<void>
  logout: () => void
  request: (path: string, init?: RequestInit) => Promise<Response>
}

export const AuthContext = createContext<Auth | null>(null)

export function useAuth() {
  const context = useContext(AuthContext)
  if (!context) throw new Error('AuthProvider is required')
  return context
}

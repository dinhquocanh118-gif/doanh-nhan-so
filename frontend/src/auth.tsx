import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from 'react'
import { api, getToken, getUsername, saveSession, setExpiredHandler } from './api'
import type { OrgSummary, Session } from './types'

interface Auth {
  token: string
  username: string
  isAdmin: boolean
  signIn: (mode: 'login' | 'register', username: string, password: string) => Promise<void>
  signOut: () => void
}

const AuthContext = createContext<Auth | null>(null)

export function useAuth() {
  const ctx = useContext(AuthContext)
  if (!ctx) throw new Error('useAuth phải nằm trong AuthProvider')
  return ctx
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [token, setToken] = useState(getToken)
  const [username, setUsername] = useState(getUsername)
  const [isAdmin, setIsAdmin] = useState(false)

  const signOut = useCallback(() => {
    saveSession(null)
    setToken('')
    setUsername('')
    setIsAdmin(false)
  }, [])

  useEffect(() => {
    setExpiredHandler(signOut)
    return () => setExpiredHandler(null)
  }, [signOut])

  useEffect(() => {
    if (!token) return
    api<OrgSummary[]>('/organizations/mine')
      .then((orgs) => setIsAdmin(orgs.length > 0))
      .catch(() => setIsAdmin(false))
  }, [token])

  const signIn = useCallback(async (mode: 'login' | 'register', user: string, password: string) => {
    const session = await api<Session>(mode === 'register' ? '/auth/register' : '/auth/login', {
      method: 'POST',
      auth: false,
      body: { username: user, password },
    })
    saveSession(session)
    setToken(session.token)
    setUsername(session.username)
  }, [])

  const value = useMemo(
    () => ({ token, username, isAdmin, signIn, signOut }),
    [token, username, isAdmin, signIn, signOut],
  )
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

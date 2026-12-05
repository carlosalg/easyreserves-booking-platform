import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from 'react'
import type { Account } from '../lib/types'

const STORAGE_KEY = 'easyreserves.session.v1'

interface SessionValue {
  user: Account | null
  setSession: (user: Account) => void
  updateSession: (user: Account) => void
  clearSession: () => void
}

const SessionContext = createContext<SessionValue | null>(null)

function readStoredSession(): Account | null {
  try {
    const raw = window.localStorage.getItem(STORAGE_KEY)
    if (!raw) return null
    const parsed: unknown = JSON.parse(raw)
    if (
      typeof parsed === 'object' &&
      parsed !== null &&
      'id' in parsed &&
      'email' in parsed &&
      'role' in parsed &&
      typeof (parsed as Account).id === 'string' &&
      typeof (parsed as Account).email === 'string' &&
      ((parsed as Account).role === 'CLIENT' || (parsed as Account).role === 'COMPANY')
    ) {
      return parsed as Account
    }
    return null
  } catch {
    return null
  }
}

export function SessionProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<Account | null>(readStoredSession)

  useEffect(() => {
    try {
      if (user) {
        window.localStorage.setItem(STORAGE_KEY, JSON.stringify(user))
      } else {
        window.localStorage.removeItem(STORAGE_KEY)
      }
    } catch {
      // El almacenamiento local puede estar bloqueado; la sesión sigue en memoria.
    }
  }, [user])

  const setSession = useCallback((account: Account) => setUser(account), [])
  const updateSession = useCallback((account: Account) => setUser(account), [])
  const clearSession = useCallback(() => setUser(null), [])

  const value = useMemo(
    () => ({ user, setSession, updateSession, clearSession }),
    [user, setSession, updateSession, clearSession],
  )

  return <SessionContext.Provider value={value}>{children}</SessionContext.Provider>
}

export function useSession(): SessionValue {
  const context = useContext(SessionContext)
  if (!context) throw new Error('useSession debe usarse dentro de SessionProvider')
  return context
}

export function safeNextPath(value: string | null, fallback: string): string {
  if (!value) return fallback
  if (!value.startsWith('/') || value.startsWith('//')) return fallback
  return value
}

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from 'react'
import { api, configureApiAuth } from '../lib/api'
import { authConfig, authConfigError, isLocalAuth } from '../lib/auth-config'
import {
  beginLogin,
  clearLocalSession,
  completeLogin,
  getPendingIdentity,
  getToken as getCognitoToken,
  getIdToken as getCognitoIdToken,
  isCognitoConfigured,
  logout as cognitoLogout,
  refreshTokens,
  restoreSession,
  type CognitoLoginProvider,
} from '../lib/cognito'
import {
  clearLocalToken,
  readLocalToken,
  storeLocalToken,
} from '../lib/local-auth'
import { ApiError, errorMessage } from '../lib/errors'
import type {
  Account,
  LocalIdentity,
  LocalIdentityKey,
  ProfilePayload,
  Role,
} from '../lib/types'

export type AuthStatus =
  | 'loading'
  | 'anonymous'
  | 'authenticated'
  | 'needs-profile'
  | 'unconfigured'
  | 'error'

interface CallbackResult {
  status: 'authenticated' | 'needs-profile'
  returnTo: string
}

interface SessionValue {
  user: Account | null
  status: AuthStatus
  error: string | null
  pendingRole: Role | null
  provider: 'local' | 'cognito'
  localIdentities: LocalIdentity[]
  login: (
    returnTo?: string,
    provider?: CognitoLoginProvider,
  ) => Promise<void>
  loginLocal: (identity: LocalIdentityKey) => Promise<void>
  logout: () => void
  clearSession: () => void
  updateSession: (account: Account) => void
  completeProfile: (payload: ProfilePayload) => Promise<Account>
  handleCallback: () => Promise<CallbackResult>
  refreshAccount: () => Promise<void>
}

const SessionContext = createContext<SessionValue | null>(null)

configureApiAuth({
  getToken: async () =>
    isLocalAuth ? readLocalToken() : await getCognitoToken(),
  getIdToken: async () =>
    isLocalAuth ? null : await getCognitoIdToken(),
  refreshToken: async () =>
    isLocalAuth ? null : (await refreshTokens())?.accessToken ?? null,
  onUnauthorized: () => {
    window.dispatchEvent(new Event('easyreserves:auth-expired'))
  },
})

export function SessionProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<Account | null>(null)
  const [status, setStatus] = useState<AuthStatus>('loading')
  const [error, setError] = useState<string | null>(null)
  const [pendingRole, setPendingRole] = useState<Role | null>(null)
  const [localIdentities, setLocalIdentities] = useState<LocalIdentity[]>([])

  const loadAccount = useCallback(async () => {
    const account = await api.getMe()
    setUser(account)
    setPendingRole(account.role)
    setStatus('authenticated')
    setError(null)
  }, [])

  useEffect(() => {
    if (authConfigError) {
      setError(authConfigError)
      setStatus('error')
      return
    }

    if (isLocalAuth) {
      let active = true
      void (async () => {
        try {
          const identities = await api.localIdentities()
          if (!active) return
          setLocalIdentities(identities)

          const token = readLocalToken()
          if (!token) {
            setStatus('anonymous')
            return
          }

          try {
            const account = await api.getMe()
            if (!active) return
            setUser(account)
            setPendingRole(account.role)
            setStatus('authenticated')
          } catch (caught) {
            if (!active) return
            if (caught instanceof ApiError && caught.status === 401) {
              clearLocalToken()
              setStatus('anonymous')
              return
            }
            if (caught instanceof ApiError && caught.status === 404) {
              setError('El perfil local no existe. Reinicia el backend local para cargar los datos.')
              setStatus('error')
              return
            }
            setError(errorMessage(caught))
            setStatus('error')
          }
        } catch (caught) {
          if (!active) return
          setError(errorMessage(caught))
          setStatus('error')
        }
      })()

      return () => {
        active = false
      }
    }

    if (!isCognitoConfigured) {
      setStatus('unconfigured')
      return
    }

    let active = true
    void (async () => {
      const restored = await restoreSession()
      if (!active) return
      if (!restored) {
        setStatus('anonymous')
        return
      }

      try {
        const account = await api.getMe()
        if (!active) return
        setUser(account)
        setPendingRole(account.role)
        setStatus('authenticated')
      } catch (caught) {
        if (!active) return
        if (caught instanceof ApiError && caught.status === 404) {
          setPendingRole(getPendingIdentity()?.role ?? null)
          setStatus('needs-profile')
          return
        }
        if (caught instanceof ApiError && caught.status === 401) {
          clearLocalSession()
          setStatus('anonymous')
          return
        }
        setError(errorMessage(caught))
        setStatus('error')
      }
    })()

    return () => {
      active = false
    }
  }, [])

  useEffect(() => {
    const handler = () => {
      clearLocalSession()
      clearLocalToken()
      setUser(null)
      setPendingRole(null)
      setStatus('anonymous')
    }
    window.addEventListener('easyreserves:auth-expired', handler)
    return () => window.removeEventListener('easyreserves:auth-expired', handler)
  }, [])

  const login = useCallback(
    async (
      returnTo = '/panel',
      provider: CognitoLoginProvider = 'cognito',
    ) => {
      if (isLocalAuth) return
      setError(null)
      try {
        await beginLogin(returnTo, provider)
      } catch (caught) {
        setError(errorMessage(caught))
        setStatus('error')
      }
    },
    [],
  )

  const loginLocal = useCallback(async (identity: LocalIdentityKey) => {
    setError(null)
    try {
      const response = await api.localLogin(identity)
      storeLocalToken(response.access_token)
      const account = await api.getMe()
      setUser(account)
      setPendingRole(account.role)
      setStatus('authenticated')
    } catch (caught) {
      clearLocalToken()
      setError(errorMessage(caught))
      setStatus('error')
      throw caught
    }
  }, [])

  const logout = useCallback(() => {
    setUser(null)
    setPendingRole(null)
    setStatus('anonymous')
    if (isLocalAuth) {
      clearLocalToken()
      clearLocalSession()
      return
    }
    cognitoLogout()
  }, [])

  const clearSession = useCallback(() => {
    logout()
  }, [logout])

  const updateSession = useCallback((account: Account) => {
    setUser(account)
    setPendingRole(account.role)
  }, [])

  const completeProfile = useCallback(async (payload: ProfilePayload) => {
    const account = await api.createProfile(payload)
    setUser(account)
    setPendingRole(account.role)
    setStatus('authenticated')
    setError(null)
    return account
  }, [])

  const handleCallback = useCallback(async (): Promise<CallbackResult> => {
    if (isLocalAuth || authConfigError) {
      throw new Error('El callback de Cognito no está disponible en este ambiente.')
    }
    const returnTo = await completeLogin()
    try {
      const account = await api.getMe()
      setUser(account)
      setPendingRole(account.role)
      setStatus('authenticated')
      setError(null)
      return { status: 'authenticated', returnTo }
    } catch (caught) {
      if (caught instanceof ApiError && caught.status === 404) {
        setPendingRole(getPendingIdentity()?.role ?? null)
        setStatus('needs-profile')
        return { status: 'needs-profile', returnTo }
      }
      // El callback ya obtuvo tokens, pero el perfil no quedó utilizable
      // (por ejemplo, 403 sin grupo o 409 por correo en otra cuenta).
      // No se conserva una sesión a medias.
      clearLocalSession()
      throw caught
    }
  }, [])

  const refreshAccount = useCallback(async () => {
    try {
      await loadAccount()
    } catch (caught) {
      if (caught instanceof ApiError && caught.status === 404) {
        setPendingRole(getPendingIdentity()?.role ?? null)
        setStatus('needs-profile')
        return
      }
      if (caught instanceof ApiError && caught.status === 401) {
        clearLocalSession()
        clearLocalToken()
        setStatus('anonymous')
        return
      }
      setError(errorMessage(caught))
      setStatus('error')
    }
  }, [loadAccount])

  const value = useMemo(
    () => ({
      user,
      status,
      error,
      pendingRole,
      provider: authConfig.provider,
      localIdentities,
      login,
      loginLocal,
      logout,
      clearSession,
      updateSession,
      completeProfile,
      handleCallback,
      refreshAccount,
    }),
    [
      user,
      status,
      error,
      pendingRole,
      localIdentities,
      login,
      loginLocal,
      logout,
      clearSession,
      updateSession,
      completeProfile,
      handleCallback,
      refreshAccount,
    ],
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

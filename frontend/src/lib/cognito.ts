import {
  buildAuthorizeUrl,
  codeChallenge,
  decodeJwtPayload,
  generateNonce,
  isGoogleLoginFlagEnabled,
  randomString,
  validateIdTokenNonce,
} from './oidc'
import type { Role } from './types'

const env = import.meta.env

const rawDomain = (env.VITE_COGNITO_DOMAIN ?? '').trim().replace(/\/+$/, '')
const domain = rawDomain
  ? rawDomain.startsWith('http')
    ? rawDomain
    : `https://${rawDomain}`
  : ''

const redirectUri =
  env.VITE_COGNITO_REDIRECT_URI?.trim() ||
  `${window.location.origin}/auth/callback`
const logoutUri =
  env.VITE_COGNITO_LOGOUT_URI?.trim() || `${window.location.origin}/`
const scopes = env.VITE_COGNITO_SCOPES?.trim() || 'openid email profile'
const googleEnabled = isGoogleLoginFlagEnabled(env.VITE_COGNITO_GOOGLE_ENABLED)

export const cognitoConfig = {
  region: (env.VITE_COGNITO_REGION ?? '').trim(),
  userPoolId: (env.VITE_COGNITO_USER_POOL_ID ?? '').trim(),
  clientId: (env.VITE_COGNITO_CLIENT_ID ?? '').trim(),
  domain,
  redirectUri,
  logoutUri,
  scopes,
  googleEnabled,
} as const

export const isCognitoConfigured = Boolean(
  cognitoConfig.region &&
    cognitoConfig.userPoolId &&
    cognitoConfig.clientId &&
    cognitoConfig.domain,
)

// El botón de Google solo se muestra cuando el frontend sabe que el proveedor
// fue habilitado en Cognito. La bandera no autoriza nada: Cognito y el backend
// siguen validando el flujo y los tokens.
export const isGoogleAuthEnabled = Boolean(
  isCognitoConfigured && cognitoConfig.googleEnabled,
)

export type CognitoLoginProvider = 'cognito' | 'google'

const REFRESH_TOKEN_KEY = 'easyreserves.auth.refresh.v1'
const OAUTH_STATE_KEY = 'easyreserves.auth.oauth.v1'

interface TokenResponse {
  access_token: string
  id_token: string
  refresh_token?: string
  expires_in?: number
  token_type?: string
}

interface TokenSet {
  accessToken: string
  idToken: string
  refreshToken: string | null
  expiresAt: number
}

interface OAuthState {
  state: string
  verifier: string
  returnTo: string
  nonce: string
}

export interface PendingIdentity {
  role: Role | null
  email: string | null
  name: string | null
}

let tokens: TokenSet | null = null

export class CognitoAuthError extends Error {
  constructor(message: string) {
    super(message)
    this.name = 'CognitoAuthError'
  }
}

function readSession(key: string): string | null {
  try {
    return window.sessionStorage.getItem(key)
  } catch {
    return null
  }
}

function writeSession(key: string, value: string): void {
  try {
    window.sessionStorage.setItem(key, value)
  } catch {
    // La sesión sigue en memoria si el navegador bloquea sessionStorage.
  }
}

function removeSession(key: string): void {
  try {
    window.sessionStorage.removeItem(key)
  } catch {
    // No hay nada que limpiar si el almacenamiento está bloqueado.
  }
}

function tokenEndpoint(): string {
  return `${cognitoConfig.domain}/oauth2/token`
}

function storeTokens(data: TokenResponse, previousRefresh?: string | null): TokenSet {
  const refreshToken = data.refresh_token ?? previousRefresh ?? null
  tokens = {
    accessToken: data.access_token,
    idToken: data.id_token,
    refreshToken,
    expiresAt: Date.now() + (data.expires_in ?? 3600) * 1000,
  }
  if (refreshToken) writeSession(REFRESH_TOKEN_KEY, refreshToken)
  else removeSession(REFRESH_TOKEN_KEY)
  return tokens
}

async function requestTokens(body: URLSearchParams): Promise<TokenResponse> {
  let response: Response
  try {
    response = await fetch(tokenEndpoint(), {
      method: 'POST',
      headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
      body,
    })
  } catch {
    throw new CognitoAuthError(
      'No pudimos conectar con Cognito. Revisa la configuración del dominio.',
    )
  }

  const payload = (await response.json().catch(() => null)) as
    | (TokenResponse & { error?: string; error_description?: string })
    | null
  if (!response.ok || !payload?.access_token || !payload.id_token) {
    throw new CognitoAuthError(
      payload?.error_description ??
        payload?.error ??
        'Cognito rechazó la autenticación.',
    )
  }
  return payload as TokenResponse
}

export async function beginLogin(
  returnTo: string,
  provider: CognitoLoginProvider = 'cognito',
): Promise<void> {
  if (!isCognitoConfigured) {
    throw new CognitoAuthError('Cognito no está configurado en este frontend.')
  }
  if (provider === 'google' && !isGoogleAuthEnabled) {
    throw new CognitoAuthError(
      'El inicio de sesión con Google no está habilitado en este ambiente.',
    )
  }

  const state = randomString(24)
  const verifier = randomString(64)
  const nonce = generateNonce()
  const challenge = await codeChallenge(verifier)
  const saved: OAuthState = { state, verifier, returnTo, nonce }
  writeSession(OAUTH_STATE_KEY, JSON.stringify(saved))

  const url = buildAuthorizeUrl({
    domain: cognitoConfig.domain,
    clientId: cognitoConfig.clientId,
    scopes: cognitoConfig.scopes,
    redirectUri: cognitoConfig.redirectUri,
    state,
    nonce,
    codeChallenge: challenge,
    identityProvider: provider === 'google' ? 'Google' : undefined,
  })
  window.location.assign(url)
}

export async function completeLogin(): Promise<string> {
  const url = new URL(window.location.href)
  const error = url.searchParams.get('error')
  if (error) {
    removeSession(OAUTH_STATE_KEY)
    throw new CognitoAuthError(
      url.searchParams.get('error_description') ?? `Cognito devolvió ${error}.`,
    )
  }

  const code = url.searchParams.get('code')
  const state = url.searchParams.get('state')
  const rawState = readSession(OAUTH_STATE_KEY)
  if (!code || !state || !rawState) {
    removeSession(OAUTH_STATE_KEY)
    throw new CognitoAuthError('La respuesta de Cognito está incompleta.')
  }

  let saved: OAuthState
  try {
    saved = JSON.parse(rawState) as OAuthState
  } catch {
    removeSession(OAUTH_STATE_KEY)
    throw new CognitoAuthError('No pudimos recuperar el estado del inicio de sesión.')
  }
  if (saved.state !== state) {
    removeSession(OAUTH_STATE_KEY)
    throw new CognitoAuthError('El estado de autenticación no coincide.')
  }
  if (typeof saved.nonce !== 'string' || !saved.nonce) {
    removeSession(OAUTH_STATE_KEY)
    throw new CognitoAuthError('No pudimos validar el nonce de la autenticación.')
  }

  const body = new URLSearchParams({
    grant_type: 'authorization_code',
    client_id: cognitoConfig.clientId,
    code,
    redirect_uri: cognitoConfig.redirectUri,
    code_verifier: saved.verifier,
  })

  try {
    const data = await requestTokens(body)
    try {
      validateIdTokenNonce(data.id_token, saved.nonce)
    } catch {
      throw new CognitoAuthError('La respuesta de autenticación no es válida.')
    }
    storeTokens(data)
    return saved.returnTo || '/panel'
  } finally {
    // El estado y el nonce son de un solo uso, tanto si el intercambio
    // funciona como si falla.
    removeSession(OAUTH_STATE_KEY)
  }
}

export async function refreshTokens(): Promise<TokenSet | null> {
  const refreshToken = tokens?.refreshToken ?? readSession(REFRESH_TOKEN_KEY)
  if (!isCognitoConfigured || !refreshToken) return null

  try {
    const body = new URLSearchParams({
      grant_type: 'refresh_token',
      client_id: cognitoConfig.clientId,
      refresh_token: refreshToken,
    })
    const data = await requestTokens(body)
    // El refresh no vuelve a pasar por el authorize: no se exige nonce. El
    // backend sigue validando la firma y los claims del ID token recibido.
    return storeTokens(data, refreshToken)
  } catch {
    clearLocalSession()
    return null
  }
}

export async function restoreSession(): Promise<boolean> {
  if (!isCognitoConfigured) return false
  if (!readSession(REFRESH_TOKEN_KEY)) return false
  return Boolean(await refreshTokens())
}

async function validTokens(): Promise<TokenSet | null> {
  if (!tokens) return null
  if (tokens.expiresAt - 30_000 <= Date.now()) {
    const refreshed = await refreshTokens()
    if (!refreshed) return null
  }
  return tokens
}

export async function getToken(): Promise<string | null> {
  return (await validTokens())?.accessToken ?? null
}

export async function getIdToken(): Promise<string | null> {
  return (await validTokens())?.idToken ?? null
}

function roleFromClaims(claims: Record<string, unknown> | null): Role | null {
  const groups = Array.isArray(claims?.['cognito:groups'])
    ? (claims?.['cognito:groups'] as string[])
    : []
  if (groups.includes('ADMIN')) return 'ADMIN'
  if (groups.includes('COMPANY')) return 'COMPANY'
  if (groups.includes('CLIENT')) return 'CLIENT'
  return null
}

export function getPendingIdentity(): PendingIdentity | null {
  // El rol se lee del access token, que es la autoridad de autorización. El
  // correo y el nombre se leen del ID token: Cognito no los incluye en el
  // access token por defecto. Estos datos son solo para la interfaz; el
  // backend valida ambos tokens y nunca confía en el cuerpo de la solicitud.
  const accessClaims = decodeJwtPayload(tokens?.accessToken ?? null)
  if (!accessClaims) return null
  const identityClaims = decodeJwtPayload(tokens?.idToken ?? null)
  const username =
    typeof identityClaims?.['cognito:username'] === 'string'
      ? (identityClaims['cognito:username'] as string)
      : typeof accessClaims.username === 'string'
        ? accessClaims.username
        : null
  const email =
    typeof identityClaims?.email === 'string' ? identityClaims.email : null
  const name =
    typeof identityClaims?.name === 'string'
      ? identityClaims.name
      : username
  return { role: roleFromClaims(accessClaims), email, name }
}

export function clearLocalSession(): void {
  tokens = null
  removeSession(REFRESH_TOKEN_KEY)
  removeSession(OAUTH_STATE_KEY)
}

export function logout(): void {
  if (!isCognitoConfigured) {
    clearLocalSession()
    return
  }

  clearLocalSession()
  const url = new URL(`${cognitoConfig.domain}/logout`)
  url.searchParams.set('client_id', cognitoConfig.clientId)
  url.searchParams.set('logout_uri', cognitoConfig.logoutUri)
  window.location.assign(url.toString())
}

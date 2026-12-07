const IDENTITY_TOKEN_PATH = '/auth/profile'

export function shouldSendIdToken(path: string, method: string): boolean {
  const pathname = (path.split('?')[0] ?? '').replace(/\/+$/, '') || '/'
  return method.toUpperCase() === 'POST' && pathname === IDENTITY_TOKEN_PATH
}

export function buildAuthHeaders(
  path: string,
  method: string,
  accessToken: string | null,
  idToken: string | null,
): Record<string, string> {
  const headers: Record<string, string> = {}
  if (accessToken) headers.Authorization = `Bearer ${accessToken}`
  if (accessToken && idToken && shouldSendIdToken(path, method)) {
    headers['X-Cognito-Id-Token'] = idToken
  }
  return headers
}

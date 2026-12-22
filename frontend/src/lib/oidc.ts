// 32 bytes en base64url sin padding: 43 caracteres.
const NONCE_PATTERN = /^[A-Za-z0-9_-]{43}$/

export class OidcValidationError extends Error {
  constructor(message: string) {
    super(message)
    this.name = 'OidcValidationError'
  }
}

function base64Url(bytes: Uint8Array): string {
  let binary = ''
  bytes.forEach((byte) => {
    binary += String.fromCharCode(byte)
  })
  return globalThis
    .btoa(binary)
    .replace(/\+/g, '-')
    .replace(/\//g, '_')
    .replace(/=+$/, '')
}

export function randomString(byteLength: number): string {
  if (!Number.isInteger(byteLength) || byteLength <= 0) {
    throw new OidcValidationError('La longitud aleatoria no es válida.')
  }
  if (
    !globalThis.crypto ||
    typeof globalThis.crypto.getRandomValues !== 'function'
  ) {
    throw new OidcValidationError(
      'El navegador no puede generar valores aleatorios seguros.',
    )
  }
  const bytes = new Uint8Array(byteLength)
  globalThis.crypto.getRandomValues(bytes)
  return base64Url(bytes)
}

export function generateNonce(): string {
  // 256 bits de entropía; el nonce viaja en la URL de autorización y se
  // compara con el claim del ID token, nunca se usa como secreto.
  return randomString(32)
}

export function isGoogleLoginFlagEnabled(value: string | undefined): boolean {
  return ['1', 'true', 'yes', 'on'].includes((value ?? '').trim().toLowerCase())
}

export interface AuthorizeUrlParams {
  domain: string
  clientId: string
  scopes: string
  redirectUri: string
  state: string
  nonce: string
  codeChallenge: string
  identityProvider?: string
}

export function buildAuthorizeUrl(params: AuthorizeUrlParams): string {
  const url = new URL(`${params.domain.replace(/\/+$/, '')}/oauth2/authorize`)
  url.searchParams.set('client_id', params.clientId)
  url.searchParams.set('response_type', 'code')
  url.searchParams.set('scope', params.scopes)
  url.searchParams.set('redirect_uri', params.redirectUri)
  url.searchParams.set('state', params.state)
  url.searchParams.set('nonce', params.nonce)
  if (params.identityProvider) {
    url.searchParams.set('identity_provider', params.identityProvider)
  }
  url.searchParams.set('code_challenge', params.codeChallenge)
  url.searchParams.set('code_challenge_method', 'S256')
  return url.toString()
}

export async function codeChallenge(verifier: string): Promise<string> {
  const encoded = new TextEncoder().encode(verifier)
  const digest = await globalThis.crypto.subtle.digest('SHA-256', encoded)
  return base64Url(new Uint8Array(digest))
}

export function decodeJwtPayload(
  token: string | null | undefined,
): Record<string, unknown> | null {
  if (typeof token !== 'string' || !token) return null
  const parts = token.split('.')
  if (parts.length !== 3) return null
  const part = parts[1]
  if (!part) return null
  try {
    const padded = part.replace(/-/g, '+').replace(/_/g, '/')
    const binary = globalThis.atob(
      padded.padEnd(Math.ceil(padded.length / 4) * 4, '='),
    )
    const bytes = Uint8Array.from(
      binary,
      (character) => character.charCodeAt(0),
    )
    return JSON.parse(new TextDecoder().decode(bytes)) as Record<string, unknown>
  } catch {
    return null
  }
}

export function validateIdTokenNonce(
  idToken: string,
  expectedNonce: string,
): void {
  if (typeof expectedNonce !== 'string' || !NONCE_PATTERN.test(expectedNonce)) {
    throw new OidcValidationError(
      'No hay un nonce esperado válido para esta autenticación.',
    )
  }
  if (typeof idToken !== 'string' || !idToken) {
    throw new OidcValidationError('El ID token recibido no es válido.')
  }

  const claims = decodeJwtPayload(idToken)
  if (!claims) {
    throw new OidcValidationError('El ID token recibido no es válido.')
  }

  const nonce = claims.nonce
  if (typeof nonce !== 'string' || nonce !== expectedNonce) {
    // El mensaje no incluye el token ni el valor recibido.
    throw new OidcValidationError(
      'La respuesta de autenticación no corresponde a esta sesión.',
    )
  }
}

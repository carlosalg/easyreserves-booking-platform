import assert from 'node:assert/strict'
import test from 'node:test'

import {
  OidcValidationError,
  buildAuthorizeUrl,
  decodeJwtPayload,
  generateNonce,
  isGoogleLoginFlagEnabled,
  randomString,
  validateIdTokenNonce,
} from '../src/lib/oidc.ts'

function tokenWith(claims: Record<string, unknown>): string {
  const header = Buffer.from(
    JSON.stringify({ alg: 'RS256', typ: 'JWT' }),
  ).toString('base64url')
  const payload = Buffer.from(JSON.stringify(claims)).toString('base64url')
  return `${header}.${payload}.firma`
}

test('acepta el nonce correcto del ID token', () => {
  const nonce = generateNonce()
  assert.doesNotThrow(() =>
    validateIdTokenNonce(tokenWith({ sub: 'subject-1', nonce }), nonce),
  )
})

test('rechaza un nonce distinto', () => {
  const nonce = generateNonce()
  assert.throws(
    () => validateIdTokenNonce(tokenWith({ nonce: 'otro-nonce' }), nonce),
    OidcValidationError,
  )
})

test('rechaza un ID token sin nonce', () => {
  const nonce = generateNonce()
  assert.throws(
    () => validateIdTokenNonce(tokenWith({ sub: 'subject-1' }), nonce),
    OidcValidationError,
  )
})

test('rechaza un nonce esperado ausente o inválido', () => {
  const nonce = generateNonce()
  assert.throws(
    () => validateIdTokenNonce(tokenWith({ nonce }), ''),
    OidcValidationError,
  )
  assert.throws(
    () => validateIdTokenNonce(tokenWith({ nonce }), 'nonce con espacios'),
    OidcValidationError,
  )
  assert.throws(
    () => validateIdTokenNonce(tokenWith({ nonce }), 'nonce-corto'),
    OidcValidationError,
  )
})

test('rechaza un ID token mal formado o un nonce que no es texto', () => {
  const nonce = generateNonce()
  assert.throws(
    () => validateIdTokenNonce('no-es-un-jwt', nonce),
    OidcValidationError,
  )
  assert.throws(
    () => validateIdTokenNonce(tokenWith({ nonce: 123 }), nonce),
    OidcValidationError,
  )
})

test('los errores no incluyen el ID token ni el nonce recibido', () => {
  const expected = generateNonce()
  const received = 'nonce-recibido-que-no-debe-filtrarse'
  const token = tokenWith({ nonce: received })

  try {
    validateIdTokenNonce(token, expected)
    assert.fail('La validación debía fallar')
  } catch (error) {
    assert.ok(error instanceof Error)
    assert.equal(error.message.includes(token), false)
    assert.equal(error.message.includes(received), false)
  }
})

test('generateNonce produce valores aleatorios base64url de 256 bits', () => {
  const first = generateNonce()
  const second = generateNonce()
  assert.match(first, /^[A-Za-z0-9_-]{43}$/)
  assert.equal(first.length, 43)
  assert.notEqual(first, second)
})

test('randomString rechaza longitudes no válidas', () => {
  assert.throws(() => randomString(0), OidcValidationError)
  assert.throws(() => randomString(-1), OidcValidationError)
})

test('la URL de autorización envía state, nonce y PKCE', () => {
  const nonce = generateNonce()
  const url = new URL(
    buildAuthorizeUrl({
      domain: 'https://auth.example.com/',
      clientId: 'client-id',
      scopes: 'openid email profile',
      redirectUri: 'https://app.example.com/auth/callback',
      state: 'state-value',
      nonce,
      codeChallenge: 'challenge-value',
    }),
  )

  assert.equal(url.origin, 'https://auth.example.com')
  assert.equal(url.pathname, '/oauth2/authorize')
  assert.equal(url.searchParams.get('client_id'), 'client-id')
  assert.equal(url.searchParams.get('response_type'), 'code')
  assert.equal(url.searchParams.get('scope'), 'openid email profile')
  assert.equal(
    url.searchParams.get('redirect_uri'),
    'https://app.example.com/auth/callback',
  )
  assert.equal(url.searchParams.get('state'), 'state-value')
  assert.equal(url.searchParams.get('nonce'), nonce)
  assert.equal(url.searchParams.get('code_challenge'), 'challenge-value')
  assert.equal(url.searchParams.get('code_challenge_method'), 'S256')
  assert.equal(url.searchParams.get('identity_provider'), null)
})

test('la URL de autorización selecciona Google sin perder PKCE', () => {
  const nonce = generateNonce()
  const url = new URL(
    buildAuthorizeUrl({
      domain: 'https://auth.example.com',
      clientId: 'client-id',
      scopes: 'openid email profile',
      redirectUri: 'https://app.example.com/auth/callback',
      state: 'state-value',
      nonce,
      codeChallenge: 'challenge-value',
      identityProvider: 'Google',
    }),
  )

  assert.equal(url.searchParams.get('identity_provider'), 'Google')
  assert.equal(url.searchParams.get('response_type'), 'code')
  assert.equal(url.searchParams.get('code_challenge'), 'challenge-value')
  assert.equal(url.searchParams.get('code_challenge_method'), 'S256')
  assert.equal(url.searchParams.get('state'), 'state-value')
  assert.equal(url.searchParams.get('nonce'), nonce)
})

test('la bandera de Google solo se activa con valores explícitos', () => {
  for (const value of ['true', 'TRUE', '1', 'yes', 'on']) {
    assert.equal(isGoogleLoginFlagEnabled(value), true)
  }
  for (const value of [undefined, '', 'false', '0', 'no', 'off', 'otro']) {
    assert.equal(isGoogleLoginFlagEnabled(value), false)
  }
})

test('decodeJwtPayload devuelve los claims sin validar la firma', () => {
  const token = tokenWith({ sub: 'subject-1', email: 'persona@example.com' })
  assert.deepEqual(decodeJwtPayload(token), {
    sub: 'subject-1',
    email: 'persona@example.com',
  })
  assert.equal(decodeJwtPayload('no-es-un-jwt'), null)
})

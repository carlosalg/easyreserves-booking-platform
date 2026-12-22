export type AppEnvironment = 'local' | 'staging' | 'production'
export type AuthProvider = 'local' | 'cognito'

const rawEnvironment = (import.meta.env.VITE_APP_ENV ?? '').trim()
const fallbackEnvironment: AppEnvironment = import.meta.env.PROD ? 'production' : 'local'
const environment: AppEnvironment =
  rawEnvironment === 'local' ||
  rawEnvironment === 'staging' ||
  rawEnvironment === 'production'
    ? rawEnvironment
    : fallbackEnvironment

const rawProvider = (import.meta.env.VITE_AUTH_PROVIDER ?? '').trim()
const provider: AuthProvider =
  rawProvider === 'local' || rawProvider === 'cognito'
    ? rawProvider
    : environment === 'local'
      ? 'local'
      : 'cognito'

const invalidConfiguration =
  (rawEnvironment !== '' && rawEnvironment !== environment) ||
  (rawProvider !== '' && rawProvider !== provider)

export const authConfig = {
  environment,
  provider,
} as const

export const authConfigError = invalidConfiguration
  ? 'VITE_APP_ENV o VITE_AUTH_PROVIDER tienen un valor no reconocido.'
  : environment !== 'local' && provider === 'local'
    ? 'VITE_AUTH_PROVIDER=local solo se permite con VITE_APP_ENV=local.'
    : null

export const isLocalAuth = authConfigError === null && provider === 'local'
export const isCognitoAuth = authConfigError === null && provider === 'cognito'

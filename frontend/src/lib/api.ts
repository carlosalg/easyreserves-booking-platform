import { buildAuthHeaders, shouldSendIdToken } from './auth-request'
import { apiErrorFrom, ApiError } from './errors'
import type {
  Account,
  Booking,
  BookingPayload,
  CompanyDashboard,
  CreateEventPayload,
  EventSummary,
  Finance,
  LocalIdentity,
  LocalIdentityKey,
  LocalLoginResponse,
  ProfilePayload,
  PublicProfile,
  Recommendation,
  Review,
  Ticket,
} from './types'

const API_URL = (import.meta.env.VITE_API_URL ?? 'http://127.0.0.1:8000').replace(/\/$/, '')

interface RequestOptions {
  method?: 'GET' | 'POST' | 'PATCH' | 'DELETE'
  body?: unknown
  signal?: AbortSignal
  idempotencyKey?: string
}

interface ApiAuthConfig {
  getToken: () => Promise<string | null>
  getIdToken?: () => Promise<string | null>
  refreshToken: () => Promise<string | null>
  onUnauthorized: () => void
}

let authConfig: ApiAuthConfig | null = null

export function configureApiAuth(config: ApiAuthConfig): void {
  authConfig = config
}

async function request<T>(
  path: string,
  options: RequestOptions = {},
  allowAuthRetry = true,
): Promise<T> {
  const { method = 'GET', body, signal, idempotencyKey } = options
  let token: string | null = null
  let idToken: string | null = null
  if (authConfig) {
    try {
      token = await authConfig.getToken()
    } catch {
      token = null
    }
    // El ID token solo se obtiene y se envía a los endpoints que realmente
    // necesitan atributos de identidad. Evita exponerlo en cada operación.
    if (token && authConfig.getIdToken && shouldSendIdToken(path, method)) {
      try {
        idToken = await authConfig.getIdToken()
      } catch {
        idToken = null
      }
    }
  }

  const headers = buildAuthHeaders(path, method, token, idToken)
  if (body !== undefined) headers['Content-Type'] = 'application/json'
  if (idempotencyKey) headers['Idempotency-Key'] = idempotencyKey

  let response: Response
  try {
    response = await fetch(`${API_URL}${path}`, {
      method,
      headers: Object.keys(headers).length > 0 ? headers : undefined,
      body: body === undefined ? undefined : JSON.stringify(body),
      signal,
    })
  } catch (error) {
    if (error instanceof DOMException && error.name === 'AbortError') throw error
    throw new ApiError(
      0,
      `No pudimos conectar con la API en ${API_URL}. Comprueba que el backend esté en marcha.`,
    )
  }

  if (response.status === 401 && authConfig) {
    if (allowAuthRetry) {
      const refreshed = await authConfig.refreshToken().catch(() => null)
      if (refreshed) return request<T>(path, options, false)
    }
    authConfig.onUnauthorized()
  }

  const correlationId = response.headers.get('X-Correlation-ID') ?? undefined
  const text = await response.text()
  let payload: unknown = null
  if (text) {
    try {
      payload = JSON.parse(text)
    } catch {
      payload = text
    }
  }
  if (!response.ok) {
    throw apiErrorFrom(response.status, payload, correlationId)
  }
  return payload as T
}

export const api = {
  apiUrl: API_URL,

  health: () => request<{ status: string; environment: string }>('/health'),

  getMe: () => request<Account>('/auth/me'),

  createProfile: (payload: ProfilePayload) =>
    request<Account>('/auth/profile', { method: 'POST', body: payload }),

  localIdentities: () => request<LocalIdentity[]>('/auth/local/identities'),

  localLogin: (identity: LocalIdentityKey) =>
    request<LocalLoginResponse>('/auth/local/login', {
      method: 'POST',
      body: { identity },
    }),

  getAccount: (userId: string) => request<Account>(`/users/${userId}`),

  updateAccount: (
    userId: string,
    payload: Partial<Pick<Account, 'name' | 'bio' | 'avatar' | 'zone' | 'show_activity'>>,
  ) => request<Account>(`/users/${userId}`, { method: 'PATCH', body: payload }),

  listEvents: () => request<EventSummary[]>('/events'),

  getEvent: (eventId: string) => request<EventSummary>(`/events/${eventId}`),

  createEvent: (payload: CreateEventPayload, idempotencyKey: string) =>
    request<EventSummary>('/events', {
      method: 'POST',
      body: payload,
      idempotencyKey,
    }),

  createBooking: (
    eventId: string,
    payload: BookingPayload,
    idempotencyKey: string,
  ) =>
    request<Booking>(`/events/${eventId}/bookings`, {
      method: 'POST',
      body: payload,
      idempotencyKey,
    }),

  cancelBooking: (
    bookingId: string,
    idempotencyKey: string,
    reason?: string,
  ) =>
    request<Booking>(`/bookings/${bookingId}/cancel`, {
      method: 'POST',
      body: reason ? { reason } : undefined,
      idempotencyKey,
    }),

  getTicket: (bookingId: string) => request<Ticket>(`/bookings/${bookingId}/ticket`),

  listClientBookings: (customerId: string) =>
    request<Booking[]>(`/clients/${customerId}/bookings`),

  listCompanyBookings: (companyId: string) =>
    request<Booking[]>(`/companies/${companyId}/bookings`),

  companyDashboard: (companyId: string) =>
    request<CompanyDashboard>(`/companies/${companyId}/dashboard`),

  companyFinance: (companyId: string) => request<Finance>(`/companies/${companyId}/finance`),

  addExpense: (
    companyId: string,
    eventId: string,
    description: string,
    amount: number,
    idempotencyKey: string,
  ) =>
    request<{ id: string }>(`/companies/${companyId}/events/${eventId}/expenses`, {
      method: 'POST',
      body: { description, amount },
      idempotencyKey,
    }),

  markAttendance: (
    companyId: string,
    bookingId: string,
    idempotencyKey: string,
  ) =>
    request<Booking>(`/companies/${companyId}/bookings/${bookingId}/attendance`, {
      method: 'POST',
      idempotencyKey,
    }),

  publicProfile: (userId: string) => request<PublicProfile>(`/profiles/${userId}`),

  recommendations: (customerId: string) =>
    request<Recommendation[]>(`/clients/${customerId}/recommendations`),

  listReviews: (eventId: string) => request<Review[]>(`/events/${eventId}/reviews`),

  createReview: (eventId: string, stars: number, comment: string) =>
    request<Review>(`/events/${eventId}/reviews`, {
      method: 'POST',
      body: { stars, comment },
    }),

  listFavorites: (customerId: string) =>
    request<EventSummary[]>(`/clients/${customerId}/favorites`),

  addFavorite: (customerId: string, eventId: string) =>
    request<{ event_id: string; favorited: boolean }>(
      `/clients/${customerId}/favorites/${eventId}`,
      { method: 'POST' },
    ),

  removeFavorite: (customerId: string, eventId: string) =>
    request<{ event_id: string; favorited: boolean }>(
      `/clients/${customerId}/favorites/${eventId}`,
      { method: 'DELETE' },
    ),
}

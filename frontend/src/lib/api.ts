import { apiErrorFrom, ApiError } from './errors'
import type {
  Account,
  Booking,
  BookingPayload,
  CompanyDashboard,
  CreateEventPayload,
  EventSummary,
  Finance,
  PublicProfile,
  Recommendation,
  RegisterPayload,
  Review,
  Ticket,
} from './types'

const API_URL = (import.meta.env.VITE_API_URL ?? 'http://127.0.0.1:8000').replace(/\/$/, '')

interface RequestOptions {
  method?: 'GET' | 'POST' | 'PATCH' | 'DELETE'
  body?: unknown
  signal?: AbortSignal
}

async function request<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const { method = 'GET', body, signal } = options
  let response: Response
  try {
    response = await fetch(`${API_URL}${path}`, {
      method,
      headers: body === undefined ? undefined : { 'Content-Type': 'application/json' },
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

  const text = await response.text()
  let payload: unknown = null
  if (text) {
    try {
      payload = JSON.parse(text)
    } catch {
      payload = text
    }
  }
  if (!response.ok) throw apiErrorFrom(response.status, payload)
  return payload as T
}

export const api = {
  apiUrl: API_URL,

  health: () => request<{ status: string; environment: string }>('/health'),

  register: (payload: RegisterPayload) =>
    request<Account>('/users', { method: 'POST', body: payload }),

  getAccount: (userId: string) => request<Account>(`/users/${userId}`),

  updateAccount: (
    userId: string,
    payload: Partial<Pick<Account, 'name' | 'bio' | 'avatar' | 'zone' | 'show_activity'>>,
  ) => request<Account>(`/users/${userId}`, { method: 'PATCH', body: payload }),

  listEvents: () => request<EventSummary[]>('/events'),

  getEvent: (eventId: string) => request<EventSummary>(`/events/${eventId}`),

  createEvent: (payload: CreateEventPayload) =>
    request<EventSummary>('/events', { method: 'POST', body: payload }),

  createBooking: (eventId: string, payload: BookingPayload) =>
    request<Booking>(`/events/${eventId}/bookings`, { method: 'POST', body: payload }),

  cancelBooking: (bookingId: string, customerId: string) =>
    request<Booking>(
      `/bookings/${bookingId}/cancel?customer_id=${encodeURIComponent(customerId)}`,
      { method: 'POST' },
    ),

  getTicket: (bookingId: string) => request<Ticket>(`/bookings/${bookingId}/ticket`),

  listClientBookings: (customerId: string) =>
    request<Booking[]>(`/clients/${customerId}/bookings`),

  listCompanyBookings: (companyId: string) =>
    request<Booking[]>(`/companies/${companyId}/bookings`),

  companyDashboard: (companyId: string) =>
    request<CompanyDashboard>(`/companies/${companyId}/dashboard`),

  companyFinance: (companyId: string) => request<Finance>(`/companies/${companyId}/finance`),

  addExpense: (companyId: string, eventId: string, description: string, amount: number) =>
    request<{ id: string }>(`/companies/${companyId}/events/${eventId}/expenses`, {
      method: 'POST',
      body: { description, amount },
    }),

  markAttendance: (companyId: string, bookingId: string) =>
    request<Booking>(`/companies/${companyId}/bookings/${bookingId}/attendance`, {
      method: 'POST',
    }),

  publicProfile: (userId: string) => request<PublicProfile>(`/profiles/${userId}`),

  recommendations: (customerId: string) =>
    request<Recommendation[]>(`/clients/${customerId}/recommendations`),

  listReviews: (eventId: string) => request<Review[]>(`/events/${eventId}/reviews`),

  createReview: (eventId: string, customerId: string, stars: number, comment: string) =>
    request<Review>(`/events/${eventId}/reviews`, {
      method: 'POST',
      body: { customer_id: customerId, stars, comment },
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

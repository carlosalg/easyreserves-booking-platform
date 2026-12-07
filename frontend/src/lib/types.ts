export type Role = 'CLIENT' | 'COMPANY' | 'ADMIN'
export type LocalIdentityKey = 'client' | 'company' | 'admin'
export type BookingKind = 'INDIVIDUAL' | 'PAREJA' | 'FAMILIAR' | 'ESCOLAR'
export type BookingStatus = 'CONFIRMED' | 'CANCELLED' | 'COMPLETED'

export interface LocalIdentity {
  key: LocalIdentityKey
  role: Role
  name: string
  email: string
  description: string
}

export interface LocalLoginResponse {
  access_token: string
  token_type: string
  expires_in: number
  identity: {
    key: LocalIdentityKey
    role: Role
    name: string
    email: string
  }
}

export interface Account {
  id: string
  name: string
  email: string
  role: Role
  country: string
  department: string
  city: string
  zone: string | null
  bio: string
  avatar: string | null
  show_activity: boolean
  currency: string
}

export interface EventSummary {
  id: string
  company_id: string
  company_name: string | null
  title: string
  category: string
  date: string
  starts_at: string
  ends_at: string | null
  timezone: string | null
  city: string
  country: string | null
  country_code: string | null
  department: string | null
  region: string | null
  region_code: string | null
  county: string | null
  zone: string | null
  price: number
  currency: string
  capacity: number
  reserved: number
  available: number
  description: string
  image: string | null
  status: string
  created_at: string
  rating: number | null
  reviews_count: number
  is_started: boolean
  is_finished: boolean
  cancellation_deadline: string
  attendance_opens_at: string
  attendance_closes_at: string | null
}

export interface Review {
  id: string
  event_id: string
  customer_id: string
  customer_name: string
  stars: number
  comment: string
  created_at: string
}

export interface Booking {
  id: string
  ticket_code: string
  event_id: string
  company_id: string
  customer_id: string
  quantity: number
  kind: BookingKind
  status: BookingStatus
  discount_percent: number
  base_total: number
  discount_amount: number
  total: number
  created_at: string
  attended_at?: string
  event: EventSummary | null
  company: { id: string; name: string } | null
  customer?: { id: string; name: string } | null
  can_cancel?: boolean
  cancel_blocked_reason?: string | null
  can_attend?: boolean
  attendance_blocked_reason?: string | null
}

export interface Ticket {
  ticket_code: string
  booking_id: string
  event_id: string
  event: string | null
  event_date: string | null
  event_ends_at: string | null
  event_timezone: string | null
  event_city: string | null
  event_image: string | null
  company_id: string
  company: string | null
  customer_id: string
  customer: string | null
  quantity: number
  kind: BookingKind
  status: BookingStatus
  total: number | null
  currency: string
  discount_percent: number
  created_at: string | null
  attended_at?: string | null
}

export interface Recommendation {
  event: EventSummary
  reason: string
}

export interface CompanyDashboard {
  events: EventSummary[]
  active_bookings: number
  attendee_reservations: number
  cancelled: number
  recorded_sales: number
}

export type LedgerType = 'SALE' | 'CANCELLATION' | 'EXPENSE'

export interface LedgerEntry {
  id: string
  event_id: string
  event_title?: string
  booking_id: string | null
  type: LedgerType
  description?: string
  amount: number
  currency: string
  status: string
  created_at: string
}

export interface FinanceEventRow {
  id: string
  title: string
  date: string
  timezone: string | null
  ends_at: string | null
  status: string
  bookings: number
  sales: number
  cancellations: number
  expenses: number
  net: number
}

export interface Finance {
  currency: string
  summary: {
    sales: number
    cancellations: number
    expenses: number
    net: number
  }
  events: FinanceEventRow[]
  transactions: LedgerEntry[]
}

export interface PublicProfile {
  id: string
  name: string
  role: Role
  country: string | null
  department: string | null
  city: string | null
  bio: string
  avatar: string | null
  show_activity: boolean
  events: EventSummary[]
  attended_events: Array<{ event_id: string; status: BookingStatus }>
}

export interface ProfilePayload {
  name: string
  country: string
  department: string
  city: string
  zone?: string | null
  bio?: string
  owner_name?: string | null
  tax_id?: string | null
  currency?: string
  avatar?: string | null
  show_activity?: boolean
}

export interface CreateEventPayload {
  title: string
  category: string
  starts_at: string
  ends_at: string
  timezone: string
  city: string
  country?: string | null
  department?: string | null
  zone?: string | null
  price: number
  currency: string
  capacity: number
  description?: string
  image?: string | null
}

export interface BookingPayload {
  quantity: number
  kind: BookingKind
}

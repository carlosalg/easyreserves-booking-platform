export type Role = 'CLIENT' | 'COMPANY'
export type BookingKind = 'INDIVIDUAL' | 'PAREJA' | 'FAMILIAR' | 'ESCOLAR'
export type BookingStatus = 'CONFIRMED' | 'CANCELLED' | 'COMPLETED'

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
}

export interface Ticket {
  ticket_code: string
  booking_id: string
  event_id: string
  event: string | null
  event_date: string | null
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

export interface RegisterPayload {
  name: string
  email: string
  role: Role
  country: string
  department: string
  city: string
  zone?: string | null
  bio?: string
  owner_name?: string | null
  tax_id?: string | null
  currency?: string
}

export interface CreateEventPayload {
  company_id: string
  title: string
  category: string
  date: string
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
  customer_id: string
  quantity: number
  kind: BookingKind
}

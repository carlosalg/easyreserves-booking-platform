import type { BookingKind, BookingStatus } from './types'

const currencyFormatters = new Map<string, Intl.NumberFormat>()

export function formatCurrency(value: number, currency = 'COP'): string {
  const key = currency || 'COP'
  let formatter = currencyFormatters.get(key)
  if (!formatter) {
    formatter = new Intl.NumberFormat('es-CO', {
      style: 'currency',
      currency: key,
      maximumFractionDigits: key === 'COP' ? 0 : 2,
    })
    currencyFormatters.set(key, formatter)
  }
  return formatter.format(value)
}

export function formatNumber(value: number): string {
  return new Intl.NumberFormat('es-CO').format(value)
}

export function formatDate(
  value: string | null | undefined,
  options: Intl.DateTimeFormatOptions = { dateStyle: 'long', timeStyle: 'short' },
  timeZone?: string | null,
): string {
  if (!value) return 'Fecha por confirmar'
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return 'Fecha por confirmar'
  const zone = timeZone === null ? 'UTC' : timeZone
  try {
    return new Intl.DateTimeFormat('es-CO', {
      ...options,
      ...(zone ? { timeZone: zone } : {}),
    }).format(date)
  } catch {
    return new Intl.DateTimeFormat('es-CO', options).format(date)
  }
}

export function formatDateShort(value: string | null | undefined): string {
  return formatDate(value, { day: '2-digit', month: 'short', year: 'numeric' })
}

export function formatWeekday(
  value: string | null | undefined,
  timeZone?: string | null,
): string {
  if (!value) return ''
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return ''
  const zone = timeZone === null ? 'UTC' : timeZone
  try {
    return new Intl.DateTimeFormat('es-CO', {
      weekday: 'long',
      ...(zone ? { timeZone: zone } : {}),
    }).format(date)
  } catch {
    return new Intl.DateTimeFormat('es-CO', { weekday: 'long' }).format(date)
  }
}

export function formatDateParts(
  value: string | null | undefined,
  timeZone?: string | null,
): {
  day: string
  month: string
  weekday: string
  time: string
} {
  if (!value) return { day: '—', month: '—', weekday: '—', time: '' }
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return { day: '—', month: '—', weekday: '—', time: '' }
  const zone = timeZone === null ? 'UTC' : timeZone
  try {
    const day = new Intl.DateTimeFormat('es-CO', {
      day: '2-digit',
      ...(zone ? { timeZone: zone } : {}),
    }).format(date)
    const month = new Intl.DateTimeFormat('es-CO', {
      month: 'short',
      ...(zone ? { timeZone: zone } : {}),
    })
      .format(date)
      .replace('.', '')
      .toUpperCase()
    const weekday = new Intl.DateTimeFormat('es-CO', {
      weekday: 'short',
      ...(zone ? { timeZone: zone } : {}),
    })
      .format(date)
      .replace('.', '')
    const time = new Intl.DateTimeFormat('es-CO', {
      hour: '2-digit',
      minute: '2-digit',
      ...(zone ? { timeZone: zone } : {}),
    }).format(date)
    return { day, month, weekday, time }
  } catch {
    return formatDateParts(value)
  }
}

export function formatEventTimeZone(timezone?: string | null): string {
  return timezone ?? 'Zona horaria no definida (UTC)'
}

function calendarDay(date: Date, timeZone?: string | null): number {
  if (timeZone === undefined) {
    return Date.UTC(date.getFullYear(), date.getMonth(), date.getDate())
  }
  const zone = timeZone === null ? 'UTC' : timeZone
  try {
    const parts = new Intl.DateTimeFormat('en-CA', {
      timeZone: zone,
      year: 'numeric',
      month: '2-digit',
      day: '2-digit',
    }).formatToParts(date)
    const values = Object.fromEntries(parts.map((part) => [part.type, part.value]))
    return Date.UTC(Number(values.year), Number(values.month) - 1, Number(values.day))
  } catch {
    return Date.UTC(date.getFullYear(), date.getMonth(), date.getDate())
  }
}

export function daysUntil(value: string, timeZone?: string | null): number {
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return 0
  return Math.round(
    (calendarDay(date, timeZone) - calendarDay(new Date(), timeZone)) /
      86_400_000,
  )
}

export function isUpcoming(value: string): boolean {
  const date = new Date(value)
  return !Number.isNaN(date.getTime()) && date.getTime() >= Date.now()
}

export function toDateTimeLocal(date: Date): string {
  const pad = (value: number) => String(value).padStart(2, '0')
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}T${pad(
    date.getHours(),
  )}:${pad(date.getMinutes())}`
}

export function initials(name: string): string {
  return name
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((part) => part[0]?.toUpperCase() ?? '')
    .join('')
}

export const bookingKindLabels: Record<BookingKind, string> = {
  INDIVIDUAL: 'Individual',
  PAREJA: 'Pareja',
  FAMILIAR: 'Familiar',
  ESCOLAR: 'Escolar',
}

export const bookingStatusLabels: Record<BookingStatus, string> = {
  CONFIRMED: 'Confirmada',
  CANCELLED: 'Cancelada',
  COMPLETED: 'Asistida',
}

export const bookingStatusTones: Record<BookingStatus, string> = {
  CONFIRMED: 'success',
  CANCELLED: 'danger',
  COMPLETED: 'ink',
}

export const ledgerTypeLabels: Record<string, string> = {
  SALE: 'Venta',
  CANCELLATION: 'Cancelación',
  EXPENSE: 'Gasto',
}

export const ledgerStatusLabels: Record<string, string> = {
  PENDING: 'Pendiente de cobro',
  REVIEW: 'En revisión',
  RECORDED: 'Registrado',
}

export function categoryTone(category: string): string {
  const normalized = category.toLowerCase()
  if (normalized.includes('música') || normalized.includes('musica')) return 'cobalt'
  if (normalized.includes('gastronom')) return 'signal'
  if (normalized.includes('naturaleza')) return 'forest'
  if (normalized.includes('deporte')) return 'lime'
  if (normalized.includes('teatro') || normalized.includes('cultura')) return 'paper'
  return 'ink'
}

export function plural(count: number, singular: string, pluralForm: string): string {
  return count === 1 ? singular : pluralForm
}

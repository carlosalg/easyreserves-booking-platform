import type { EventSummary } from './types'
import { isUpcoming } from './format'

export type EventWhen = 'upcoming' | '7d' | '30d' | 'past'
export type EventSort = 'date' | 'price-asc' | 'price-desc'

export interface EventFilterState {
  query: string
  category: string
  city: string
  when: EventWhen
  sort: EventSort
}

export const defaultEventFilters: EventFilterState = {
  query: '',
  category: 'all',
  city: 'all',
  when: 'upcoming',
  sort: 'date',
}

export function categoriesOf(events: EventSummary[]): string[] {
  return Array.from(new Set(events.map((event) => event.category))).sort((a, b) =>
    a.localeCompare(b, 'es'),
  )
}

export function citiesOf(events: EventSummary[]): string[] {
  return Array.from(new Set(events.map((event) => event.city).filter(Boolean))).sort((a, b) =>
    a.localeCompare(b, 'es'),
  )
}

export function applyEventFilters(
  events: EventSummary[],
  filters: EventFilterState,
): EventSummary[] {
  const now = Date.now()
  const query = filters.query.trim().toLowerCase()
  const horizon = filters.when === '7d' ? now + 7 * 86_400_000 : now + 30 * 86_400_000

  const filtered = events.filter((event) => {
    const date = new Date(event.date).getTime()
    if (Number.isNaN(date)) return false
    if (filters.when === 'past' && date >= now) return false
    if (filters.when === 'upcoming' && date < now) return false
    if ((filters.when === '7d' || filters.when === '30d') && (date < now || date > horizon)) {
      return false
    }
    if (filters.category !== 'all' && event.category !== filters.category) return false
    if (filters.city !== 'all' && event.city !== filters.city) return false
    if (query) {
      const haystack = [event.title, event.category, event.city, event.company_name, event.description]
        .filter(Boolean)
        .join(' ')
        .toLowerCase()
      if (!haystack.includes(query)) return false
    }
    return true
  })

  return filtered.sort((a, b) => {
    if (filters.sort === 'price-asc') return a.price - b.price
    if (filters.sort === 'price-desc') return b.price - a.price
    const difference = new Date(a.date).getTime() - new Date(b.date).getTime()
    if (filters.when === 'past') return -difference
    return difference
  })
}

export function upcomingEvents(events: EventSummary[]): EventSummary[] {
  return events
    .filter((event) => event.status === 'PUBLISHED' && isUpcoming(event.date))
    .sort((a, b) => new Date(a.date).getTime() - new Date(b.date).getTime())
}

export function cityCounts(events: EventSummary[]): Array<{ city: string; count: number }> {
  const counts = new Map<string, number>()
  for (const event of upcomingEvents(events)) {
    counts.set(event.city, (counts.get(event.city) ?? 0) + 1)
  }
  return Array.from(counts.entries())
    .map(([city, count]) => ({ city, count }))
    .sort((a, b) => b.count - a.count || a.city.localeCompare(b.city, 'es'))
}

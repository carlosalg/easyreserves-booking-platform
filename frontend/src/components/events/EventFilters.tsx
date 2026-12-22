import { Search, X } from 'lucide-react'
import type { EventSummary } from '../../lib/types'
import { categoriesOf, citiesOf, type EventFilterState } from '../../lib/eventFilters'
import { cx } from '../../lib/cx'

interface EventFiltersProps {
  events: EventSummary[]
  filters: EventFilterState
  onChange: (next: Partial<EventFilterState>) => void
  onReset: () => void
}

const whenOptions = [
  { value: 'upcoming', label: 'Todos los próximos' },
  { value: '7d', label: 'Próximos 7 días' },
  { value: '30d', label: 'Próximos 30 días' },
  { value: 'past', label: 'Ya ocurridos' },
] as const

export function EventFilters({ events, filters, onChange, onReset }: EventFiltersProps) {
  const categories = categoriesOf(events)
  const cities = citiesOf(events)
  const active =
    filters.query !== '' ||
    filters.category !== 'all' ||
    filters.city !== 'all' ||
    filters.when !== 'upcoming' ||
    filters.sort !== 'date'

  return (
    <div className="event-filters">
      <div className="event-filters__row">
        <div className="search-field">
          <Search aria-hidden="true" size={18} />
          <input
            type="search"
            value={filters.query}
            onChange={(event) => onChange({ query: event.target.value })}
            placeholder="Buscar por nombre, ciudad o categoría"
            aria-label="Buscar eventos"
          />
        </div>
        <label className="filter-select">
          <span>Ciudad</span>
          <select value={filters.city} onChange={(event) => onChange({ city: event.target.value })}>
            <option value="all">Todas</option>
            {cities.map((city) => (
              <option key={city} value={city}>
                {city}
              </option>
            ))}
          </select>
        </label>
        <label className="filter-select">
          <span>Cuándo</span>
          <select
            value={filters.when}
            onChange={(event) =>
              onChange({ when: event.target.value as EventFilterState['when'] })
            }
          >
            {whenOptions.map((option) => (
              <option key={option.value} value={option.value}>
                {option.label}
              </option>
            ))}
          </select>
        </label>
        <label className="filter-select">
          <span>Orden</span>
          <select
            value={filters.sort}
            onChange={(event) =>
              onChange({ sort: event.target.value as EventFilterState['sort'] })
            }
          >
            <option value="date">Fecha</option>
            <option value="price-asc">Precio: menor primero</option>
            <option value="price-desc">Precio: mayor primero</option>
          </select>
        </label>
        {active ? (
          <button type="button" className="event-filters__reset" onClick={onReset}>
            <X aria-hidden="true" size={15} />
            Limpiar
          </button>
        ) : null}
      </div>
      <div className="event-filters__chips" role="group" aria-label="Filtrar por categoría">
        <button
          type="button"
          className={cx('chip', filters.category === 'all' && 'is-active')}
          onClick={() => onChange({ category: 'all' })}
          aria-pressed={filters.category === 'all'}
        >
          Todas
        </button>
        {categories.map((category) => (
          <button
            key={category}
            type="button"
            className={cx('chip', filters.category === category && 'is-active')}
            onClick={() => onChange({ category })}
            aria-pressed={filters.category === category}
          >
            {category}
          </button>
        ))}
      </div>
    </div>
  )
}

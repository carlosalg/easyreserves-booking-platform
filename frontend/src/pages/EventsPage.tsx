import { useEffect, useMemo, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { CalendarX2 } from 'lucide-react'
import { useEvents } from '../hooks/events'
import { usePageTitle } from '../hooks/usePageTitle'
import {
  applyEventFilters,
  defaultEventFilters,
  type EventFilterState,
} from '../lib/eventFilters'
import { EventFilters } from '../components/events/EventFilters'
import { EventGrid } from '../components/events/EventGrid'
import { EmptyState } from '../components/ui/EmptyState'
import { ErrorState } from '../components/ui/ErrorState'
import { Skeleton } from '../components/ui/Loading'
import { Button } from '../components/ui/Button'

export function EventsPage() {
  usePageTitle('Cartelera')
  const [searchParams] = useSearchParams()
  const cityParam = searchParams.get('ciudad')
  const [filters, setFilters] = useState<EventFilterState>({
    ...defaultEventFilters,
    city: cityParam ?? 'all',
  })
  const events = useEvents()

  useEffect(() => {
    if (cityParam) {
      setFilters((current) => ({ ...current, city: cityParam }))
    }
  }, [cityParam])

  const results = useMemo(
    () => (events.data ? applyEventFilters(events.data, filters) : []),
    [events.data, filters],
  )

  const update = (next: Partial<EventFilterState>) =>
    setFilters((current) => ({ ...current, ...next }))

  return (
    <div className="page page--events">
      <header className="page-heading page-heading--split">
        <div>
          <h1>Cartelera</h1>
          <p className="page-heading__lede">
            Eventos publicados por empresas de EasyReserves. Filtra por ciudad, categoría o fecha y
            abre la ficha para reservar.
          </p>
        </div>
        <p className="page-heading__count">
          <strong>{events.isLoading ? '—' : results.length}</strong>
          <span>{results.length === 1 ? 'evento encontrado' : 'eventos encontrados'}</span>
        </p>
      </header>

      {events.data ? (
        <EventFilters
          events={events.data}
          filters={filters}
          onChange={update}
          onReset={() => setFilters(defaultEventFilters)}
        />
      ) : null}

      {events.isLoading ? (
        <div className="event-grid">
          {[0, 1, 2, 3, 4, 5].map((item) => (
            <Skeleton key={item} className="event-grid__skeleton" />
          ))}
        </div>
      ) : events.isError ? (
        <ErrorState
          title="No pudimos cargar la cartelera"
          message="Revisa que la API esté en marcha y vuelve a intentarlo."
          onRetry={() => events.refetch()}
        />
      ) : results.length === 0 ? (
        <EmptyState
          icon={<CalendarX2 size={24} />}
          title="No hay eventos con esos filtros"
          description="Prueba con otra ciudad, otra categoría o amplía el rango de fechas."
          action={
            <Button variant="outline" onClick={() => setFilters(defaultEventFilters)}>
              Quitar filtros
            </Button>
          }
        />
      ) : (
        <EventGrid events={results} />
      )}
    </div>
  )
}

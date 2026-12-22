import type { ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { ArrowUpRight, CalendarDays } from 'lucide-react'
import type { EventSummary } from '../../lib/types'
import { daysUntil, formatDate, formatNumber } from '../../lib/format'
import { EventPoster } from '../events/EventPoster'
import { Badge } from '../ui/Badge'
import { EmptyState } from '../ui/EmptyState'
import { TableHint } from '../ui/TableHint'

export function EventTable({
  events,
  emptyAction,
}: {
  events: EventSummary[]
  emptyAction?: ReactNode
}) {
  if (events.length === 0) {
    return (
      <EmptyState
        icon={<CalendarDays size={22} />}
        title="Todavía no hay eventos"
        description="Publica tu primera experiencia para abrir la reserva y empezar a recibir clientes."
        action={emptyAction}
      />
    )
  }

  return (
    <div className="table-block">
      <div className="table-wrap">
        <table className="data-table event-table">
        <thead>
          <tr>
            <th>Evento</th>
            <th>Fecha</th>
            <th>Ocupación</th>
            <th>Cupos</th>
            <th>Estado</th>
            <th aria-label="Acciones" />
          </tr>
        </thead>
        <tbody>
          {events.map((event) => {
            const occupancy = event.capacity > 0 ? Math.round((event.reserved / event.capacity) * 100) : 0
            const days = daysUntil(event.date, event.timezone)
            return (
              <tr key={event.id}>
                <td>
                  <div className="table-event">
                    <EventPoster event={event} className="table-event__poster" />
                    <div>
                      <Link to={`/empresa/eventos/${event.id}`} className="table-event__title">
                        {event.title}
                      </Link>
                      <span className="table-event__meta">
                        {event.city} · {event.category}
                      </span>
                    </div>
                  </div>
                </td>
                <td>
                  <span className="table-date">
                    {formatDate(event.date, { dateStyle: 'medium' }, event.timezone)}
                  </span>
                  <span className="table-sub">
                    {days < 0 ? 'Ya ocurrió' : days === 0 ? 'Hoy' : `En ${days} días`}
                  </span>
                </td>
                <td>
                  <div className="occupancy">
                    <span className="occupancy__bar">
                      <span style={{ width: `${Math.min(100, occupancy)}%` }} />
                    </span>
                    <span className="occupancy__value">{occupancy} %</span>
                  </div>
                </td>
                <td>
                  <span className="table-strong">{formatNumber(event.reserved)}</span>
                  <span className="table-sub">de {formatNumber(event.capacity)}</span>
                </td>
                <td>
                  <Badge tone={event.status === 'PUBLISHED' ? 'success' : 'muted'}>
                    {event.status === 'PUBLISHED' ? 'Publicado' : event.status}
                  </Badge>
                </td>
                <td>
                  <Link
                    to={`/empresa/eventos/${event.id}`}
                    className="table-action"
                    aria-label={`Gestionar ${event.title}`}
                  >
                    Gestionar <ArrowUpRight aria-hidden="true" size={14} />
                  </Link>
                </td>
              </tr>
            )
          })}
          </tbody>
        </table>
      </div>
      <TableHint />
    </div>
  )
}

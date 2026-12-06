import { Link } from 'react-router-dom'
import type { Booking } from '../../lib/types'
import {
  bookingKindLabels,
  bookingStatusLabels,
  bookingStatusTones,
  formatCurrency,
  formatDate,
} from '../../lib/format'
import { Badge } from '../ui/Badge'
import { Button } from '../ui/Button'
import { EmptyState } from '../ui/EmptyState'
import { TableHint } from '../ui/TableHint'

interface BookingTableProps {
  bookings: Booking[]
  showEvent?: boolean
  onAttend?: (booking: Booking) => void
  attendingId?: string | null
  emptyTitle?: string
  emptyDescription?: string
}

export function BookingTable({
  bookings,
  showEvent = false,
  onAttend,
  attendingId,
  emptyTitle = 'Sin reservas todavía',
  emptyDescription = 'Cuando alguien reserve uno de tus eventos, la reserva aparecerá aquí.',
}: BookingTableProps) {
  if (bookings.length === 0) {
    return <EmptyState title={emptyTitle} description={emptyDescription} compact />
  }

  return (
    <div className="table-block">
      <div className="table-wrap">
        <table className="data-table booking-table">
        <thead>
          <tr>
            <th>Cliente</th>
            {showEvent ? <th>Evento</th> : null}
            <th>Personas</th>
            <th>Modalidad</th>
            <th>Estado</th>
            <th>Total</th>
            <th aria-label="Acciones" />
          </tr>
        </thead>
        <tbody>
          {bookings.map((booking) => (
            <tr key={booking.id}>
              <td>
                <span className="table-strong">{booking.customer?.name ?? 'Cliente'}</span>
                <code className="table-code">{booking.ticket_code}</code>
              </td>
              {showEvent ? (
                <td>
                  <span className="table-strong">{booking.event?.title ?? 'Evento'}</span>
                  <span className="table-sub">
                    {booking.event
                      ? formatDate(
                          booking.event.date,
                          { dateStyle: 'medium' },
                          booking.event.timezone,
                        )
                      : 'Sin fecha'}
                  </span>
                </td>
              ) : null}
              <td>
                <span className="table-strong">{booking.quantity}</span>
              </td>
              <td>{bookingKindLabels[booking.kind]}</td>
              <td>
                <Badge tone={bookingStatusTones[booking.status]}>
                  {bookingStatusLabels[booking.status]}
                </Badge>
              </td>
              <td>{formatCurrency(booking.total, booking.event?.currency ?? 'COP')}</td>
              <td>
                <div className="table-actions">
                  {onAttend && booking.status === 'CONFIRMED' && booking.can_attend ? (
                    <Button
                      size="sm"
                      variant="outline"
                      onClick={() => onAttend(booking)}
                      loading={attendingId === booking.id}
                    >
                      Marcar asistencia
                    </Button>
                  ) : onAttend && booking.status === 'CONFIRMED' ? (
                    <span className="section-note">
                      {booking.attendance_blocked_reason ?? 'Asistencia no disponible'}
                    </span>
                  ) : null}
                  <Link to={`/tiquete/${booking.id}`} className="table-action">
                    Tiquete
                  </Link>
                </div>
              </td>
            </tr>
          ))}
          </tbody>
        </table>
      </div>
      <TableHint />
    </div>
  )
}

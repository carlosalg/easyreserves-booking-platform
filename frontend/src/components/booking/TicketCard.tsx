import type { Ticket } from '../../lib/types'
import {
  bookingKindLabels,
  bookingStatusLabels,
  formatCurrency,
  formatDate,
} from '../../lib/format'
import { Badge } from '../ui/Badge'

function barcode(code: string) {
  return Array.from(code).flatMap((character) => {
    const value = character.charCodeAt(0)
    return [value % 3 + 1, (value >> 2) % 2 + 1]
  })
}

export function TicketCard({ ticket }: { ticket: Ticket }) {
  const bars = barcode(ticket.ticket_code)
  return (
    <article className="ticket">
      <div className="ticket__main">
        <div className="ticket__head">
          <span className="ticket__brand">EasyReserves</span>
          <Badge
            tone={
              ticket.status === 'CONFIRMED'
                ? 'success'
                : ticket.status === 'COMPLETED'
                  ? 'ink'
                  : 'danger'
            }
          >
            {bookingStatusLabels[ticket.status]}
          </Badge>
        </div>
        <h1 className="ticket__event">{ticket.event ?? 'Evento'}</h1>
        <p className="ticket__company">{ticket.company ?? 'Empresa organizadora'}</p>
        <dl className="ticket__details">
          <div>
            <dt>Fecha</dt>
            <dd>
              {formatDate(ticket.event_date, undefined, ticket.event_timezone)}
              {' · '}
              {ticket.event_timezone ?? 'UTC (zona no definida)'}
            </dd>
          </div>
          <div>
            <dt>Finaliza</dt>
            <dd>
              {ticket.event_ends_at
                ? formatDate(
                    ticket.event_ends_at,
                    { dateStyle: 'long', timeStyle: 'short' },
                    ticket.event_timezone,
                  )
                : 'No definida'}
            </dd>
          </div>
          <div>
            <dt>Ciudad</dt>
            <dd>{ticket.event_city ?? 'Por confirmar'}</dd>
          </div>
          <div>
            <dt>Titular</dt>
            <dd>{ticket.customer ?? 'Cliente'}</dd>
          </div>
          <div>
            <dt>Modalidad</dt>
            <dd>
              {bookingKindLabels[ticket.kind]} · {ticket.quantity}{' '}
              {ticket.quantity === 1 ? 'persona' : 'personas'}
            </dd>
          </div>
        </dl>
        <div className="ticket__code">
          <span>Código de reserva</span>
          <strong>{ticket.ticket_code}</strong>
        </div>
        {ticket.total !== null ? (
          <p className="ticket__total">
            Total registrado <strong>{formatCurrency(ticket.total, ticket.currency)}</strong>
            {ticket.discount_percent > 0 ? ` · descuento ${ticket.discount_percent} %` : ''}
          </p>
        ) : null}
      </div>
      <div className="ticket__stub">
        <span className="ticket__notch ticket__notch--top" aria-hidden="true" />
        <span className="ticket__notch ticket__notch--bottom" aria-hidden="true" />
        <span className="ticket__stub-label">Admite</span>
        <strong className="ticket__quantity">{ticket.quantity}</strong>
        <span className="ticket__stub-kind">{bookingKindLabels[ticket.kind]}</span>
        <div className="ticket__barcode" aria-hidden="true">
          {bars.map((width, index) => (
            <span key={index} style={{ width: `${width}px` }} />
          ))}
        </div>
        <span className="ticket__stub-code">{ticket.ticket_code}</span>
        <span className="ticket__stub-note">Presenta este código en la entrada.</span>
      </div>
    </article>
  )
}

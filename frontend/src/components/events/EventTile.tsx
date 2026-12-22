import { Link } from 'react-router-dom'
import { ArrowUpRight, MapPin } from 'lucide-react'
import type { EventSummary } from '../../lib/types'
import { formatCurrency, formatDateParts, isUpcoming } from '../../lib/format'
import { EventPoster } from './EventPoster'
import { StarRating } from '../ui/StarRating'

export function EventTile({ event }: { event: EventSummary }) {
  const date = formatDateParts(event.date, event.timezone)
  const upcoming = isUpcoming(event.date)
  return (
    <article className="event-tile">
      <Link to={`/eventos/${event.id}`} className="event-tile__link">
        <div className="event-tile__visual">
          <EventPoster event={event} />
          <span className="event-tile__date">
            <strong>{date.day}</strong>
            <span>{date.month}</span>
          </span>
          {!upcoming ? <span className="event-tile__past">Ya ocurrió</span> : null}
        </div>
        <div className="event-tile__body">
          <h3 className="event-tile__title">{event.title}</h3>
          <p className="event-tile__meta">
            <span>{event.category}</span>
            <span className="event-tile__dot" aria-hidden="true" />
            <MapPin aria-hidden="true" size={14} />
            <span>
              {event.city}
              {event.department ? `, ${event.department}` : ''}
            </span>
            <span className="event-tile__dot" aria-hidden="true" />
            <span>{date.weekday} {date.time}</span>
          </p>
          <div className="event-tile__foot">
            <span className="event-tile__price">
              {formatCurrency(event.price, event.currency)}
            </span>
            <span className="event-tile__available">
              {event.available > 0 ? `${event.available} cupos` : 'Agotado'}
            </span>
            <StarRating value={event.rating} count={event.reviews_count} />
            <ArrowUpRight aria-hidden="true" size={16} className="event-tile__arrow" />
          </div>
        </div>
      </Link>
    </article>
  )
}

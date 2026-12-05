import type { EventSummary } from '../../lib/types'
import { EventTile } from './EventTile'

export function EventGrid({ events }: { events: EventSummary[] }) {
  return (
    <div className="event-grid">
      {events.map((event) => (
        <EventTile key={event.id} event={event} />
      ))}
    </div>
  )
}

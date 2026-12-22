import { useState } from 'react'
import { categoryTone } from '../../lib/format'
import { cx } from '../../lib/cx'
import type { EventSummary } from '../../lib/types'

interface EventPosterProps {
  event: Pick<EventSummary, 'title' | 'category' | 'image' | 'id'>
  className?: string
  eager?: boolean
}

export function EventPoster({ event, className, eager = false }: EventPosterProps) {
  const [failed, setFailed] = useState(false)
  const tone = categoryTone(event.category)

  if (event.image && !failed) {
    return (
      <div className={cx('event-poster event-poster--image', className)}>
        <img
          src={event.image}
          alt={`Cartel de ${event.title}`}
          loading={eager ? 'eager' : 'lazy'}
          onError={() => setFailed(true)}
        />
      </div>
    )
  }

  return (
    <div className={cx('event-poster', `event-poster--${tone}`, className)} aria-hidden="true">
      <span className="event-poster__grid" />
      <span className="event-poster__category">{event.category}</span>
      <span className="event-poster__title">{event.title}</span>
      <span className="event-poster__mark">ER</span>
      <span className="event-poster__code">{event.id.slice(0, 4).toUpperCase()}</span>
    </div>
  )
}

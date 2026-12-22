import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import {
  CalendarDays,
  Clock,
  Heart,
  MapPin,
  Share2,
  Ticket,
  Users,
} from 'lucide-react'
import { useEvent } from '../hooks/events'
import { useFavorites, useToggleFavorite } from '../hooks/community'
import { usePageTitle } from '../hooks/usePageTitle'
import { useSession } from '../state/session'
import { useToast } from '../state/toast'
import {
  formatDate,
  formatDateParts,
  formatEventTimeZone,
  formatWeekday,
  isUpcoming,
  plural,
} from '../lib/format'
import { errorMessage } from '../lib/errors'
import { BookingPanel } from '../components/booking/BookingPanel'
import { EventPoster } from '../components/events/EventPoster'
import { ReviewSection } from '../components/events/ReviewSection'
import { Badge } from '../components/ui/Badge'
import { ErrorState } from '../components/ui/ErrorState'
import { Skeleton } from '../components/ui/Loading'
import { StarRating } from '../components/ui/StarRating'
import { Button } from '../components/ui/Button'

export function EventDetailPage() {
  const { eventId } = useParams()
  const event = useEvent(eventId)
  const { user } = useSession()
  const { push } = useToast()
  const favorites = useFavorites(user?.role === 'CLIENT' ? user.id : undefined)
  const toggleFavorite = useToggleFavorite(user?.id)
  const [copied, setCopied] = useState(false)

  usePageTitle(event.data?.title)

  useEffect(() => {
    if (!copied) return
    const timer = window.setTimeout(() => setCopied(false), 2200)
    return () => window.clearTimeout(timer)
  }, [copied])

  if (event.isLoading) {
    return (
      <div className="page page--detail">
        <Skeleton className="detail-skeleton__poster" />
        <div className="detail-skeleton__copy">
          <Skeleton className="detail-skeleton__line" />
          <Skeleton className="detail-skeleton__title" />
          <Skeleton className="detail-skeleton__line" />
          <Skeleton className="detail-skeleton__line" />
        </div>
      </div>
    )
  }

  if (event.isError || !event.data) {
    return (
      <div className="page">
        <ErrorState
          title="No encontramos este evento"
          message="Puede que el enlace esté mal escrito o que el evento ya no esté disponible."
          onRetry={() => event.refetch()}
        />
        <Link to="/eventos" className="btn btn--outline">
          Volver a la cartelera
        </Link>
      </div>
    )
  }

  const data = event.data
  const date = formatDateParts(data.date, data.timezone)
  const favorite = favorites.data?.some((item) => item.id === data.id) ?? false
  const upcoming = isUpcoming(data.date)
  const location = [data.city, data.department, data.country].filter(Boolean).join(', ')

  const share = async () => {
    const url = window.location.href
    try {
      await navigator.clipboard.writeText(url)
      setCopied(true)
      push('success', 'Enlace copiado', 'Compártelo con quien quieras invitar.')
    } catch {
      push('error', 'No se pudo copiar el enlace', 'Copia la dirección desde el navegador.')
    }
  }

  const onFavorite = () => {
    if (!user || user.role !== 'CLIENT') return
    toggleFavorite.mutate(
      { eventId: data.id, favorite: !favorite },
      {
        onSuccess: () =>
          push(
            'success',
            favorite ? 'Evento quitado de favoritos' : 'Evento guardado en favoritos',
          ),
        onError: (mutationError) =>
          push('error', 'No se pudo actualizar favoritos', errorMessage(mutationError)),
      },
    )
  }

  return (
    <div className="page page--detail">
      <nav className="breadcrumb" aria-label="Migas de pan">
        <Link to="/eventos">Cartelera</Link>
        <span aria-hidden="true">/</span>
        <span>{data.category}</span>
      </nav>

      <div className="detail-layout">
        <header className="detail-header detail-area-header">
          <div className="detail-header__tags">
            <Badge tone="ink">{data.category}</Badge>
            {data.is_finished ? (
              <Badge tone="muted">Evento finalizado</Badge>
            ) : data.is_started ? (
              <Badge tone="signal">Evento en curso</Badge>
            ) : !upcoming ? (
              <Badge tone="muted">Evento finalizado</Badge>
            ) : null}
            {data.available === 0 ? <Badge tone="danger">Agotado</Badge> : null}
          </div>
          <h1>{data.title}</h1>
          <div className="detail-header__meta">
            <span>
              <CalendarDays aria-hidden="true" size={16} />
              {formatDate(
                data.date,
                { dateStyle: 'long', timeStyle: 'short' },
                data.timezone,
              )}{' '}
              · {formatEventTimeZone(data.timezone)}
            </span>
            <span>
              <MapPin aria-hidden="true" size={16} />
              {location}
            </span>
            {data.company_name ? (
              <Link to={`/perfiles/${data.company_id}`} className="detail-header__company">
                {data.company_name}
              </Link>
            ) : null}
            <StarRating value={data.rating} count={data.reviews_count} />
          </div>
        </header>

        <EventPoster event={data} eager className="detail-poster detail-area-poster" />

        <div className="detail-actions detail-area-actions">
          {user?.role === 'CLIENT' ? (
            <Button
              variant={favorite ? 'ink' : 'outline'}
              onClick={onFavorite}
              loading={toggleFavorite.isPending}
              icon={<Heart size={16} fill={favorite ? 'currentColor' : 'none'} />}
              aria-pressed={favorite}
            >
              {favorite ? 'Guardado' : 'Guardar en favoritos'}
            </Button>
          ) : null}
          <Button variant="ghost" onClick={share} icon={<Share2 size={16} />}>
            {copied ? 'Enlace copiado' : 'Compartir'}
          </Button>
        </div>

        <aside className="detail-aside detail-area-aside">
          <div className="detail-aside__date">
            <strong>{date.day}</strong>
            <span>{date.month}</span>
            <span>{formatWeekday(data.date, data.timezone)}</span>
          </div>
          <BookingPanel event={data} />
          <p className="detail-aside__note">
            {plural(data.available, 'Queda 1 cupo', `Quedan ${data.available} cupos`)} para este
            evento.
          </p>
        </aside>

        <div className="detail-area-main">
          <section className="detail-section">
            <h2>Sobre la experiencia</h2>
            {data.description ? (
              data.description
                .split('\n')
                .filter(Boolean)
                .map((paragraph, index) => <p key={index}>{paragraph}</p>)
            ) : (
              <p className="muted">
                La empresa organizadora todavía no añadió una descripción. Consulta los datos de
                fecha, lugar y cupo antes de reservar.
              </p>
            )}
          </section>

          <section className="detail-section detail-facts">
            <h2>Antes de reservar</h2>
            <dl className="fact-list">
              <div>
                <dt>
                  <Clock aria-hidden="true" size={17} /> Fecha y hora
                </dt>
                <dd>
                  {formatDate(
                    data.date,
                    { dateStyle: 'long', timeStyle: 'short' },
                    data.timezone,
                  )}
                </dd>
              </div>
              <div>
                <dt>
                  <Clock aria-hidden="true" size={17} /> Finalización
                </dt>
                <dd>
                  {data.ends_at
                    ? formatDate(
                        data.ends_at,
                        { dateStyle: 'long', timeStyle: 'short' },
                        data.timezone,
                      )
                    : 'No definida'}
                </dd>
              </div>
              <div>
                <dt>
                  <Clock aria-hidden="true" size={17} /> Zona horaria
                </dt>
                <dd>{formatEventTimeZone(data.timezone)}</dd>
              </div>
              <div>
                <dt>
                  <MapPin aria-hidden="true" size={17} /> Lugar
                </dt>
                <dd>{location}</dd>
              </div>
              <div>
                <dt>
                  <Users aria-hidden="true" size={17} /> Cupo
                </dt>
                <dd>
                  {data.available} de {data.capacity} cupos disponibles
                </dd>
              </div>
              <div>
                <dt>
                  <Ticket aria-hidden="true" size={17} /> Cancelación
                </dt>
                <dd>
                  El titular puede cancelar una reserva confirmada. El cupo se libera y la empresa
                  revisa el movimiento; no hay reembolso automático.
                </dd>
              </div>
            </dl>
          </section>

          <ReviewSection eventId={data.id} user={user} />
        </div>
      </div>
    </div>
  )
}

import { useMemo, useState } from 'react'
import { Link, Navigate } from 'react-router-dom'
import {
  ArrowRight,
  CalendarDays,
  Heart,
  MapPin,
  Sparkles,
  Ticket,
  UserRound,
} from 'lucide-react'
import { useSession } from '../state/session'
import { useToast } from '../state/toast'
import { usePageTitle } from '../hooks/usePageTitle'
import {
  useCancelBooking,
  useClientBookings,
} from '../hooks/bookings'
import { useFavorites, useRecommendations, useToggleFavorite } from '../hooks/community'
import {
  bookingKindLabels,
  bookingStatusLabels,
  bookingStatusTones,
  formatCurrency,
  formatDate,
  formatDateParts,
  formatWeekday,
  isUpcoming,
} from '../lib/format'
import { errorMessage } from '../lib/errors'
import type { Booking, BookingStatus } from '../lib/types'
import { Badge } from '../components/ui/Badge'
import { Button } from '../components/ui/Button'
import { ConfirmDialog } from '../components/ui/ConfirmDialog'
import { Field } from '../components/ui/Field'
import { Textarea } from '../components/ui/Textarea'
import { EmptyState } from '../components/ui/EmptyState'
import { ErrorState } from '../components/ui/ErrorState'
import { Loading, Skeleton } from '../components/ui/Loading'
import { EventPoster } from '../components/events/EventPoster'
import { EventGrid } from '../components/events/EventGrid'

type BookingFilter = 'all' | BookingStatus

const filters: Array<{ value: BookingFilter; label: string }> = [
  { value: 'all', label: 'Todas' },
  { value: 'CONFIRMED', label: 'Confirmadas' },
  { value: 'COMPLETED', label: 'Asistidas' },
  { value: 'CANCELLED', label: 'Canceladas' },
]

export function ClientPage() {
  const { user, status } = useSession()
  const { push } = useToast()
  const [filter, setFilter] = useState<BookingFilter>('all')
  const [toCancel, setToCancel] = useState<Booking | null>(null)
  const [cancelReason, setCancelReason] = useState('')
  const bookings = useClientBookings(user?.role === 'CLIENT' ? user.id : undefined)
  const favorites = useFavorites(user?.role === 'CLIENT' ? user.id : undefined)
  const recommendations = useRecommendations(
    user?.role === 'CLIENT' ? user.id : undefined,
  )
  const cancel = useCancelBooking()
  const toggleFavorite = useToggleFavorite(user?.id)

  usePageTitle('Mi panel')

  const nextBooking = useMemo(
    () =>
      bookings.data
        ?.filter(
          (booking) =>
            booking.status === 'CONFIRMED' && booking.event && isUpcoming(booking.event.date),
        )
        .sort(
          (a, b) =>
            new Date(a.event?.date ?? '').getTime() - new Date(b.event?.date ?? '').getTime(),
        )[0],
    [bookings.data],
  )

  if (status === 'loading') {
    return (
      <div className="page">
        <Loading label="Cargando tu panel" />
      </div>
    )
  }

  if (status === 'unconfigured') {
    return <Navigate to="/ingresar" replace />
  }

  if (status === 'needs-profile') {
    return <Navigate to="/completar-perfil?next=%2Fpanel" replace />
  }

  if (!user) {
    return <Navigate to="/ingresar?next=%2Fpanel" replace />
  }

  if (user.role !== 'CLIENT') {
    return (
      <div className="page">
        <EmptyState
          icon={<UserRound size={24} />}
          title="Este panel es para clientes"
          description={
            user.role === 'ADMIN'
              ? 'La cuenta administrativa todavía no tiene un panel propio. El panel administrativo no está disponible en esta versión.'
              : 'Tu cuenta es de empresa. La mesa de operación está en el panel de empresa.'
          }
          action={
            <Link
              to={user.role === 'ADMIN' ? '/perfil' : '/empresa'}
              className="btn btn--primary"
            >
              {user.role === 'ADMIN' ? 'Mi cuenta' : 'Ir al panel de empresa'}
            </Link>
          }
        />
      </div>
    )
  }

  const allBookings = bookings.data ?? []
  const visibleBookings = allBookings.filter((booking) =>
    filter === 'all' ? true : booking.status === filter,
  )
  const activeCount = allBookings.filter((booking) => booking.status === 'CONFIRMED').length
  const completedCount = allBookings.filter((booking) => booking.status === 'COMPLETED').length
  const favoriteList = favorites.data ?? []
  const recommendedEvents = recommendations.data?.map((item) => item.event) ?? []

  const confirmCancel = () => {
    if (!toCancel) return
    cancel.mutate(
      { bookingId: toCancel.id, reason: cancelReason.trim() || undefined },
      {
        onSuccess: () => {
          setToCancel(null)
          setCancelReason('')
          push('success', 'Reserva cancelada', 'El cupo volvió a quedar disponible.')
        },
        onError: (mutationError) =>
          push('error', 'No se pudo cancelar', errorMessage(mutationError)),
      },
    )
  }

  const removeFavorite = (eventId: string) => {
    toggleFavorite.mutate(
      { eventId, favorite: false },
      {
        onSuccess: () => push('success', 'Evento quitado de favoritos'),
        onError: (mutationError) =>
          push('error', 'No se pudo actualizar favoritos', errorMessage(mutationError)),
      },
    )
  }

  return (
    <div className="page page--panel">
      <header className="page-heading page-heading--split">
        <div>
          <h1>Hola, {user.name.split(' ')[0]}.</h1>
          <p className="page-heading__lede">
            Tus reservas, tiquetes y eventos guardados en un solo lugar.
          </p>
        </div>
        <div className="panel-actions">
          <Link to="/perfil" className="btn btn--outline btn--sm">
            <UserRound aria-hidden="true" size={15} />
            Mi perfil
          </Link>
          <Link to="/eventos" className="btn btn--ink btn--sm">
            Explorar eventos
          </Link>
        </div>
      </header>

      {bookings.isLoading ? (
        <Skeleton className="panel-hero-skeleton" />
      ) : bookings.isError ? (
        <ErrorState
          title="No pudimos cargar tus reservas"
          message={errorMessage(bookings.error)}
          onRetry={() => bookings.refetch()}
        />
      ) : nextBooking?.event ? (
        <section className="next-ticket">
          <div className="next-ticket__date">
            <strong>{formatDateParts(nextBooking.event.date, nextBooking.event.timezone).day}</strong>
            <span>{formatDateParts(nextBooking.event.date, nextBooking.event.timezone).month}</span>
            <small>{formatWeekday(nextBooking.event.date, nextBooking.event.timezone)}</small>
          </div>
          <div className="next-ticket__body">
            <div className="next-ticket__title-row">
              <h2>{nextBooking.event.title}</h2>
              <Badge tone="lime">Próxima experiencia</Badge>
            </div>
            <p>
              <MapPin aria-hidden="true" size={15} /> {nextBooking.event.city} ·{' '}
              {formatDate(
                nextBooking.event.date,
                { dateStyle: 'long', timeStyle: 'short' },
                nextBooking.event.timezone,
              )}
            </p>
            <p className="next-ticket__meta">
              {nextBooking.quantity} {nextBooking.quantity === 1 ? 'persona' : 'personas'} ·{' '}
              {bookingKindLabels[nextBooking.kind]}
            </p>
          </div>
          <div className="next-ticket__stub">
            <span>Código</span>
            <strong>{nextBooking.ticket_code}</strong>
            <Link to={`/tiquete/${nextBooking.id}`} className="btn btn--primary btn--sm">
              <Ticket aria-hidden="true" size={15} />
              Ver tiquete
            </Link>
          </div>
        </section>
      ) : (
        <section className="next-ticket next-ticket--empty">
          <div className="next-ticket__body">
            <h2>Todavía no tienes una reserva activa</h2>
            <p>Cuando reserves un evento, tu próximo tiquete aparecerá aquí.</p>
          </div>
          <Link to="/eventos" className="btn btn--primary">
            Explorar la cartelera
            <ArrowRight aria-hidden="true" size={16} />
          </Link>
        </section>
      )}

      <dl className="panel-stats">
        <div>
          <dt>Reservas activas</dt>
          <dd>{bookings.isLoading ? '—' : activeCount}</dd>
        </div>
        <div>
          <dt>Experiencias vividas</dt>
          <dd>{bookings.isLoading ? '—' : completedCount}</dd>
        </div>
        <div>
          <dt>Eventos guardados</dt>
          <dd>{favorites.isLoading ? '—' : favoriteList.length}</dd>
        </div>
        <div>
          <dt>Cuenta</dt>
          <dd className="panel-stats__text">{user.email}</dd>
        </div>
      </dl>

      <section className="panel-section" id="reservas">
        <div className="section-heading">
          <h2>Mis reservas</h2>
          <div className="filter-tabs" role="group" aria-label="Filtrar reservas">
            {filters.map((option) => (
              <button
                key={option.value}
                type="button"
                className={filter === option.value ? 'filter-tab is-active' : 'filter-tab'}
                onClick={() => setFilter(option.value)}
                aria-pressed={filter === option.value}
              >
                {option.label}
              </button>
            ))}
          </div>
        </div>

        {bookings.isLoading ? (
          <Loading label="Cargando reservas" />
        ) : visibleBookings.length === 0 ? (
          <EmptyState
            icon={<Ticket size={22} />}
            title={allBookings.length === 0 ? 'Todavía no tienes reservas' : 'No hay reservas en este estado'}
            description={
              allBookings.length === 0
                ? 'Explora la cartelera y reserva tu primer cupo. El tiquete quedará guardado en tu panel.'
                : 'Cambia el filtro para ver otras reservas.'
            }
            action={
              <Link to="/eventos" className="btn btn--outline">
                Explorar eventos
              </Link>
            }
          />
        ) : (
          <ul className="booking-list">
            {visibleBookings.map((booking) => (
              <li key={booking.id} className="booking-row">
                <div className="booking-row__date">
                  {booking.event ? (
                    <>
                      <strong>{formatDateParts(booking.event.date, booking.event.timezone).day}</strong>
                      <span>{formatDateParts(booking.event.date, booking.event.timezone).month}</span>
                    </>
                  ) : (
                    <strong>—</strong>
                  )}
                </div>
                <div className="booking-row__body">
                  <div className="booking-row__head">
                    <h3>{booking.event?.title ?? 'Evento no disponible'}</h3>
                    <Badge tone={bookingStatusTones[booking.status]}>
                      {bookingStatusLabels[booking.status]}
                    </Badge>
                  </div>
                  <p className="booking-row__meta">
                    {booking.company?.name ?? 'Organizador'} · {booking.event?.city ?? 'Ciudad'} ·{' '}
                    {booking.quantity} {booking.quantity === 1 ? 'persona' : 'personas'} ·{' '}
                    {bookingKindLabels[booking.kind]}
                  </p>
                  <p className="booking-row__code">
                    <span>Tiquete</span> <code>{booking.ticket_code}</code>
                    <span className="booking-row__total">
                      {formatCurrency(booking.total, booking.event?.currency ?? 'COP')}
                    </span>
                  </p>
                </div>
                <div className="booking-row__actions">
                  <Link to={`/tiquete/${booking.id}`} className="btn btn--outline btn--sm">
                    Ver tiquete
                  </Link>
                  {booking.status === 'CONFIRMED' && booking.can_cancel ? (
                    <Button
                      variant="ghost"
                      size="sm"
                      onClick={() => {
                        setCancelReason('')
                        setToCancel(booking)
                      }}
                      disabled={cancel.isPending}
                    >
                      Cancelar
                    </Button>
                  ) : booking.status === 'CONFIRMED' ? (
                    <span className="section-note">
                      {booking.cancel_blocked_reason ?? 'Cancelación no disponible'}
                    </span>
                  ) : null}
                  {booking.status === 'COMPLETED' && booking.event ? (
                    <Link
                      to={`/eventos/${booking.event.id}#reviews`}
                      className="btn btn--ghost btn--sm"
                    >
                      Reseñar
                    </Link>
                  ) : null}
                </div>
              </li>
            ))}
          </ul>
        )}
      </section>

      <section className="panel-section" id="favoritos">
        <div className="section-heading">
          <h2>Eventos guardados</h2>
          <span className="section-count">{favoriteList.length}</span>
        </div>
        {favorites.isLoading ? (
          <Loading label="Cargando favoritos" />
        ) : favorites.isError ? (
          <ErrorState
            message="No pudimos cargar tus favoritos."
            onRetry={() => favorites.refetch()}
            compact
          />
        ) : favoriteList.length === 0 ? (
          <EmptyState
            icon={<Heart size={22} />}
            title="Tu lista de favoritos está vacía"
            description="Guarda eventos desde su ficha para encontrarlos rápido cuando decidas reservar."
            action={
              <Link to="/eventos" className="btn btn--outline">
                Descubrir eventos
              </Link>
            }
            compact
          />
        ) : (
          <ul className="favorite-list">
            {favoriteList.map((event) => (
              <li key={event.id} className="favorite-row">
                <EventPoster event={event} className="favorite-row__poster" />
                <div className="favorite-row__body">
                  <Link to={`/eventos/${event.id}`} className="favorite-row__title">
                    {event.title}
                  </Link>
                  <p>
                    {formatDate(
                      event.date,
                      { dateStyle: 'medium', timeStyle: 'short' },
                      event.timezone,
                    )} ·{' '}
                    {event.city}
                  </p>
                </div>
                <span className="favorite-row__price">
                  {formatCurrency(event.price, event.currency)}
                </span>
                <Button
                  variant="ghost"
                  size="sm"
                  onClick={() => removeFavorite(event.id)}
                  loading={toggleFavorite.isPending}
                >
                  Quitar
                </Button>
              </li>
            ))}
          </ul>
        )}
      </section>

      <section className="panel-section" id="recomendaciones">
        <div className="section-heading">
          <div className="section-heading__with-icon">
            <Sparkles aria-hidden="true" size={18} />
            <h2>Para ti</h2>
          </div>
          <span className="section-note">Según tus reservas y tu ciudad</span>
        </div>
        {recommendations.isLoading ? (
          <Loading label="Buscando recomendaciones" />
        ) : recommendations.isError ? (
          <ErrorState
            message="No pudimos calcular recomendaciones con tu historial."
            onRetry={() => recommendations.refetch()}
            compact
          />
        ) : recommendedEvents.length === 0 ? (
          <EmptyState
            icon={<CalendarDays size={22} />}
            title="Aún no hay recomendaciones"
            description="Cuando reserves o guardes eventos, empezaremos a sugerir experiencias parecidas."
            compact
          />
        ) : (
          <EventGrid events={recommendedEvents.slice(0, 3)} />
        )}
      </section>

      <ConfirmDialog
        open={Boolean(toCancel)}
        title="Cancelar reserva"
        description={
          toCancel?.event
            ? `${toCancel.event.title} · ${toCancel.quantity} ${
                toCancel.quantity === 1 ? 'persona' : 'personas'
              }`
            : 'Esta acción libera el cupo de la reserva.'
        }
        confirmLabel="Sí, cancelar reserva"
        tone="danger"
        loading={cancel.isPending}
        onConfirm={confirmCancel}
        onClose={() => {
          setToCancel(null)
          setCancelReason('')
        }}
      >
        <p className="dialog__note">
          El cupo se libera para otras personas y la empresa verá el movimiento como cancelación
          pendiente de revisión. No hay reembolso automático.
        </p>
        <Field
          label="Motivo (opcional)"
          htmlFor="cancel-reason"
          hint="Ayuda a la empresa a entender la cancelación. Máximo 500 caracteres."
        >
          <Textarea
            id="cancel-reason"
            value={cancelReason}
            onChange={(event) => setCancelReason(event.target.value)}
            maxLength={500}
            rows={3}
            placeholder="Cuéntanos brevemente por qué cancelas."
          />
        </Field>
      </ConfirmDialog>
    </div>
  )
}

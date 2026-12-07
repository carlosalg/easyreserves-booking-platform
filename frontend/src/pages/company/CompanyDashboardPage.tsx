import { Link } from 'react-router-dom'
import {
  ArrowRight,
  CalendarDays,
  Plus,
  Ticket,
  TrendingUp,
  Users,
} from 'lucide-react'
import { useSession } from '../../state/session'
import { useCompanyBookings, useCompanyDashboard, useCompanyFinance } from '../../hooks/company'
import { usePageTitle } from '../../hooks/usePageTitle'
import {
  daysUntil,
  formatCurrency,
  formatDateParts,
  formatNumber,
  isUpcoming,
} from '../../lib/format'
import { errorMessage } from '../../lib/errors'
import { EventPoster } from '../../components/events/EventPoster'
import { BookingTable } from '../../components/company/BookingTable'
import { CompanyPageHeader } from '../../components/company/CompanyPageHeader'
import { EventTable } from '../../components/company/EventTable'
import { ErrorState } from '../../components/ui/ErrorState'
import { EmptyState } from '../../components/ui/EmptyState'
import { Skeleton } from '../../components/ui/Loading'

export function CompanyDashboardPage() {
  const { user } = useSession()
  const companyId = user?.id
  const dashboard = useCompanyDashboard(companyId)
  const bookings = useCompanyBookings(companyId)
  const finance = useCompanyFinance(companyId)
  usePageTitle('Resumen de operación')

  if (dashboard.isLoading) {
    return (
      <div className="company-page">
        <Skeleton className="company-heading-skeleton" />
        <Skeleton className="company-block-skeleton" />
        <Skeleton className="company-block-skeleton" />
      </div>
    )
  }

  if (dashboard.isError || !dashboard.data) {
    return (
      <div className="company-page">
        <ErrorState
          title="No pudimos cargar la operación"
          message={errorMessage(dashboard.error)}
          onRetry={() => dashboard.refetch()}
        />
      </div>
    )
  }

  const data = dashboard.data
  const nextEvent = data.events
    .filter((event) => isUpcoming(event.date))
    .sort((a, b) => new Date(a.date).getTime() - new Date(b.date).getTime())[0]
  const occupancy = nextEvent
    ? Math.round((nextEvent.reserved / Math.max(1, nextEvent.capacity)) * 100)
    : 0
  const recentBookings = bookings.data?.slice(0, 6) ?? []
  const today = new Intl.DateTimeFormat('es-CO', {
    weekday: 'long',
    day: 'numeric',
    month: 'long',
  }).format(new Date())

  return (
    <div className="company-page">
      <CompanyPageHeader
        title="Resumen de operación"
        description={`${today.charAt(0).toUpperCase()}${today.slice(1)} · lo que está pasando en tu cartelera.`}
        actions={
          <Link to="/empresa/eventos/nuevo" className="btn btn--primary btn--sm">
            <Plus aria-hidden="true" size={15} />
            Crear evento
          </Link>
        }
      />

      <dl className="company-kpis">
        <div>
          <dt>
            <CalendarDays aria-hidden="true" size={15} /> Eventos
          </dt>
          <dd>
            {data.events.length}
            <small>{data.events.filter((event) => isUpcoming(event.date)).length} por venir</small>
          </dd>
        </div>
        <div>
          <dt>
            <Ticket aria-hidden="true" size={15} /> Reservas activas
          </dt>
          <dd>
            {formatNumber(data.active_bookings)}
            <small>{data.cancelled} canceladas</small>
          </dd>
        </div>
        <div>
          <dt>
            <Users aria-hidden="true" size={15} /> Cupos apartados
          </dt>
          <dd>
            {formatNumber(data.attendee_reservations)}
            <small>Reservas activas</small>
          </dd>
        </div>
        <div>
          <dt>
            <TrendingUp aria-hidden="true" size={15} /> Ventas registradas
          </dt>
          <dd>
            {formatCurrency(data.recorded_sales, user?.currency ?? 'COP')}
            <small>Pendientes de cobro</small>
          </dd>
        </div>
      </dl>

      {nextEvent ? (
        <section className="company-next">
          <div className="company-next__visual">
            <EventPoster event={nextEvent} className="company-next__poster" />
          </div>
          <div className="company-next__body">
            <h2>{nextEvent.title}</h2>
            <p>
              {formatDateParts(nextEvent.date, nextEvent.timezone).day}{' '}
              {formatDateParts(nextEvent.date, nextEvent.timezone).month} ·{' '}
              {formatDateParts(nextEvent.date, nextEvent.timezone).time} · {nextEvent.city}
            </p>
            <div className="company-next__progress">
              <span className="company-next__progress-bar">
                <span style={{ width: `${Math.min(100, occupancy)}%` }} />
              </span>
              <span>
                {nextEvent.reserved} de {nextEvent.capacity} cupos · {occupancy} %
              </span>
            </div>
            <p className="company-next__countdown">
              Próximo evento ·{' '}
              {daysUntil(nextEvent.date, nextEvent.timezone) === 0
                ? 'es hoy'
                : `faltan ${daysUntil(nextEvent.date, nextEvent.timezone)} días`}
            </p>
          </div>
          <div className="company-next__actions">
            <Link to={`/empresa/eventos/${nextEvent.id}`} className="btn btn--primary btn--sm">
              Abrir gestión
              <ArrowRight aria-hidden="true" size={15} />
            </Link>
            <Link
              to={`/eventos/${nextEvent.id}`}
              className="btn btn--ghost btn--sm"
            >
              Ver página pública
            </Link>
          </div>
        </section>
      ) : (
        <EmptyState
          icon={<CalendarDays size={24} />}
          title="Aún no tienes eventos por venir"
          description="Publica una fecha, define el cupo y abre la reserva. Tu próximo evento aparecerá aquí con su ocupación."
          action={
            <Link to="/empresa/eventos/nuevo" className="btn btn--primary">
              Crear el primer evento
            </Link>
          }
        />
      )}

      <section className="company-section">
        <div className="company-section__head">
          <h2>Eventos</h2>
          <Link to="/empresa/eventos" className="text-link">
            Ver todos <ArrowRight aria-hidden="true" size={14} />
          </Link>
        </div>
        <EventTable
          events={data.events}
          emptyAction={
            <Link to="/empresa/eventos/nuevo" className="btn btn--primary btn--sm">
              Crear evento
            </Link>
          }
        />
      </section>

      <section className="company-section">
        <div className="company-section__head">
          <h2>Últimas reservas</h2>
          <Link to="/empresa/reservas" className="text-link">
            Ver todas <ArrowRight aria-hidden="true" size={14} />
          </Link>
        </div>
        {bookings.isError ? (
          <ErrorState
            message={errorMessage(bookings.error)}
            onRetry={() => bookings.refetch()}
            compact
          />
        ) : (
          <BookingTable
            bookings={recentBookings}
            showEvent
            emptyTitle="Aún no hay reservas"
            emptyDescription="Comparte la página pública de tu evento para empezar a recibir reservas."
          />
        )}
      </section>

      {finance.data ? (
        <section className="company-section company-note">
          <div>
            <h2>Estado financiero</h2>
            <p>
              Resultado operativo estimado:{' '}
              <strong>{formatCurrency(finance.data.summary.net, finance.data.currency)}</strong>. Las ventas están
              registradas como pendientes de cobro; las cancelaciones requieren revisión.
            </p>
          </div>
          <Link to="/empresa/finanzas" className="btn btn--outline btn--sm">
            Abrir finanzas
          </Link>
        </section>
      ) : null}
    </div>
  )
}

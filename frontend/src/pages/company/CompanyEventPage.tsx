import { useMemo, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { ArrowLeft, Download, ExternalLink } from 'lucide-react'
import { useSession } from '../../state/session'
import { useToast } from '../../state/toast'
import { useEvent } from '../../hooks/events'
import {
  useAddExpense,
  useCompanyBookings,
  useCompanyFinance,
  useMarkAttendance,
} from '../../hooks/company'
import { usePageTitle } from '../../hooks/usePageTitle'
import { formatDate, formatEventTimeZone, formatNumber } from '../../lib/format'
import { downloadBookingsCsv } from '../../lib/csv'
import { errorMessage } from '../../lib/errors'
import type { Booking } from '../../lib/types'
import { EventPoster } from '../../components/events/EventPoster'
import { BookingTable } from '../../components/company/BookingTable'
import { ExpenseForm } from '../../components/company/ExpenseForm'
import { FinanceSummary } from '../../components/company/FinanceSummary'
import { TransactionTable } from '../../components/company/TransactionTable'
import { Badge } from '../../components/ui/Badge'
import { Button } from '../../components/ui/Button'
import { ConfirmDialog } from '../../components/ui/ConfirmDialog'
import { ErrorState } from '../../components/ui/ErrorState'
import { Skeleton } from '../../components/ui/Loading'

type Tab = 'reservas' | 'finanzas'

export function CompanyEventPage() {
  const { eventId } = useParams()
  const { user } = useSession()
  const { push } = useToast()
  const event = useEvent(eventId)
  const bookings = useCompanyBookings(user?.id)
  const finance = useCompanyFinance(user?.id)
  const markAttendance = useMarkAttendance(user?.id)
  const addExpense = useAddExpense(user?.id)
  const [tab, setTab] = useState<Tab>('reservas')
  const [attend, setAttend] = useState<Booking | null>(null)

  usePageTitle(event.data?.title ?? 'Evento')

  const eventBookings = useMemo(
    () => bookings.data?.filter((booking) => booking.event_id === eventId) ?? [],
    [bookings.data, eventId],
  )
  const eventFinance = finance.data?.events.find((row) => row.id === eventId)
  const transactions = useMemo(
    () => finance.data?.transactions.filter((entry) => entry.event_id === eventId) ?? [],
    [finance.data, eventId],
  )

  if (!user) return null

  if (event.isLoading) {
    return (
      <div className="company-page">
        <Skeleton className="company-heading-skeleton" />
        <Skeleton className="company-block-skeleton" />
      </div>
    )
  }

  if (event.isError || !event.data) {
    return (
      <div className="company-page">
        <ErrorState
          title="No pudimos abrir el evento"
          message={errorMessage(event.error)}
          onRetry={() => event.refetch()}
        />
      </div>
    )
  }

  if (event.data.company_id !== user.id) {
    return (
      <div className="company-page">
        <ErrorState
          title="Este evento no pertenece a tu empresa"
          message="La sesión actual no tiene acceso a la gestión de este evento."
        />
        <Link to="/empresa/eventos" className="btn btn--outline">
          Volver a mis eventos
        </Link>
      </div>
    )
  }

  const data = event.data
  const occupancy = Math.round((data.reserved / Math.max(1, data.capacity)) * 100)
  const confirmed = eventBookings.filter((booking) => booking.status === 'CONFIRMED')
  const attended = eventBookings.filter((booking) => booking.status === 'COMPLETED')

  const confirmAttendance = () => {
    if (!attend) return
    markAttendance.mutate(attend.id, {
      onSuccess: () => {
        push('success', 'Asistencia confirmada', `Tiquete ${attend.ticket_code} marcado.`)
        setAttend(null)
      },
      onError: (mutationError) => {
        push('error', 'No se pudo marcar la asistencia', errorMessage(mutationError))
        setAttend(null)
      },
    })
  }

  return (
    <div className="company-page">
      <Link to="/empresa/eventos" className="text-link">
        <ArrowLeft aria-hidden="true" size={15} />
        Volver a eventos
      </Link>

      <header className="company-event-head">
        <EventPoster event={data} className="company-event-head__poster" />
        <div className="company-event-head__body">
          <div className="company-event-head__tags">
            <Badge tone={data.status === 'PUBLISHED' ? 'success' : 'muted'}>
              {data.status === 'PUBLISHED' ? 'Publicado' : data.status}
            </Badge>
            <Badge tone="ink">{data.category}</Badge>
          </div>
          <h1>{data.title}</h1>
          <p>
            {formatDate(
              data.date,
              { dateStyle: 'full', timeStyle: 'short' },
              data.timezone,
            )}{' '}
            · {data.city}
            {data.zone ? `, ${data.zone}` : ''}
            {' · '}
            {data.ends_at
              ? `Finaliza ${formatDate(
                  data.ends_at,
                  { dateStyle: 'full', timeStyle: 'short' },
                  data.timezone,
                )}`
              : 'Finalización no definida'}
            {' · '}
            {formatEventTimeZone(data.timezone)}
          </p>
          <div className="company-event-head__actions">
            <Link to={`/eventos/${data.id}`} className="btn btn--outline btn--sm">
              <ExternalLink aria-hidden="true" size={14} />
              Página pública
            </Link>
            <Button
              variant="ghost"
              size="sm"
              icon={<Download size={14} />}
              onClick={() => downloadBookingsCsv(eventBookings, data.title)}
              disabled={eventBookings.length === 0}
            >
              Exportar reservas
            </Button>
          </div>
        </div>
      </header>

      <dl className="event-metrics">
        <div>
          <dt>Cupo total</dt>
          <dd>{formatNumber(data.capacity)}</dd>
        </div>
        <div>
          <dt>Cupos apartados</dt>
          <dd>{formatNumber(data.reserved)}</dd>
        </div>
        <div>
          <dt>Disponibles</dt>
          <dd>{formatNumber(data.available)}</dd>
        </div>
        <div>
          <dt>Ocupación</dt>
          <dd>{occupancy} %</dd>
        </div>
        <div>
          <dt>Reservas activas</dt>
          <dd>{confirmed.length}</dd>
        </div>
        <div>
          <dt>Asistencias</dt>
          <dd>{attended.length}</dd>
        </div>
      </dl>

      <div className="company-tabs" role="tablist" aria-label="Detalle del evento">
        <button
          type="button"
          role="tab"
          aria-selected={tab === 'reservas'}
          className={tab === 'reservas' ? 'company-tab is-active' : 'company-tab'}
          onClick={() => setTab('reservas')}
        >
          Reservas
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={tab === 'finanzas'}
          className={tab === 'finanzas' ? 'company-tab is-active' : 'company-tab'}
          onClick={() => setTab('finanzas')}
        >
          Finanzas
        </button>
      </div>

      {tab === 'reservas' ? (
        <section className="company-section">
          <div className="company-section__head">
            <h2>Reservas y asistentes</h2>
            <span className="section-count">{eventBookings.length}</span>
          </div>
          {bookings.isError ? (
            <ErrorState
              message={errorMessage(bookings.error)}
              onRetry={() => bookings.refetch()}
              compact
            />
          ) : (
            <BookingTable
              bookings={eventBookings}
              onAttend={setAttend}
              attendingId={markAttendance.isPending ? (attend?.id ?? null) : null}
              emptyTitle="Sin reservas todavía"
              emptyDescription="Comparte la página pública del evento para abrir la reserva."
            />
          )}
        </section>
      ) : (
        <section className="company-section">
          <div className="company-section__head">
            <h2>Finanzas del evento</h2>
          </div>
          {finance.isLoading ? (
            <Skeleton className="company-block-skeleton" />
          ) : finance.isError || !finance.data || !eventFinance ? (
            <ErrorState
              message="No pudimos cargar los movimientos del evento."
              onRetry={() => finance.refetch()}
              compact
            />
          ) : (
            <>
              <FinanceSummary
                finance={{
                  ...finance.data,
                  summary: {
                    sales: eventFinance.sales,
                    cancellations: eventFinance.cancellations,
                    expenses: eventFinance.expenses,
                    net: eventFinance.net,
                  },
                }}
              />
              <ExpenseForm
                events={[data]}
                defaultEventId={data.id}
                loading={addExpense.isPending}
                onSubmit={(eventId, description, amount) => {
                  addExpense.mutate(
                    { eventId, description, amount },
                    {
                      onSuccess: () => push('success', 'Gasto registrado'),
                      onError: (mutationError) =>
                        push('error', 'No se pudo registrar el gasto', errorMessage(mutationError)),
                    },
                  )
                }}
              />
              <h3 className="company-subtitle">Movimientos</h3>
              <TransactionTable transactions={transactions} showEvent={false} />
            </>
          )}
        </section>
      )}

      <ConfirmDialog
        open={Boolean(attend)}
        title="Confirmar asistencia"
        description={
          attend
            ? `${attend.customer?.name ?? 'Cliente'} · tiquete ${attend.ticket_code}`
            : ''
        }
        confirmLabel="Marcar como asistida"
        loading={markAttendance.isPending}
        onConfirm={confirmAttendance}
        onClose={() => setAttend(null)}
      >
        <p className="dialog__note">
          La reserva pasará a estado <strong>Asistida</strong>. Esta acción no se puede deshacer
          desde la interfaz.
        </p>
      </ConfirmDialog>
    </div>
  )
}

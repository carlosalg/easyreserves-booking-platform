import { useMemo, useState } from 'react'
import { useSession } from '../../state/session'
import { useToast } from '../../state/toast'
import {
  useCompanyBookings,
  useCompanyDashboard,
  useMarkAttendance,
} from '../../hooks/company'
import { usePageTitle } from '../../hooks/usePageTitle'
import { errorMessage } from '../../lib/errors'
import type { Booking, BookingStatus } from '../../lib/types'
import { CompanyPageHeader } from '../../components/company/CompanyPageHeader'
import { BookingTable } from '../../components/company/BookingTable'
import { ConfirmDialog } from '../../components/ui/ConfirmDialog'
import { ErrorState } from '../../components/ui/ErrorState'
import { Skeleton } from '../../components/ui/Loading'
import { Search } from 'lucide-react'
import { cx } from '../../lib/cx'

type StatusFilter = 'all' | BookingStatus

const statusFilters: Array<{ value: StatusFilter; label: string }> = [
  { value: 'all', label: 'Todas' },
  { value: 'CONFIRMED', label: 'Confirmadas' },
  { value: 'COMPLETED', label: 'Asistidas' },
  { value: 'CANCELLED', label: 'Canceladas' },
]

export function CompanyBookingsPage() {
  const { user } = useSession()
  const { push } = useToast()
  const bookings = useCompanyBookings(user?.id)
  const dashboard = useCompanyDashboard(user?.id)
  const markAttendance = useMarkAttendance(user?.id)
  const [status, setStatus] = useState<StatusFilter>('all')
  const [eventId, setEventId] = useState('all')
  const [query, setQuery] = useState('')
  const [attend, setAttend] = useState<Booking | null>(null)
  usePageTitle('Reservas')

  const filtered = useMemo(() => {
    const normalized = query.trim().toLowerCase()
    return (bookings.data ?? []).filter((booking) => {
      if (status !== 'all' && booking.status !== status) return false
      if (eventId !== 'all' && booking.event_id !== eventId) return false
      if (normalized) {
        const haystack = [
          booking.ticket_code,
          booking.customer?.name,
          booking.event?.title,
        ]
          .filter(Boolean)
          .join(' ')
          .toLowerCase()
        if (!haystack.includes(normalized)) return false
      }
      return true
    })
  }, [bookings.data, status, eventId, query])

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
      <CompanyPageHeader
        title="Reservas"
        description="Todas las reservas de tus eventos. La asistencia se confirma dentro de la ventana permitida."
      />

      <div className="booking-toolbar">
        <div className="search-field search-field--small">
          <Search aria-hidden="true" size={17} />
          <input
            type="search"
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            placeholder="Buscar por cliente, evento o tiquete"
            aria-label="Buscar reservas"
          />
        </div>
        <label className="filter-select">
          <span>Evento</span>
          <select value={eventId} onChange={(event) => setEventId(event.target.value)}>
            <option value="all">Todos los eventos</option>
            {dashboard.data?.events.map((event) => (
              <option key={event.id} value={event.id}>
                {event.title}
              </option>
            ))}
          </select>
        </label>
        <div className="filter-tabs" role="group" aria-label="Filtrar por estado">
          {statusFilters.map((option) => (
            <button
              key={option.value}
              type="button"
              className={cx('filter-tab', status === option.value && 'is-active')}
              onClick={() => setStatus(option.value)}
              aria-pressed={status === option.value}
            >
              {option.label}
            </button>
          ))}
        </div>
      </div>

      {bookings.isLoading ? (
        <Skeleton className="company-block-skeleton" />
      ) : bookings.isError ? (
        <ErrorState
          message={errorMessage(bookings.error)}
          onRetry={() => bookings.refetch()}
        />
      ) : (
        <>
          <p className="result-count">
            {filtered.length} {filtered.length === 1 ? 'reserva' : 'reservas'}
          </p>
          <BookingTable
            bookings={filtered}
            showEvent
            onAttend={setAttend}
            attendingId={markAttendance.isPending ? (attend?.id ?? null) : null}
            emptyTitle={
              (bookings.data?.length ?? 0) === 0 ? 'Sin reservas todavía' : 'No hay reservas con estos filtros'
            }
            emptyDescription={
              (bookings.data?.length ?? 0) === 0
                ? 'Comparte la página pública de tus eventos para empezar a recibir reservas.'
                : 'Cambia el estado, el evento o la búsqueda.'
            }
          />
        </>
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

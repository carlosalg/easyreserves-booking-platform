import { Link, Navigate, useLocation, useParams } from 'react-router-dom'
import { ArrowLeft, Printer } from 'lucide-react'
import { useTicket } from '../hooks/bookings'
import { useSession } from '../state/session'
import { usePageTitle } from '../hooks/usePageTitle'
import { errorMessage } from '../lib/errors'
import { TicketCard } from '../components/booking/TicketCard'
import { Button } from '../components/ui/Button'
import { ErrorState } from '../components/ui/ErrorState'
import { Loading, Skeleton } from '../components/ui/Loading'

export function TicketPage() {
  const { bookingId } = useParams()
  const { user, status } = useSession()
  const location = useLocation()
  const ticket = useTicket(bookingId, status === 'authenticated' && Boolean(user))
  usePageTitle('Tiquete')

  if (status === 'loading') {
    return (
      <div className="page">
        <Loading label="Validando el acceso al tiquete" />
      </div>
    )
  }

  if (status === 'unconfigured') {
    return <Navigate to="/ingresar" replace />
  }

  if (status === 'needs-profile') {
    return (
      <Navigate
        to={`/completar-perfil?next=${encodeURIComponent(location.pathname)}`}
        replace
      />
    )
  }

  if (!user) {
    return (
      <Navigate
        to={`/ingresar?next=${encodeURIComponent(location.pathname)}`}
        replace
      />
    )
  }

  if (ticket.isLoading) {
    return (
      <div className="page ticket-page">
        <Skeleton className="ticket-skeleton" />
      </div>
    )
  }

  if (ticket.isError || !ticket.data) {
    return (
      <div className="page ticket-page">
        <ErrorState
          title="No encontramos este tiquete"
          message={ticket.error ? errorMessage(ticket.error) : 'El código no corresponde a una reserva disponible.'}
          onRetry={() => ticket.refetch()}
        />
        <Link to="/eventos" className="btn btn--outline">
          Volver a la cartelera
        </Link>
      </div>
    )
  }

  const backPath = user?.role === 'CLIENT' ? '/panel' : user?.role === 'COMPANY' ? '/empresa' : '/eventos'
  const backLabel =
    user?.role === 'CLIENT' ? 'Volver a mi panel' : user?.role === 'COMPANY' ? 'Volver al panel' : 'Volver a la cartelera'

  return (
    <div className="page ticket-page">
      <div className="ticket-page__toolbar">
        <Link to={backPath} className="text-link">
          <ArrowLeft aria-hidden="true" size={15} />
          {backLabel}
        </Link>
        <Button variant="outline" size="sm" icon={<Printer size={15} />} onClick={() => window.print()}>
          Imprimir
        </Button>
      </div>
      <TicketCard ticket={ticket.data} />
      <p className="ticket-page__note">
        Presenta el código de reserva en la entrada. La empresa puede localizar tu tiquete con él.
        Si la reserva se cancela, el código deja de ser válido para el ingreso.
      </p>
    </div>
  )
}

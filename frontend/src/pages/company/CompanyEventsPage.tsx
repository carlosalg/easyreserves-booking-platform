import { Link } from 'react-router-dom'
import { Plus } from 'lucide-react'
import { useSession } from '../../state/session'
import { useCompanyDashboard } from '../../hooks/company'
import { usePageTitle } from '../../hooks/usePageTitle'
import { errorMessage } from '../../lib/errors'
import { CompanyPageHeader } from '../../components/company/CompanyPageHeader'
import { EventTable } from '../../components/company/EventTable'
import { ErrorState } from '../../components/ui/ErrorState'
import { Skeleton } from '../../components/ui/Loading'

export function CompanyEventsPage() {
  const { user } = useSession()
  const dashboard = useCompanyDashboard(user?.id)
  usePageTitle('Eventos')

  return (
    <div className="company-page">
      <CompanyPageHeader
        title="Eventos"
        description="Cada evento es una página pública con su propio cupo, reservas y movimientos."
        actions={
          <Link to="/empresa/eventos/nuevo" className="btn btn--primary btn--sm">
            <Plus aria-hidden="true" size={15} />
            Crear evento
          </Link>
        }
      />

      {dashboard.isLoading ? (
        <Skeleton className="company-block-skeleton" />
      ) : dashboard.isError || !dashboard.data ? (
        <ErrorState
          message={errorMessage(dashboard.error)}
          onRetry={() => dashboard.refetch()}
        />
      ) : (
        <EventTable
          events={dashboard.data.events}
          emptyAction={
            <Link to="/empresa/eventos/nuevo" className="btn btn--primary">
              Crear el primer evento
            </Link>
          }
        />
      )}

      <p className="company-hint">
        La API actual permite crear y consultar eventos. Editar o despublicar un evento todavía no
        está disponible.
      </p>
    </div>
  )
}

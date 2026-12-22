import { Link } from 'react-router-dom'
import { ArrowUpRight } from 'lucide-react'
import { useSession } from '../../state/session'
import { useToast } from '../../state/toast'
import {
  useAddExpense,
  useCompanyDashboard,
  useCompanyFinance,
} from '../../hooks/company'
import { usePageTitle } from '../../hooks/usePageTitle'
import { formatCurrency, formatDate } from '../../lib/format'
import { errorMessage } from '../../lib/errors'
import { CompanyPageHeader } from '../../components/company/CompanyPageHeader'
import { FinanceSummary } from '../../components/company/FinanceSummary'
import { ExpenseForm } from '../../components/company/ExpenseForm'
import { TransactionTable } from '../../components/company/TransactionTable'
import { ErrorState } from '../../components/ui/ErrorState'
import { Skeleton } from '../../components/ui/Loading'
import { EmptyState } from '../../components/ui/EmptyState'

export function CompanyFinancePage() {
  const { user } = useSession()
  const { push } = useToast()
  const finance = useCompanyFinance(user?.id)
  const dashboard = useCompanyDashboard(user?.id)
  const addExpense = useAddExpense(user?.id)
  usePageTitle('Finanzas')

  return (
    <div className="company-page">
      <CompanyPageHeader
        title="Finanzas"
        description="Ventas registradas, cancelaciones y gastos de todos tus eventos. Las ventas están pendientes de cobro."
      />

      {finance.isLoading ? (
        <Skeleton className="company-block-skeleton" />
      ) : finance.isError || !finance.data ? (
        <ErrorState
          message={errorMessage(finance.error)}
          onRetry={() => finance.refetch()}
        />
      ) : (
        <>
          <FinanceSummary finance={finance.data} />

          <section className="company-section">
            <div className="company-section__head">
              <h2>Resultado por evento</h2>
            </div>
            {finance.data.events.length === 0 ? (
              <EmptyState
                title="Aún no hay eventos"
                description="Cuando publiques un evento, aquí verás sus ventas, cancelaciones y gastos."
                action={
                  <Link to="/empresa/eventos/nuevo" className="btn btn--primary btn--sm">
                    Crear evento
                  </Link>
                }
                compact
              />
            ) : (
              <div className="table-wrap">
                <table className="data-table">
                  <thead>
                    <tr>
                      <th>Evento</th>
                      <th>Reservas</th>
                      <th>Ventas</th>
                      <th>Cancelaciones</th>
                      <th>Gastos</th>
                      <th>Resultado</th>
                      <th aria-label="Acciones" />
                    </tr>
                  </thead>
                  <tbody>
                    {finance.data.events.map((row) => (
                      <tr key={row.id}>
                        <td>
                          <span className="table-strong">{row.title}</span>
                          <span className="table-sub">
                            {formatDate(
                              row.date,
                              { dateStyle: 'medium' },
                              row.timezone,
                            )}
                          </span>
                        </td>
                        <td>{row.bookings}</td>
                        <td>{formatCurrency(row.sales, finance.data.currency)}</td>
                        <td>
                          {row.cancellations > 0
                            ? `−${formatCurrency(row.cancellations, finance.data.currency)}`
                            : '—'}
                        </td>
                        <td>
                          {row.expenses > 0
                            ? formatCurrency(row.expenses, finance.data.currency)
                            : '—'}
                        </td>
                        <td className={row.net < 0 ? 'table-amount is-negative' : 'table-amount'}>
                          {formatCurrency(row.net, finance.data.currency)}
                        </td>
                        <td>
                          <Link to={`/empresa/eventos/${row.id}`} className="table-action">
                            Detalle <ArrowUpRight aria-hidden="true" size={14} />
                          </Link>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </section>

          <section className="company-section">
            <ExpenseForm
              events={dashboard.data?.events ?? []}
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
          </section>

          <section className="company-section">
            <div className="company-section__head">
              <h2>Movimientos</h2>
            </div>
            <TransactionTable transactions={finance.data.transactions} />
          </section>
        </>
      )}

      <p className="company-hint">
        Las cifras no constituyen contabilidad fiscal certificada. No hay pasarela de pagos ni
        conciliación bancaria en esta versión.
      </p>
    </div>
  )
}

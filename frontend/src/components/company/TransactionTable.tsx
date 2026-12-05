import type { LedgerEntry } from '../../lib/types'
import { formatCurrency, formatDate, ledgerStatusLabels, ledgerTypeLabels } from '../../lib/format'
import { EmptyState } from '../ui/EmptyState'
import { TableHint } from '../ui/TableHint'

export function TransactionTable({
  transactions,
  showEvent = true,
}: {
  transactions: LedgerEntry[]
  showEvent?: boolean
}) {
  if (transactions.length === 0) {
    return (
      <EmptyState
        title="Sin movimientos"
        description="Las ventas, cancelaciones y gastos aparecerán aquí cuando existan operaciones."
        compact
      />
    )
  }

  return (
    <div className="table-block">
      <div className="table-wrap">
        <table className="data-table transaction-table">
        <thead>
          <tr>
            <th>Fecha</th>
            <th>Movimiento</th>
            {showEvent ? <th>Evento</th> : null}
            <th>Estado</th>
            <th>Valor</th>
          </tr>
        </thead>
        <tbody>
          {transactions.map((entry) => (
            <tr key={entry.id}>
              <td>{formatDate(entry.created_at, { dateStyle: 'medium' })}</td>
              <td>
                <span className="table-strong">
                  {ledgerTypeLabels[entry.type] ?? entry.type}
                </span>
                {entry.description ? <span className="table-sub">{entry.description}</span> : null}
              </td>
              {showEvent ? <td>{entry.event_title ?? '—'}</td> : null}
              <td>{ledgerStatusLabels[entry.status] ?? entry.status}</td>
              <td
                className={
                  entry.type === 'CANCELLATION' ? 'table-amount is-negative' : 'table-amount'
                }
              >
                {entry.type === 'CANCELLATION' ? '−' : ''}
                {formatCurrency(Math.abs(entry.amount), entry.currency)}
              </td>
            </tr>
          ))}
          </tbody>
        </table>
      </div>
      <TableHint />
    </div>
  )
}

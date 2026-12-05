import type { Finance } from '../../lib/types'
import { formatCurrency } from '../../lib/format'

export function FinanceSummary({ finance }: { finance: Finance }) {
  const items = [
    { label: 'Ventas registradas', value: finance.summary.sales, note: 'Pendientes de cobro' },
    {
      label: 'Cancelaciones',
      value: finance.summary.cancellations,
      note: 'Pendientes de revisión',
    },
    { label: 'Gastos', value: finance.summary.expenses, note: 'Registrados por la empresa' },
    { label: 'Resultado operativo', value: finance.summary.net, note: 'Ventas − cancelaciones − gastos' },
  ]
  return (
    <dl className="finance-summary">
      {items.map((item) => (
        <div key={item.label} className={item.label === 'Resultado operativo' ? 'is-total' : ''}>
          <dt>{item.label}</dt>
          <dd>
            {formatCurrency(item.value, finance.currency)}
            <small>{item.note}</small>
          </dd>
        </div>
      ))}
    </dl>
  )
}

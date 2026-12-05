import { useState, type FormEvent } from 'react'
import type { EventSummary } from '../../lib/types'
import { formatCurrency } from '../../lib/format'
import { firstError, positiveNumber, required } from '../../lib/validation'
import { Button } from '../ui/Button'
import { Field } from '../ui/Field'
import { Input } from '../ui/Input'
import { Select } from '../ui/Select'

interface ExpenseFormProps {
  events: EventSummary[]
  defaultEventId?: string
  loading?: boolean
  onSubmit: (eventId: string, description: string, amount: number) => void
}

export function ExpenseForm({ events, defaultEventId, loading, onSubmit }: ExpenseFormProps) {
  const [eventId, setEventId] = useState(defaultEventId ?? events[0]?.id ?? '')
  const [description, setDescription] = useState('')
  const [amount, setAmount] = useState('')
  const [errors, setErrors] = useState<Record<string, string | null>>({})

  const submit = (event: FormEvent) => {
    event.preventDefault()
    const nextErrors = {
      eventId: required(eventId, 'El evento'),
      description: required(description, 'El concepto'),
      amount: positiveNumber(amount, 'El valor'),
    }
    setErrors(nextErrors)
    if (firstError(nextErrors)) return
    onSubmit(eventId, description.trim(), Number(amount))
    setDescription('')
    setAmount('')
  }

  return (
    <form className="expense-form" onSubmit={submit} noValidate>
      <h2>Registrar un gasto</h2>
      <p>El gasto queda asociado al evento y se descuenta del resultado operativo.</p>
      <div className="form-grid">
        <Field label="Evento" htmlFor="expense-event" error={errors.eventId}>
          <Select
            id="expense-event"
            value={eventId}
            onChange={(event) => setEventId(event.target.value)}
          >
            <option value="">Selecciona un evento</option>
            {events.map((event) => (
              <option key={event.id} value={event.id}>
                {event.title} · {formatCurrency(event.price, event.currency)}
              </option>
            ))}
          </Select>
        </Field>
        <Field label="Concepto" htmlFor="expense-description" error={errors.description}>
          <Input
            id="expense-description"
            value={description}
            onChange={(event) => setDescription(event.target.value)}
            placeholder="Sonido, personal, transporte…"
            maxLength={200}
          />
        </Field>
        <Field label="Valor" htmlFor="expense-amount" error={errors.amount}>
          <Input
            id="expense-amount"
            inputMode="decimal"
            value={amount}
            onChange={(event) => setAmount(event.target.value)}
            placeholder="0"
          />
        </Field>
      </div>
      <Button type="submit" variant="outline" loading={loading} disabled={events.length === 0}>
        Registrar gasto
      </Button>
    </form>
  )
}

import { useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { ShieldCheck, Ticket } from 'lucide-react'
import type { BookingKind, EventSummary } from '../../lib/types'
import { bookingKindLabels, formatCurrency } from '../../lib/format'
import { bookingPlans, planFor, quote } from '../../lib/plans'
import { errorMessage } from '../../lib/errors'
import { useSession } from '../../state/session'
import { useToast } from '../../state/toast'
import { useCreateBooking } from '../../hooks/bookings'
import { Button } from '../ui/Button'
import { Stepper } from '../ui/Stepper'
import { ConfirmDialog } from '../ui/ConfirmDialog'
import { Badge } from '../ui/Badge'

export function BookingPanel({ event }: { event: EventSummary }) {
  const { user } = useSession()
  const navigate = useNavigate()
  const { push } = useToast()
  const mutation = useCreateBooking(event.id)
  const [kind, setKind] = useState<BookingKind>('INDIVIDUAL')
  const [quantity, setQuantity] = useState(1)
  const [confirmOpen, setConfirmOpen] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const plan = planFor(kind)
  const maxQuantity = Math.min(event.available, 300)
  const maxForPlan = Math.min(maxQuantity, plan.fixed ?? 300)
  const canBook = event.available > 0 && !event.is_started
  const price = quote(event.price, quantity, kind)

  useEffect(() => {
    setQuantity(plan.fixed ?? plan.minimum)
  }, [plan.fixed, plan.minimum])

  useEffect(() => {
    setError(null)
  }, [kind, quantity])

  const selectPlan = (nextKind: BookingKind) => {
    setKind(nextKind)
  }

  const submit = () => {
    if (!user || user.role !== 'CLIENT') return
    setError(null)
    mutation.mutate(
      { quantity, kind },
      {
        onSuccess: (booking) => {
          setConfirmOpen(false)
          push(
            'success',
            'Reserva confirmada',
            `Tu tiquete ${booking.ticket_code} ya está disponible.`,
          )
          navigate(`/tiquete/${booking.id}`)
        },
        onError: (mutationError) => {
          setConfirmOpen(false)
          setError(errorMessage(mutationError))
        },
      },
    )
  }

  if (!canBook) {
    return (
      <aside className="booking-panel booking-panel--closed">
        <span className="booking-panel__flag">
          <Ticket aria-hidden="true" size={16} />
          Reservas cerradas
        </span>
        <h2>
          {event.available === 0
            ? 'No quedan cupos'
            : event.is_finished
              ? 'Este evento ya ocurrió'
              : 'Las reservas ya cerraron'}
        </h2>
        <p>
          {event.available === 0
            ? 'La capacidad de este evento está completa. Explora otras experiencias en la cartelera.'
            : 'Puedes consultar otros eventos disponibles en la cartelera.'}
        </p>
        <Link to="/eventos" className="btn btn--outline btn--full">
          Ver otros eventos
        </Link>
      </aside>
    )
  }

  if (!user) {
    return (
      <aside className="booking-panel">
        <span className="booking-panel__flag">
          <Ticket aria-hidden="true" size={16} />
          Reserva tu cupo
        </span>
        <h2>{formatCurrency(event.price, event.currency)} <small>por persona</small></h2>
        <p>Entra con una cuenta de cliente para elegir modalidad y confirmar la reserva.</p>
        <Link
          to={`/ingresar?next=${encodeURIComponent(`/eventos/${event.id}`)}`}
          className="btn btn--primary btn--full"
        >
          Entrar para reservar
        </Link>
        <Link
          to={`/ingresar?next=${encodeURIComponent(`/eventos/${event.id}`)}`}
          className="btn btn--ghost btn--full"
        >
          Crear cuenta de cliente
        </Link>
        <p className="booking-panel__fine">
          Este prototipo no usa contraseña: la sesión se guarda en este navegador.
        </p>
      </aside>
    )
  }

  if (user.role === 'COMPANY') {
    return (
      <aside className="booking-panel booking-panel--closed">
        <span className="booking-panel__flag">
          <ShieldCheck aria-hidden="true" size={16} />
          Cuenta de empresa
        </span>
        <h2>Las empresas organizan, los clientes reservan</h2>
        <p>
          Para reservar necesitas una cuenta de cliente. Puedes cerrar sesión y crear una cuenta
          distinta.
        </p>
        <Link to="/empresa" className="btn btn--outline btn--full">
          Ir al panel de empresa
        </Link>
      </aside>
    )
  }

  return (
    <aside className="booking-panel">
      <span className="booking-panel__flag">
        <Ticket aria-hidden="true" size={16} />
        Reserva tu cupo
      </span>
      <h2 className="booking-panel__price">
        {formatCurrency(event.price, event.currency)} <small>por persona</small>
      </h2>
      <p className="booking-panel__availability">
        {event.available} {event.available === 1 ? 'cupo disponible' : 'cupos disponibles'}
      </p>

      <fieldset className="plan-picker">
        <legend>Modalidad</legend>
        {bookingPlans.map((option) => {
          const disabled = option.minimum > maxQuantity
          return (
            <label
              key={option.kind}
              className={disabled ? 'plan-option is-disabled' : 'plan-option'}
            >
              <input
                type="radio"
                name="booking-kind"
                value={option.kind}
                checked={kind === option.kind}
                onChange={() => selectPlan(option.kind)}
                disabled={disabled}
              />
              <span className="plan-option__body">
                <span className="plan-option__label">
                  {option.label}
                  {option.discount > 0 ? (
                    <Badge tone="lime">−{option.discount} %</Badge>
                  ) : null}
                </span>
                <span className="plan-option__description">{option.description}</span>
              </span>
            </label>
          )
        })}
      </fieldset>

      {plan.fixed ? (
        <p className="booking-panel__fixed">
          Esta modalidad reserva <strong>{plan.fixed} personas</strong>.
        </p>
      ) : (
        <Stepper
          value={quantity}
          min={plan.minimum}
          max={maxForPlan}
          onChange={setQuantity}
          label="personas"
          disabled={mutation.isPending}
        />
      )}

      <dl className="price-breakdown">
        <div>
          <dt>
            {formatCurrency(event.price, event.currency)} × {quantity}
          </dt>
          <dd>{formatCurrency(price.base, event.currency)}</dd>
        </div>
        {price.discountAmount > 0 ? (
          <div className="price-breakdown__discount">
            <dt>Descuento {price.discountPercent} %</dt>
            <dd>−{formatCurrency(price.discountAmount, event.currency)}</dd>
          </div>
        ) : null}
        <div className="price-breakdown__total">
          <dt>Total</dt>
          <dd>{formatCurrency(price.total, event.currency)}</dd>
        </div>
      </dl>

      {error ? (
        <p className="form-alert" role="alert">
          {error}
        </p>
      ) : null}

      <Button fullWidth onClick={() => setConfirmOpen(true)} icon={<Ticket size={16} />}>
        Revisar reserva
      </Button>
      <p className="booking-panel__fine">
        El servidor valida el cupo y calcula el total final. La reserva queda confirmada sin pago
        en línea.
      </p>

      <ConfirmDialog
        open={confirmOpen}
        title="Confirmar reserva"
        description={`${event.title} · ${bookingKindLabels[kind]} · ${quantity} ${
          quantity === 1 ? 'persona' : 'personas'
        }`}
        confirmLabel="Confirmar y generar tiquete"
        loading={mutation.isPending}
        onConfirm={submit}
        onClose={() => setConfirmOpen(false)}
      >
        <dl className="price-breakdown price-breakdown--dialog">
          <div>
            <dt>Evento</dt>
            <dd>{event.title}</dd>
          </div>
          <div>
            <dt>Modalidad</dt>
            <dd>{bookingKindLabels[kind]}</dd>
          </div>
          <div>
            <dt>Personas</dt>
            <dd>{quantity}</dd>
          </div>
          <div className="price-breakdown__total">
            <dt>Total estimado</dt>
            <dd>{formatCurrency(price.total, event.currency)}</dd>
          </div>
        </dl>
      </ConfirmDialog>
    </aside>
  )
}

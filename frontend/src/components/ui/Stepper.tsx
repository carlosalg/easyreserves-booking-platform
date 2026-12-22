import { Minus, Plus } from 'lucide-react'

interface StepperProps {
  value: number
  min: number
  max: number
  onChange: (value: number) => void
  label?: string
  disabled?: boolean
}

export function Stepper({
  value,
  min,
  max,
  onChange,
  label = 'Cantidad de personas',
  disabled,
}: StepperProps) {
  const clamp = (next: number) => Math.min(max, Math.max(min, next))
  return (
    <div className="stepper">
      <button
        type="button"
        className="stepper__button"
        onClick={() => onChange(clamp(value - 1))}
        disabled={disabled || value <= min}
        aria-label="Quitar una persona"
      >
        <Minus aria-hidden="true" size={16} />
      </button>
      <div className="stepper__value" aria-live="polite">
        <strong>{value}</strong>
        <span>{label}</span>
      </div>
      <button
        type="button"
        className="stepper__button"
        onClick={() => onChange(clamp(value + 1))}
        disabled={disabled || value >= max}
        aria-label="Agregar una persona"
      >
        <Plus aria-hidden="true" size={16} />
      </button>
    </div>
  )
}

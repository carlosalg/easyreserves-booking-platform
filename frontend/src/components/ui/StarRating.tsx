import { Star } from 'lucide-react'
import { cx } from '../../lib/cx'

export function StarRating({
  value,
  count,
  size = 14,
  className,
}: {
  value: number | null
  count?: number
  size?: number
  className?: string
}) {
  if (value === null) {
    return <span className={cx('rating rating--empty', className)}>Sin reseñas</span>
  }
  return (
    <span className={cx('rating', className)} aria-label={`${value} de 5 estrellas`}>
      <Star aria-hidden="true" size={size} fill="currentColor" strokeWidth={0} />
      <strong>{value.toFixed(1)}</strong>
      {typeof count === 'number' ? <span className="rating__count">({count})</span> : null}
    </span>
  )
}

export function StarPicker({
  value,
  onChange,
  disabled,
}: {
  value: number
  onChange: (value: number) => void
  disabled?: boolean
}) {
  return (
    <div className="star-picker" role="group" aria-label="Calificación">
      {[1, 2, 3, 4, 5].map((star) => (
        <button
          key={star}
          type="button"
          className={cx('star-picker__button', star <= value && 'is-active')}
          onClick={() => onChange(star)}
          disabled={disabled}
          aria-label={`${star} ${star === 1 ? 'estrella' : 'estrellas'}`}
          aria-pressed={star === value}
        >
          <Star aria-hidden="true" size={26} fill={star <= value ? 'currentColor' : 'none'} />
        </button>
      ))}
    </div>
  )
}

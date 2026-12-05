import { Link } from 'react-router-dom'
import { cx } from '../../lib/cx'

export function Logo({ className, compact = false }: { className?: string; compact?: boolean }) {
  return (
    <Link to="/" className={cx('logo', className)} aria-label="EasyReserves, ir al inicio">
      <svg
        className="logo__mark"
        viewBox="0 0 40 40"
        aria-hidden="true"
        fill="none"
        xmlns="http://www.w3.org/2000/svg"
      >
        <path
          d="M4 3h32v8.5a8.5 8.5 0 0 0 0 17V37H4v-8.5a8.5 8.5 0 0 0 0-17V3Z"
          stroke="currentColor"
          strokeWidth="2.5"
        />
        <path d="M20 5v30" stroke="currentColor" strokeWidth="1.5" strokeDasharray="2.5 3" />
        <circle cx="27" cy="20" r="3.2" fill="currentColor" />
      </svg>
      {!compact ? (
        <span className="logo__word">
          Easy<span>Reserves</span>
        </span>
      ) : null}
    </Link>
  )
}

import { Loader2 } from 'lucide-react'

export function Loading({ label = 'Cargando' }: { label?: string }) {
  return (
    <div className="loading" role="status">
      <Loader2 aria-hidden="true" className="loading__spinner" size={18} />
      <span>{label}</span>
    </div>
  )
}

export function Skeleton({ className = '' }: { className?: string }) {
  return <span className={`skeleton ${className}`} aria-hidden="true" />
}

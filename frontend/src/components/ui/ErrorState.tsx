import { RefreshCw, TriangleAlert } from 'lucide-react'
import { Button } from './Button'

interface ErrorStateProps {
  title?: string
  message: string
  onRetry?: () => void
  compact?: boolean
}

export function ErrorState({
  title = 'No pudimos cargar esta información',
  message,
  onRetry,
  compact,
}: ErrorStateProps) {
  return (
    <div className={compact ? 'error-state error-state--compact' : 'error-state'} role="alert">
      <TriangleAlert aria-hidden="true" size={24} strokeWidth={1.6} />
      <div>
        <h3 className="error-state__title">{title}</h3>
        <p className="error-state__message">{message}</p>
        {onRetry ? (
          <Button
            variant="outline"
            size="sm"
            icon={<RefreshCw size={14} />}
            onClick={onRetry}
            className="error-state__retry"
          >
            Reintentar
          </Button>
        ) : null}
      </div>
    </div>
  )
}

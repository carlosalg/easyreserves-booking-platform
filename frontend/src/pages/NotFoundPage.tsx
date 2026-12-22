import { Link } from 'react-router-dom'
import { ArrowLeft } from 'lucide-react'
import { usePageTitle } from '../hooks/usePageTitle'

export function NotFoundPage() {
  usePageTitle('Página no encontrada')
  return (
    <div className="not-found">
      <p className="not-found__code" aria-hidden="true">
        404
      </p>
      <h1>Esta página no está en cartel.</h1>
      <p>
        Puede que el enlace haya cambiado o que el evento ya no esté disponible. Vuelve a la
        cartelera para seguir explorando.
      </p>
      <div className="not-found__actions">
        <Link to="/eventos" className="btn btn--primary">
          Ir a la cartelera
        </Link>
        <Link to="/" className="btn btn--outline">
          <ArrowLeft aria-hidden="true" size={15} />
          Volver al inicio
        </Link>
      </div>
    </div>
  )
}

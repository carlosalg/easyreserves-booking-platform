import { useEffect, useRef, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { usePageTitle } from '../hooks/usePageTitle'
import { ApiError, errorMessage } from '../lib/errors'
import { isLocalAuth } from '../lib/auth-config'
import { isCognitoConfigured } from '../lib/cognito'
import { useSession } from '../state/session'
import { Loading } from '../components/ui/Loading'

export function AuthCallbackPage() {
  const { handleCallback } = useSession()
  const navigate = useNavigate()
  const [error, setError] = useState<string | null>(null)
  const started = useRef(false)

  usePageTitle('Validando sesión')

  useEffect(() => {
    if (started.current) return
    started.current = true

    if (isLocalAuth) {
      navigate('/ingresar', { replace: true })
      return
    }

    if (!isCognitoConfigured) {
      setError('Cognito no está configurado en este frontend.')
      return
    }

    void handleCallback()
      .then((result) => {
        navigate(
          result.status === 'needs-profile'
            ? `/completar-perfil?next=${encodeURIComponent(result.returnTo || '/panel')}`
            : result.returnTo || '/panel',
          { replace: true },
        )
      })
      .catch((caught: unknown) => {
        setError(
          caught instanceof ApiError && caught.status === 403
            ? 'Tu cuenta no tiene un grupo de acceso asignado. Contacta a la administración de EasyReserves.'
            : errorMessage(caught),
        )
      })
  }, [handleCallback, navigate])

  return (
    <div className="auth-page">
      <div className="auth-page__aside">
        <span className="eyebrow">Cognito</span>
        <h1>Validando tu sesión.</h1>
        <p>
          Estamos comprobando el código de autorización y creando la sesión local. No cierres esta
          pestaña.
        </p>
      </div>
      <div className="auth-page__form">
        {error ? (
          <>
            <h2>No pudimos iniciar sesión</h2>
            <p className="form-alert" role="alert">
              {error}
            </p>
            <Link to="/ingresar" className="btn btn--primary btn--full">
              Volver a intentar
            </Link>
            <Link to="/" className="btn btn--ghost btn--full">
              Volver al inicio
            </Link>
          </>
        ) : (
          <Loading label="Intercambiando el código con Cognito" />
        )}
      </div>
    </div>
  )
}

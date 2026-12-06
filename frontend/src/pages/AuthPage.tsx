import { useRef, useState } from 'react'
import { Link, Navigate, useNavigate, useSearchParams } from 'react-router-dom'
import { ArrowRight, Building2, LogIn, ShieldCheck, UserPlus, UserRound } from 'lucide-react'
import { usePageTitle } from '../hooks/usePageTitle'
import { authConfigError, isCognitoAuth, isLocalAuth } from '../lib/auth-config'
import { isGoogleAuthEnabled } from '../lib/cognito'
import type { CognitoLoginProvider } from '../lib/cognito'
import { safeNextPath, useSession } from '../state/session'
import { Button } from '../components/ui/Button'
import { Loading } from '../components/ui/Loading'

const roleLabels = {
  CLIENT: 'Cliente',
  COMPANY: 'Empresa',
  ADMIN: 'Administración',
} as const

const roleIcons = {
  client: UserRound,
  company: Building2,
  admin: ShieldCheck,
} as const

function GoogleIcon() {
  return (
    <svg
      aria-hidden="true"
      focusable="false"
      height="18"
      viewBox="0 0 18 18"
      width="18"
      xmlns="http://www.w3.org/2000/svg"
    >
      <path
        d="M17.64 9.205c0-.638-.057-1.252-.164-1.841H9v3.481h4.844a4.14 4.14 0 0 1-1.796 2.716v2.258h2.909c1.702-1.567 2.683-3.874 2.683-6.614z"
        fill="#4285F4"
      />
      <path
        d="M9 18c2.43 0 4.467-.806 5.956-2.18l-2.909-2.259c-.806.54-1.837.86-3.047.86-2.344 0-4.328-1.584-5.036-3.711H.957v2.332A8.997 8.997 0 0 0 9 18z"
        fill="#34A853"
      />
      <path
        d="M3.964 10.71A5.41 5.41 0 0 1 3.682 9c0-.593.102-1.17.282-1.71V4.958H.957A8.996 8.996 0 0 0 0 9c0 1.452.348 2.827.957 4.042l3.007-2.332z"
        fill="#FBBC05"
      />
      <path
        d="M9 3.58c1.321 0 2.508.454 3.44 1.345l2.582-2.58C13.463.891 11.426 0 9 0A8.997 8.997 0 0 0 .957 4.958L3.964 7.29C4.672 5.163 6.656 3.58 9 3.58z"
        fill="#EA4335"
      />
    </svg>
  )
}

export function AuthPage() {
  const [searchParams] = useSearchParams()
  const navigate = useNavigate()
  const {
    user,
    status,
    error,
    provider,
    localIdentities,
    login,
    loginLocal,
    logout,
    clearSession,
  } = useSession()
  const next = safeNextPath(searchParams.get('next'), '/panel')
  const [redirecting, setRedirecting] = useState<
    'signin' | 'signup' | 'google' | null
  >(null)
  const redirectingRef = useRef(false)

  const startLogin = async (
    provider: CognitoLoginProvider,
    action: 'signin' | 'signup' | 'google',
  ) => {
    if (redirectingRef.current) return
    redirectingRef.current = true
    setRedirecting(action)
    try {
      await login(next, provider)
    } finally {
      redirectingRef.current = false
      setRedirecting(null)
    }
  }

  usePageTitle(status === 'authenticated' ? 'Sesión activa' : 'Ingresar')

  if (status === 'needs-profile') {
    return <Navigate to={`/completar-perfil?next=${encodeURIComponent(next)}`} replace />
  }

  if (status === 'loading') {
    return (
      <div className="auth-page">
        <div className="auth-page__aside">
          <span className="eyebrow">Acceso</span>
          <h1>Comprobando tu sesión.</h1>
          <p>Estamos validando el token con la API antes de mostrarte tu cuenta.</p>
        </div>
        <div className="auth-page__form">
          <Loading label="Validando sesión" />
        </div>
      </div>
    )
  }

  if (status === 'authenticated' && user) {
    return (
      <div className="auth-page auth-page--active">
        <div className="auth-page__aside">
          <span className="eyebrow">Sesión activa</span>
          <h1>Hola, {user.name.split(' ')[0]}.</h1>
          <p>
            Estás como <strong>{user.name}</strong> ({roleLabels[user.role]}). La identidad y el
            rol se validan en el backend con el proveedor <code>{provider}</code>.
          </p>
        </div>
        <div className="auth-page__form">
          <h2>¿Qué quieres hacer?</h2>
          {user.role === 'COMPANY' ? (
            <Link to="/empresa" className="btn btn--primary btn--lg btn--full">
              Ir a la mesa de empresa
            </Link>
          ) : user.role === 'CLIENT' ? (
            <Link to="/panel" className="btn btn--primary btn--lg btn--full">
              Ir a mi panel
            </Link>
          ) : (
            <p className="auth-page__notice">
              La cuenta administrativa no usa el panel de empresa. El panel administrativo no está
              disponible en esta versión.
            </p>
          )}
          <Link to="/perfil" className="btn btn--outline btn--full">
            Mi perfil
          </Link>
          <Link to="/" className="btn btn--ghost btn--full">
            Volver al sitio
          </Link>
          <Button variant="ghost" fullWidth onClick={logout}>
            Cerrar sesión
          </Button>
        </div>
      </div>
    )
  }

  if (authConfigError) {
    return (
      <div className="auth-page">
        <div className="auth-page__aside">
          <span className="eyebrow">Configuración inválida</span>
          <h1>El proveedor de autenticación no es válido para este ambiente.</h1>
          <p role="alert">{authConfigError}</p>
        </div>
        <div className="auth-page__form">
          <h2>Revisa las variables del frontend</h2>
          <p>
            El proveedor local solo puede activarse con <code>VITE_APP_ENV=local</code>. Staging y
            producción deben usar <code>VITE_AUTH_PROVIDER=cognito</code>.
          </p>
          <Link to="/" className="btn btn--outline btn--full">
            Volver al inicio
          </Link>
        </div>
      </div>
    )
  }

  if (status === 'unconfigured') {
    return (
      <div className="auth-page">
        <div className="auth-page__aside">
          <span className="eyebrow">Acceso</span>
          <h1>La autenticación con Cognito no está configurada.</h1>
          <p>
            EasyReserves usa Cognito en staging y producción. Sin las variables del User Pool no se
            puede iniciar sesión; no hay un modo de acceso falso.
          </p>
        </div>
        <div className="auth-page__form">
          <h2>Configuración necesaria</h2>
          <p>
            Copia <code>frontend/.env.local.example</code> a <code>frontend/.env</code> para
            desarrollo local, o configura las variables <code>VITE_COGNITO_*</code> y
            <code> VITE_AUTH_PROVIDER=cognito</code> para un ambiente real.
          </p>
          <Link to="/" className="btn btn--outline btn--full">
            Volver al inicio
          </Link>
        </div>
      </div>
    )
  }

  if (status === 'error') {
    return (
      <div className="auth-page">
        <div className="auth-page__aside">
          <span className="eyebrow">Acceso</span>
          <h1>No pudimos completar el inicio de sesión.</h1>
          <p role="alert">
            {error ?? 'Revisa la configuración de autenticación e inténtalo de nuevo.'}
          </p>
        </div>
        <div className="auth-page__form">
          {isLocalAuth ? (
            <Button variant="primary" size="lg" fullWidth onClick={clearSession}>
              Volver a elegir identidad
            </Button>
          ) : (
            <Button
              variant="primary"
              size="lg"
              fullWidth
              loading={redirecting === 'signin'}
              disabled={redirecting !== null}
              onClick={() => void startLogin('cognito', 'signin')}
            >
              Reintentar
              <ArrowRight aria-hidden="true" size={18} />
            </Button>
          )}
          <Link to="/" className="btn btn--ghost btn--full">
            Volver al inicio
          </Link>
        </div>
      </div>
    )
  }

  if (isLocalAuth) {
    return (
      <div className="auth-page">
        <div className="auth-page__aside">
          <span className="eyebrow">Desarrollo local</span>
          <h1>Elige una identidad para abrir EasyReserves.</h1>
          <p>
            Este selector solo existe en el entorno local, con <code>APP_ENV=local</code>,
            <code> AUTH_PROVIDER=local</code>, <code>VITE_APP_ENV=local</code> y
            <code> VITE_AUTH_PROVIDER=local</code>. Los roles se definen en el backend de
            desarrollo; no puedes escribir un rol libre ni usar este acceso en staging o producción.
          </p>
          <ul className="auth-page__list">
            <li>
              <ShieldCheck aria-hidden="true" size={16} />
              El backend emite un JWT local firmado y lo valida en cada petición.
            </li>
            <li>
              <ShieldCheck aria-hidden="true" size={16} />
              La API sigue exigiendo autenticación y autorización; no se desactivan las rutas.
            </li>
          </ul>
        </div>
        <div className="auth-page__form">
          <h2>Identidades de desarrollo</h2>
          <p>
            Elige un perfil para probar la aplicación. Los datos de negocio viven en memoria y se
            pierden al reiniciar el backend.
          </p>
          <div className="auth-local-list">
            {localIdentities.map((identity) => {
              const Icon = roleIcons[identity.key]
              return (
                <button
                  key={identity.key}
                  type="button"
                  className="auth-local-option"
                  onClick={() => {
                    void loginLocal(identity.key)
                      .then(() => {
                        navigate(
                          identity.role === 'COMPANY'
                            ? '/empresa'
                            : identity.role === 'ADMIN'
                              ? '/perfil'
                              : next,
                          { replace: true },
                        )
                      })
                      .catch(() => undefined)
                  }}
                >
                  <span className="auth-local-option__icon" aria-hidden="true">
                    <Icon size={18} />
                  </span>
                  <span className="auth-local-option__body">
                    <span className="auth-local-option__role">{roleLabels[identity.role]}</span>
                    <strong>{identity.name}</strong>
                    <span>{identity.description}</span>
                    <small>{identity.email}</small>
                  </span>
                  <ArrowRight aria-hidden="true" size={17} />
                </button>
              )
            })}
          </div>
          {localIdentities.length === 0 ? (
            <p className="form-alert" role="alert">
              No hay identidades locales disponibles. Reinicia el backend local para cargarlas.
            </p>
          ) : null}
        </div>
      </div>
    )
  }

  if (isCognitoAuth) {
    return (
      <div className="auth-page">
        <div className="auth-page__aside">
          <span className="eyebrow">Acceso</span>
          <h1>Entra para reservar y gestionar tu actividad.</h1>
          <p>
            EasyReserves usa Amazon Cognito. Tu contraseña no pasa por esta aplicación: el backend
            autoriza con access tokens firmados por el User Pool y valida el ID token solo para los
            atributos de identidad que necesita.
          </p>
          <ul className="auth-page__list">
            <li>
              <ShieldCheck aria-hidden="true" size={16} />
              Sesión validada con firma, emisor, audiencia, scopes y expiración.
            </li>
            <li>
              <ShieldCheck aria-hidden="true" size={16} />
              Clientes, empresas y administración se separan por grupos de Cognito.
            </li>
          </ul>
        </div>
        <div className="auth-page__form">
          <h2>Iniciar sesión</h2>
          <p>
            Si todavía no tienes cuenta, crea una desde la pantalla de Cognito. El alta y la
            contraseña se gestionan allí, no en este formulario.
          </p>
          <div className="auth-page__actions">
            <Button
              variant="primary"
              size="lg"
              fullWidth
              loading={redirecting === 'signin'}
              disabled={redirecting !== null}
              onClick={() => void startLogin('cognito', 'signin')}
            >
              <LogIn aria-hidden="true" size={18} />
              Entrar con Cognito
            </Button>
            {isGoogleAuthEnabled ? (
              <Button
                variant="outline"
                size="lg"
                fullWidth
                loading={redirecting === 'google'}
                disabled={redirecting !== null}
                onClick={() => void startLogin('google', 'google')}
              >
                <GoogleIcon />
                Continuar con Google
              </Button>
            ) : null}
            <Button
              variant="outline"
              size="lg"
              fullWidth
              loading={redirecting === 'signup'}
              disabled={redirecting !== null}
              onClick={() => void startLogin('cognito', 'signup')}
            >
              <UserPlus aria-hidden="true" size={18} />
              Crear cuenta
            </Button>
          </div>
          <p className="auth-page__fine">
            La sesión se guarda en memoria y el refresh token en <code>sessionStorage</code>. No
            usamos <code>localStorage</code> para decidir identidad ni permisos.
          </p>
        </div>
      </div>
    )
  }

  return (
    <div className="auth-page">
      <div className="auth-page__form">
        <p className="form-alert" role="alert">
          La configuración de autenticación no está disponible.
        </p>
        <Link to="/" className="btn btn--outline btn--full">
          Volver al inicio
        </Link>
      </div>
    </div>
  )
}

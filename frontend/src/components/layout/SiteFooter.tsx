import { Link } from 'react-router-dom'
import { Logo } from './Logo'
import { useSession } from '../../state/session'

export function SiteFooter() {
  const { user } = useSession()
  return (
    <footer className="site-footer">
      <div className="site-footer__top">
        <div className="site-footer__brand">
          <Logo className="logo--footer" />
          <p>
            Una cartelera para descubrir experiencias y una mesa de trabajo para quienes las
            organizan.
          </p>
        </div>
        <div className="site-footer__columns">
          <div>
            <h2>Explorar</h2>
            <Link to="/eventos">Cartelera</Link>
            <Link
              to={
                user?.role === 'COMPANY' ? '/empresa/eventos' : '/ingresar?modo=registro&rol=COMPANY'
              }
            >
              Publicar eventos
            </Link>
            <Link to="/perfil">Mi perfil</Link>
          </div>
          <div>
            <h2>Cuenta</h2>
            {user ? (
              <>
                <Link to={user.role === 'COMPANY' ? '/empresa' : '/panel'}>
                  {user.role === 'COMPANY' ? 'Panel de empresa' : 'Mi panel'}
                </Link>
                <Link to="/perfil">Datos de la cuenta</Link>
              </>
            ) : (
              <>
                <Link to="/ingresar">Ingresar</Link>
                <Link to="/ingresar?modo=registro">Crear cuenta</Link>
                <Link to="/ingresar?modo=identificar">Usar identificador</Link>
              </>
            )}
          </div>
          <div>
            <h2>Estado</h2>
            <p className="site-footer__status">
              Prototipo local. Los datos viven en la memoria del servidor y se pierden al
              reiniciarlo.
            </p>
          </div>
        </div>
      </div>
      <div className="site-footer__bottom">
        <span>© 2026 EasyReserves</span>
        <span>Descubre, reserva y organiza.</span>
      </div>
    </footer>
  )
}

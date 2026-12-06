import { useEffect, useRef, useState } from 'react'
import { Link, NavLink, useLocation } from 'react-router-dom'
import { ChevronDown, LogOut, Menu, Ticket, UserRound, X } from 'lucide-react'
import { useSession } from '../../state/session'
import { initials } from '../../lib/format'
import { Logo } from './Logo'

export function SiteHeader() {
  const { user, clearSession } = useSession()
  const [mobileOpen, setMobileOpen] = useState(false)
  const [accountOpen, setAccountOpen] = useState(false)
  const location = useLocation()
  const accountRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    setMobileOpen(false)
    setAccountOpen(false)
  }, [location.pathname, location.search])

  useEffect(() => {
    const handleClick = (event: MouseEvent) => {
      if (accountRef.current && !accountRef.current.contains(event.target as Node)) {
        setAccountOpen(false)
      }
    }
    document.addEventListener('mousedown', handleClick)
    return () => document.removeEventListener('mousedown', handleClick)
  }, [])

  const panelPath =
    user?.role === 'COMPANY' ? '/empresa' : user?.role === 'CLIENT' ? '/panel' : '/perfil'
  const panelLabel =
    user?.role === 'COMPANY' ? 'Panel de empresa' : user?.role === 'CLIENT' ? 'Mi panel' : 'Mi cuenta'

  return (
    <header className="site-header">
      <div className="site-header__inner">
        <Logo />

        <nav className="site-nav" aria-label="Navegación principal">
          <NavLink to="/" end className="site-nav__link">
            Inicio
          </NavLink>
          <NavLink to="/eventos" className="site-nav__link">
            Cartelera
          </NavLink>
          <Link
            to={user?.role === 'COMPANY' ? '/empresa/eventos' : '/ingresar'}
            className="site-nav__link"
          >
            Para empresas
          </Link>
        </nav>

        <div className="site-header__actions">
          {user ? (
            <div className="account-menu" ref={accountRef}>
              <button
                type="button"
                className="account-menu__trigger"
                onClick={() => setAccountOpen((open) => !open)}
                aria-expanded={accountOpen}
                aria-haspopup="menu"
              >
                <span className="avatar avatar--sm" aria-hidden="true">
                  {initials(user.name)}
                </span>
                <span className="account-menu__name">{user.name.split(' ')[0]}</span>
                <ChevronDown aria-hidden="true" size={14} />
              </button>
              {accountOpen ? (
                <div className="account-menu__panel" role="menu">
                  <div className="account-menu__head">
                    <span className="account-menu__full">{user.name}</span>
                    <span className="account-menu__role">
                      {user.role === 'COMPANY'
                        ? 'Cuenta de empresa'
                        : user.role === 'ADMIN'
                          ? 'Cuenta administrativa'
                          : 'Cuenta de cliente'}
                    </span>
                  </div>
                  <Link to={panelPath} className="account-menu__item" role="menuitem">
                    <Ticket aria-hidden="true" size={16} />
                    {panelLabel}
                  </Link>
                  <Link to="/perfil" className="account-menu__item" role="menuitem">
                    <UserRound aria-hidden="true" size={16} />
                    Mi perfil
                  </Link>
                  <button
                    type="button"
                    className="account-menu__item account-menu__item--danger"
                    role="menuitem"
                    onClick={() => {
                      clearSession()
                      setAccountOpen(false)
                    }}
                  >
                    <LogOut aria-hidden="true" size={16} />
                    Cerrar sesión
                  </button>
                </div>
              ) : null}
            </div>
          ) : (
            <div className="site-header__guest">
              <Link to="/ingresar" className="btn btn--ghost btn--sm">
                Ingresar
              </Link>
              <Link to="/ingresar" className="btn btn--ink btn--sm">
                Crear cuenta
              </Link>
            </div>
          )}
          <button
            type="button"
            className="site-header__menu-button"
            onClick={() => setMobileOpen((open) => !open)}
            aria-expanded={mobileOpen}
            aria-controls="mobile-menu"
            aria-label={mobileOpen ? 'Cerrar menú' : 'Abrir menú'}
          >
            {mobileOpen ? <X aria-hidden="true" size={22} /> : <Menu aria-hidden="true" size={22} />}
          </button>
        </div>
      </div>

      {mobileOpen ? (
        <div className="mobile-menu" id="mobile-menu">
          <nav aria-label="Navegación móvil" className="mobile-menu__nav">
            <Link to="/">Inicio</Link>
            <Link to="/eventos">Cartelera</Link>
            <Link
              to={user?.role === 'COMPANY' ? '/empresa/eventos' : '/ingresar'}
            >
              Para empresas
            </Link>
            {user ? (
              <>
                <Link to={panelPath}>{panelLabel}</Link>
                <Link to="/perfil">Mi perfil</Link>
                <button type="button" onClick={clearSession}>
                  Cerrar sesión
                </button>
              </>
            ) : (
              <>
                <Link to="/ingresar">Ingresar</Link>
                <Link to="/ingresar">Crear cuenta</Link>
              </>
            )}
          </nav>
        </div>
      ) : null}
    </header>
  )
}

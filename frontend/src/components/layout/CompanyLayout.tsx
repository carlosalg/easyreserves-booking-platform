import { useEffect, useState } from 'react'
import { Link, Navigate, NavLink, Outlet, useLocation } from 'react-router-dom'
import {
  CalendarDays,
  LayoutDashboard,
  LogOut,
  Menu,
  Ticket,
  UserRound,
  Wallet,
  X,
} from 'lucide-react'
import { useSession } from '../../state/session'
import { initials } from '../../lib/format'
import { Loading } from '../ui/Loading'
import { Logo } from './Logo'

const navItems = [
  { to: '/empresa', label: 'Resumen', icon: LayoutDashboard, end: true },
  { to: '/empresa/eventos', label: 'Eventos', icon: CalendarDays },
  { to: '/empresa/reservas', label: 'Reservas', icon: Ticket },
  { to: '/empresa/finanzas', label: 'Finanzas', icon: Wallet },
  { to: '/empresa/perfil', label: 'Perfil', icon: UserRound },
]

export function CompanyLayout() {
  const { user, status, clearSession } = useSession()
  const location = useLocation()
  const [menuOpen, setMenuOpen] = useState(false)

  useEffect(() => {
    setMenuOpen(false)
  }, [location.pathname])

  const next = encodeURIComponent(`${location.pathname}${location.search}`)

  if (status === 'loading') {
    return (
      <div className="company-shell">
        <main className="company-main">
          <Loading label="Cargando la mesa de empresa" />
        </main>
      </div>
    )
  }

  if (status === 'unconfigured') {
    return <Navigate to="/ingresar" replace />
  }

  if (status === 'needs-profile') {
    return <Navigate to={`/completar-perfil?next=${next}`} replace />
  }

  if (!user) {
    return <Navigate to={`/ingresar?next=${next}`} replace />
  }

  if (user.role !== 'COMPANY') {
    return (
      <div className="role-gate">
        <Logo />
        <div className="role-gate__panel">
          <h1>Esta mesa de trabajo es para empresas</h1>
          <p>
            {user.role === 'ADMIN'
              ? 'La cuenta administrativa todavía no tiene un panel propio. El panel administrativo no está disponible en esta versión.'
              : 'Tu cuenta es de cliente. Desde tu panel puedes gestionar reservas, tiquetes y favoritos.'}
          </p>
          <div className="role-gate__actions">
            <Link
              to={user.role === 'CLIENT' ? '/panel' : '/perfil'}
              className="btn btn--primary"
            >
              {user.role === 'CLIENT' ? 'Ir a mi panel' : 'Mi cuenta'}
            </Link>
            <Link to="/" className="btn btn--outline">
              Volver al inicio
            </Link>
          </div>
        </div>
      </div>
    )
  }

  return (
    <div className="company-shell">
      <a href="#contenido" className="skip-link">
        Saltar al contenido
      </a>
      <aside
        id="company-sidebar"
        className={menuOpen ? 'company-sidebar is-open' : 'company-sidebar'}
      >
        <div className="company-sidebar__brand">
          <Logo className="logo--sidebar" />
          <span>Mesa de operación</span>
        </div>
        <nav className="company-nav" aria-label="Panel de empresa">
          {navItems.map(({ to, label, icon: Icon, end }) => (
            <NavLink
              key={to}
              to={to}
              end={end}
              className={({ isActive }) =>
                isActive ? 'company-nav__link is-active' : 'company-nav__link'
              }
            >
              <Icon aria-hidden="true" size={18} strokeWidth={1.8} />
              <span>{label}</span>
            </NavLink>
          ))}
        </nav>
        <div className="company-sidebar__foot">
          <div className="company-user">
            <span className="avatar avatar--sm avatar--ink" aria-hidden="true">
              {initials(user.name)}
            </span>
            <div>
              <span className="company-user__name">{user.name}</span>
              <span className="company-user__role">Empresa</span>
            </div>
          </div>
          <Link to="/" className="company-sidebar__link">
            Ver sitio público
          </Link>
          <button type="button" className="company-sidebar__link" onClick={clearSession}>
            <LogOut aria-hidden="true" size={15} />
            Cerrar sesión
          </button>
        </div>
      </aside>

      {menuOpen ? (
        <button
          type="button"
          className="company-scrim"
          aria-label="Cerrar menú"
          onClick={() => setMenuOpen(false)}
        />
      ) : null}

      <div className="company-content">
        <div className="company-topbar">
          <button
            type="button"
            className="company-topbar__menu"
            onClick={() => setMenuOpen((open) => !open)}
            aria-expanded={menuOpen}
            aria-controls="company-sidebar"
            aria-label={menuOpen ? 'Cerrar menú' : 'Abrir menú'}
          >
            {menuOpen ? <X aria-hidden="true" size={20} /> : <Menu aria-hidden="true" size={20} />}
          </button>
          <Logo compact className="logo--mobile" />
          <div className="company-topbar__right">
            <span className="company-topbar__name">{user.name}</span>
            <span className="avatar avatar--sm avatar--ink" aria-hidden="true">
              {initials(user.name)}
            </span>
          </div>
        </div>
        <main className="company-main" id="contenido">
          <Outlet />
        </main>
      </div>
    </div>
  )
}

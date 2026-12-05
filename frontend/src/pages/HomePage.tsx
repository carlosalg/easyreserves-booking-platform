import { Link } from 'react-router-dom'
import { ArrowRight, ArrowUpRight, CalendarDays } from 'lucide-react'
import { useEvents } from '../hooks/events'
import { usePageTitle } from '../hooks/usePageTitle'
import { cityCounts, upcomingEvents } from '../lib/eventFilters'
import { formatCurrency, formatDateParts } from '../lib/format'
import { ErrorState } from '../components/ui/ErrorState'
import { EmptyState } from '../components/ui/EmptyState'
import { Skeleton } from '../components/ui/Loading'
import { EventPoster } from '../components/events/EventPoster'

export function HomePage() {
  usePageTitle()
  const events = useEvents()
  const upcoming = events.data ? upcomingEvents(events.data) : []
  const cities = events.data ? cityCounts(events.data) : []
  const featured = upcoming[0]

  return (
    <>
      <section className="home-hero">
        <div className="home-hero__intro">
          <h1 className="home-hero__title">
            La próxima experiencia
            <span> ya tiene fecha.</span>
          </h1>
          <p className="home-hero__lede">
            Conciertos, rutas, teatro y planes para salir de la rutina. Encuentra el evento, elige
            tu modalidad y guarda el tiquete en tu cuenta.
          </p>
          <div className="home-hero__actions">
            <Link to="/eventos" className="btn btn--primary btn--lg">
              Explorar la cartelera
              <ArrowRight aria-hidden="true" size={17} />
            </Link>
            <Link to="/ingresar?modo=registro&rol=COMPANY" className="btn btn--outline btn--lg">
              Publicar un evento
            </Link>
          </div>
          <dl className="home-hero__facts">
            <div>
              <dt>Eventos por venir</dt>
              <dd>{events.isLoading ? '—' : upcoming.length}</dd>
            </div>
            <div>
              <dt>Ciudades en cartel</dt>
              <dd>{events.isLoading ? '—' : cities.length}</dd>
            </div>
            <div>
              <dt>Reserva</dt>
              <dd>Sin pago en línea</dd>
            </div>
          </dl>
        </div>

        <div className="home-hero__stage">
          {events.isLoading ? (
            <Skeleton className="home-hero__skeleton" />
          ) : events.isError ? (
            <ErrorState
              title="La cartelera no respondió"
              message="No pudimos cargar los eventos. Revisa que la API esté en marcha."
              onRetry={() => events.refetch()}
              compact
            />
          ) : featured ? (
            <Link to={`/eventos/${featured.id}`} className="home-feature">
              <EventPoster event={featured} eager className="home-feature__poster" />
              <div className="home-feature__meta">
                <h2>{featured.title}</h2>
                <p>
                  {formatDateParts(featured.date).day} {formatDateParts(featured.date).month} ·{' '}
                  {formatDateParts(featured.date).time} · {featured.city}
                </p>
                <span className="home-feature__cta">
                  Ver evento <ArrowUpRight aria-hidden="true" size={16} />
                </span>
              </div>
            </Link>
          ) : (
            <div className="home-hero__empty">
              <CalendarDays aria-hidden="true" size={28} />
              <h2>La cartelera está esperando su primer evento</h2>
              <p>
                Todavía no hay eventos publicados. Si organizas experiencias, puedes crear una
                cuenta de empresa y publicar el primero.
              </p>
              <Link to="/ingresar?modo=registro&rol=COMPANY" className="btn btn--primary">
                Crear cuenta de empresa
              </Link>
            </div>
          )}
        </div>
      </section>

      <section className="home-section">
        <div className="section-heading">
          <h2>En cartelera</h2>
          <Link to="/eventos" className="text-link">
            Ver toda la cartelera <ArrowRight aria-hidden="true" size={15} />
          </Link>
        </div>
        {events.isLoading ? (
          <div className="rail">
            {[0, 1, 2, 3].map((item) => (
              <Skeleton key={item} className="rail__skeleton" />
            ))}
          </div>
        ) : events.isError ? null : upcoming.length === 0 ? (
          <EmptyState
            icon={<CalendarDays size={22} />}
            title="Aún no hay eventos publicados"
            description="Cuando una empresa publique su primera experiencia, aparecerá aquí con fecha, ciudad y cupos disponibles."
            action={
              <Link to="/ingresar?modo=registro&rol=COMPANY" className="btn btn--outline">
                Publicar un evento
              </Link>
            }
          />
        ) : (
          <div className="rail">
            {upcoming.slice(0, 5).map((event) => {
              const date = formatDateParts(event.date)
              return (
                <Link key={event.id} to={`/eventos/${event.id}`} className="rail-item">
                  <span className="rail-item__date">
                    <strong>{date.day}</strong>
                    <span>{date.month}</span>
                  </span>
                  <span className="rail-item__body">
                    <span className="rail-item__category">{event.category}</span>
                    <strong className="rail-item__title">{event.title}</strong>
                    <span className="rail-item__meta">
                      {event.city} · {event.company_name ?? 'Organizador'}
                    </span>
                  </span>
                  <span className="rail-item__side">
                    <span>{formatCurrency(event.price, event.currency)}</span>
                    <span className="rail-item__available">
                      {event.available > 0 ? `${event.available} cupos` : 'Agotado'}
                    </span>
                  </span>
                  <ArrowUpRight aria-hidden="true" size={18} className="rail-item__arrow" />
                </Link>
              )
            })}
          </div>
        )}
      </section>

      {cities.length > 0 ? (
        <section className="home-section home-cities">
          <div className="section-heading">
            <h2>Dónde está pasando</h2>
            <p>Ciudades con eventos por venir en este momento.</p>
          </div>
          <div className="city-list">
            {cities.map((entry) => (
              <Link
                key={entry.city}
                to={`/eventos?ciudad=${encodeURIComponent(entry.city)}`}
                className="city-row"
              >
                <span className="city-row__name">{entry.city}</span>
                <span className="city-row__count">
                  {entry.count} {entry.count === 1 ? 'evento' : 'eventos'}
                </span>
                <ArrowUpRight aria-hidden="true" size={17} />
              </Link>
            ))}
          </div>
        </section>
      ) : null}

      <section className="company-cta">
        <div className="company-cta__copy">
          <h2>Tu evento merece una cartelera propia.</h2>
          <p>
            Publica la fecha, abre los cupos y sigue la ocupación desde una mesa de trabajo hecha
            para operar: reservas, asistencia, movimientos y perfiles en un solo lugar.
          </p>
          <Link to="/ingresar?modo=registro&rol=COMPANY" className="btn btn--primary btn--lg">
            Crear cuenta de empresa
            <ArrowRight aria-hidden="true" size={17} />
          </Link>
        </div>
        <ol className="company-cta__steps">
          <li>
            <span>01</span>
            <div>
              <strong>Publica</strong>
              <p>Fecha, lugar, precio, cupo y cartel en un formulario breve.</p>
            </div>
          </li>
          <li>
            <span>02</span>
            <div>
              <strong>Opera</strong>
              <p>Consulta reservas, confirma asistencia y controla la ocupación.</p>
            </div>
          </li>
          <li>
            <span>03</span>
            <div>
              <strong>Revisa</strong>
              <p>Ventas registradas, cancelaciones y gastos por evento.</p>
            </div>
          </li>
        </ol>
      </section>
    </>
  )
}

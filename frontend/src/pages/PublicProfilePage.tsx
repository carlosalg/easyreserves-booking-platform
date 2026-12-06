import { Link, useParams } from 'react-router-dom'
import { ArrowLeft, CalendarDays, MapPin, ShieldCheck } from 'lucide-react'
import { usePublicProfile } from '../hooks/community'
import { useEvents } from '../hooks/events'
import { usePageTitle } from '../hooks/usePageTitle'
import { errorMessage } from '../lib/errors'
import { formatDate, initials } from '../lib/format'
import { Badge } from '../components/ui/Badge'
import { EmptyState } from '../components/ui/EmptyState'
import { ErrorState } from '../components/ui/ErrorState'
import { Skeleton } from '../components/ui/Loading'
import { EventGrid } from '../components/events/EventGrid'

export function PublicProfilePage() {
  const { userId } = useParams()
  const profile = usePublicProfile(userId)
  const events = useEvents()
  usePageTitle(profile.data?.name)

  if (profile.isLoading) {
    return (
      <div className="page profile-public">
        <Skeleton className="profile-public__skeleton" />
      </div>
    )
  }

  if (profile.isError || !profile.data) {
    return (
      <div className="page">
        <ErrorState
          title="No encontramos este perfil"
          message={profile.error ? errorMessage(profile.error) : 'El perfil no está disponible.'}
          onRetry={() => profile.refetch()}
        />
        <Link to="/eventos" className="btn btn--outline">
          Volver a la cartelera
        </Link>
      </div>
    )
  }

  const data = profile.data
  const attended = data.attended_events
    .map((entry) => events.data?.find((event) => event.id === entry.event_id))
    .filter((event): event is NonNullable<typeof event> => Boolean(event))

  return (
    <div className="page profile-public">
      <Link to="/eventos" className="text-link">
        <ArrowLeft aria-hidden="true" size={15} />
        Volver a la cartelera
      </Link>

      <header className="profile-hero">
        <div className="profile-hero__avatar">
          {data.avatar ? (
            <img src={data.avatar} alt={`Foto de ${data.name}`} />
          ) : (
            <span aria-hidden="true">{initials(data.name)}</span>
          )}
        </div>
        <div className="profile-hero__body">
          <div className="profile-hero__tags">
            <Badge tone={data.role === 'COMPANY' ? 'cobalt' : 'ink'}>
              {data.role === 'COMPANY' ? 'Empresa' : 'Cliente'}
            </Badge>
            {data.show_activity ? (
              <span className="profile-hero__public">
                <ShieldCheck aria-hidden="true" size={14} />
                Actividad pública
              </span>
            ) : null}
          </div>
          <h1>{data.name}</h1>
          <p className="profile-hero__location">
            <MapPin aria-hidden="true" size={15} />
            {[data.city, data.department, data.country].filter(Boolean).join(', ') ||
              'Ubicación no indicada'}
          </p>
          <p className="profile-hero__bio">
            {data.bio || 'Esta cuenta todavía no agregó una descripción pública.'}
          </p>
        </div>
      </header>

      {data.role === 'COMPANY' ? (
        <section className="profile-section">
          <div className="section-heading">
            <h2>Eventos publicados</h2>
            <span className="section-count">{data.events.length}</span>
          </div>
          {data.events.length === 0 ? (
            <EmptyState
              icon={<CalendarDays size={22} />}
              title="Sin eventos publicados"
              description="Esta empresa todavía no tiene eventos disponibles en la cartelera."
            />
          ) : (
            <EventGrid events={data.events} />
          )}
        </section>
      ) : (
        <section className="profile-section">
          <div className="section-heading">
            <h2>Actividad compartida</h2>
          </div>
          {!data.show_activity ? (
            <EmptyState
              icon={<ShieldCheck size={22} />}
              title="Actividad privada"
              description="Esta persona decidió no mostrar su actividad en el perfil público."
              compact
            />
          ) : attended.length === 0 ? (
            <EmptyState
              icon={<CalendarDays size={22} />}
              title="Todavía no hay experiencias públicas"
              description="Cuando la empresa confirme su asistencia a un evento, aparecerá en esta lista."
              compact
            />
          ) : (
            <ul className="attended-list">
              {attended.map((event) => (
                <li key={event.id}>
                  <Link to={`/eventos/${event.id}`} className="attended-row">
                    <span>
                      <strong>{event.title}</strong>
                      <small>
                        {event.city} ·{' '}
                        {formatDate(
                          event.date,
                          { dateStyle: 'medium' },
                          event.timezone,
                        )}
                      </small>
                    </span>
                    <Badge tone="success">Asistió</Badge>
                  </Link>
                </li>
              ))}
            </ul>
          )}
        </section>
      )}
    </div>
  )
}

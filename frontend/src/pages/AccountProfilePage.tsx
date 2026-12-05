import { useEffect, useState, type FormEvent } from 'react'
import { Link, Navigate } from 'react-router-dom'
import { Copy, ExternalLink, Save } from 'lucide-react'
import { useSession } from '../state/session'
import { useToast } from '../state/toast'
import { useUpdateAccount } from '../hooks/community'
import { usePageTitle } from '../hooks/usePageTitle'
import { errorMessage } from '../lib/errors'
import { initials } from '../lib/format'
import { isUrl, minLength } from '../lib/validation'
import { Badge } from '../components/ui/Badge'
import { Button } from '../components/ui/Button'
import { Field } from '../components/ui/Field'
import { Input } from '../components/ui/Input'
import { Textarea } from '../components/ui/Textarea'

export function AccountProfilePage() {
  const { user, updateSession } = useSession()
  const { push } = useToast()
  const mutation = useUpdateAccount(user?.id)
  const [name, setName] = useState(user?.name ?? '')
  const [bio, setBio] = useState(user?.bio ?? '')
  const [avatar, setAvatar] = useState(user?.avatar ?? '')
  const [zone, setZone] = useState(user?.zone ?? '')
  const [showActivity, setShowActivity] = useState(user?.show_activity ?? false)
  const [error, setError] = useState<string | null>(null)

  usePageTitle('Mi perfil')

  useEffect(() => {
    if (!user) return
    setName(user.name)
    setBio(user.bio ?? '')
    setAvatar(user.avatar ?? '')
    setZone(user.zone ?? '')
    setShowActivity(user.show_activity)
  }, [user])

  if (!user) {
    return <Navigate to="/ingresar?next=%2Fperfil" replace />
  }

  const save = (event: FormEvent) => {
    event.preventDefault()
    setError(null)
    const nameError = minLength(name, 2, 'El nombre')
    if (nameError) {
      setError(nameError)
      return
    }
    if (!isUrl(avatar)) {
      setError('La imagen debe ser una URL http o https.')
      return
    }
    mutation.mutate(
      {
        name: name.trim(),
        bio: bio.trim(),
        avatar: avatar.trim() || null,
        zone: zone.trim() || null,
        show_activity: showActivity,
      },
      {
        onSuccess: (account) => {
          updateSession(account)
          push('success', 'Perfil actualizado', 'Los cambios ya se reflejan en tu cuenta.')
        },
        onError: (mutationError) => setError(errorMessage(mutationError)),
      },
    )
  }

  const copyId = async () => {
    try {
      await navigator.clipboard.writeText(user.id)
      push('success', 'Identificador copiado', 'Guárdalo para recuperar la sesión en este navegador.')
    } catch {
      push('error', 'No se pudo copiar', 'Selecciona el identificador y cópialo manualmente.')
    }
  }

  return (
    <div className="page page--profile">
      <header className="page-heading">
        <h1>Mi perfil</h1>
        <p className="page-heading__lede">
          Así te ven otras personas en EasyReserves. El correo y los datos de identificación no se
          muestran en el perfil público.
        </p>
      </header>

      <div className="profile-layout">
        <aside className="profile-card">
          <div className="profile-card__avatar">
            {avatar ? (
              <img src={avatar} alt={`Foto de ${user.name}`} />
            ) : (
              <span aria-hidden="true">{initials(user.name)}</span>
            )}
          </div>
          <h2>{user.name}</h2>
          <Badge tone={user.role === 'COMPANY' ? 'cobalt' : 'ink'}>
            {user.role === 'COMPANY' ? 'Empresa' : 'Cliente'}
          </Badge>
          <p className="profile-card__location">
            {[user.city, user.department, user.country].filter(Boolean).join(', ')}
          </p>
          <p className="profile-card__email">{user.email}</p>
          <Link to={`/perfiles/${user.id}`} className="text-link">
            Ver perfil público <ExternalLink aria-hidden="true" size={14} />
          </Link>
          <div className="profile-card__id">
            <span>Identificador de cuenta</span>
            <code>{user.id}</code>
            <Button variant="ghost" size="sm" onClick={copyId} icon={<Copy size={14} />}>
              Copiar
            </Button>
          </div>
          <p className="profile-card__note">
            La sesión se guarda en este navegador. No hay contraseña ni autorización real en este
            prototipo.
          </p>
        </aside>

        <form className="profile-form" onSubmit={save} noValidate>
          <section className="form-section">
            <h2>Datos públicos</h2>
            <Field label={user.role === 'COMPANY' ? 'Nombre de la empresa' : 'Nombre'} htmlFor="profile-name">
              <Input
                id="profile-name"
                value={name}
                onChange={(event) => setName(event.target.value)}
                maxLength={120}
              />
            </Field>
            <Field
              label="Descripción"
              htmlFor="profile-bio"
              hint="Aparece en tu perfil público. Máximo 1200 caracteres."
            >
              <Textarea
                id="profile-bio"
                value={bio}
                onChange={(event) => setBio(event.target.value)}
                rows={5}
                maxLength={1200}
                placeholder="Cuenta quién eres o qué tipo de experiencias te gustan."
              />
            </Field>
            <Field
              label="Imagen de perfil o logo"
              htmlFor="profile-avatar"
              hint="URL pública de una imagen. No hay carga de archivos en esta versión."
            >
              <Input
                id="profile-avatar"
                type="url"
                value={avatar}
                onChange={(event) => setAvatar(event.target.value)}
                placeholder="https://…"
                maxLength={500}
              />
            </Field>
            {user.role === 'COMPANY' ? (
              <Field label="Zona de operación" htmlFor="profile-zone" hint="Opcional.">
                <Input
                  id="profile-zone"
                  value={zone}
                  onChange={(event) => setZone(event.target.value)}
                  maxLength={120}
                />
              </Field>
            ) : null}
            {user.role === 'CLIENT' ? (
              <label className="toggle-row">
                <input
                  type="checkbox"
                  checked={showActivity}
                  onChange={(event) => setShowActivity(event.target.checked)}
                />
                <span>
                  <strong>Mostrar mi actividad pública</strong>
                  <small>
                    Permite que tu perfil muestre los eventos a los que asististe. Las reservas y
                    los datos personales no se muestran.
                  </small>
                </span>
              </label>
            ) : null}
          </section>

          {error ? (
            <p className="form-alert" role="alert">
              {error}
            </p>
          ) : null}

          <div className="profile-form__actions">
            <Button type="submit" loading={mutation.isPending} icon={<Save size={16} />}>
              Guardar cambios
            </Button>
            <Link to={user.role === 'COMPANY' ? '/empresa' : '/panel'} className="btn btn--ghost">
              Volver al panel
            </Link>
          </div>
        </form>
      </div>
    </div>
  )
}

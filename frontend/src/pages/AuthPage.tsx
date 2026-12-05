import { useEffect, useMemo, useState, type FormEvent } from 'react'
import { Link, useNavigate, useSearchParams } from 'react-router-dom'
import { ArrowRight, KeyRound, ShieldAlert } from 'lucide-react'
import { useMutation } from '@tanstack/react-query'
import { api } from '../lib/api'
import { ApiError, errorMessage } from '../lib/errors'
import type { RegisterPayload, Role } from '../lib/types'
import { firstError, required, validEmail, minLength } from '../lib/validation'
import { safeNextPath, useSession } from '../state/session'
import { useToast } from '../state/toast'
import { usePageTitle } from '../hooks/usePageTitle'
import { Button } from '../components/ui/Button'
import { Field } from '../components/ui/Field'
import { Input } from '../components/ui/Input'
import { Select } from '../components/ui/Select'
import { Textarea } from '../components/ui/Textarea'

type Mode = 'registro' | 'identificar'

interface RegisterFields {
  name: string
  email: string
  country: string
  department: string
  city: string
  zone: string
  bio: string
  owner_name: string
  tax_id: string
  currency: string
}

const emptyFields: RegisterFields = {
  name: '',
  email: '',
  country: 'Colombia',
  department: '',
  city: '',
  zone: '',
  bio: '',
  owner_name: '',
  tax_id: '',
  currency: 'COP',
}

export function AuthPage() {
  const [searchParams] = useSearchParams()
  const navigate = useNavigate()
  const { user, setSession, clearSession } = useSession()
  const { push } = useToast()
  const nextParam = searchParams.get('next')
  const modeParam = searchParams.get('modo')
  const roleParam = searchParams.get('rol')
  const initialMode: Mode = modeParam === 'identificar' ? 'identificar' : 'registro'
  const [mode, setMode] = useState<Mode>(initialMode)
  const [role, setRole] = useState<Role>(roleParam === 'COMPANY' ? 'COMPANY' : 'CLIENT')
  const [fields, setFields] = useState<RegisterFields>(emptyFields)
  const [errors, setErrors] = useState<Record<string, string | null>>({})
  const [formError, setFormError] = useState<string | null>(null)
  const [accountId, setAccountId] = useState('')

  usePageTitle(mode === 'identificar' ? 'Ingresar' : 'Crear cuenta')

  useEffect(() => {
    setMode(modeParam === 'identificar' ? 'identificar' : 'registro')
    setRole(roleParam === 'COMPANY' ? 'COMPANY' : 'CLIENT')
  }, [modeParam, roleParam])

  const register = useMutation({
    mutationFn: (payload: RegisterPayload) => api.register(payload),
    onSuccess: (account) => {
      setSession(account)
      push('success', 'Cuenta creada', 'Ya puedes reservar y gestionar tu actividad.')
      navigate(
        safeNextPath(nextParam, account.role === 'COMPANY' ? '/empresa' : '/panel'),
        { replace: true },
      )
    },
    onError: (error) => {
      if (error instanceof ApiError) {
        setErrors((current) => ({ ...current, ...error.fieldErrors }))
      }
      setFormError(errorMessage(error))
    },
  })

  const identify = useMutation({
    mutationFn: (userId: string) => api.getAccount(userId.trim()),
    onSuccess: (account) => {
      setSession(account)
      push('success', 'Cuenta recuperada', `Sesión iniciada como ${account.name}.`)
      navigate(safeNextPath(nextParam, account.role === 'COMPANY' ? '/empresa' : '/panel'), {
        replace: true,
      })
    },
    onError: (error) => setFormError(errorMessage(error)),
  })

  const updateField = (field: keyof RegisterFields, value: string) => {
    setFields((current) => ({ ...current, [field]: value }))
    setErrors((current) => ({ ...current, [field]: null }))
    setFormError(null)
  }

  const switchMode = (nextMode: Mode) => {
    setMode(nextMode)
    setFormError(null)
    setErrors({})
  }

  const validate = useMemo(
    () => () => {
      const nextErrors: Record<string, string | null> = {
        name: minLength(fields.name, 2, 'El nombre'),
        email: validEmail(fields.email),
        country: required(fields.country, 'El país'),
        department: required(fields.department, 'El departamento'),
        city: required(fields.city, 'La ciudad'),
      }
      setErrors(nextErrors)
      return firstError(nextErrors)
    },
    [fields],
  )

  const submitRegister = (event: FormEvent) => {
    event.preventDefault()
    setFormError(null)
    const error = validate()
    if (error) {
      setFormError(error)
      return
    }
    const payload: RegisterPayload = {
      name: fields.name.trim(),
      email: fields.email.trim(),
      role,
      country: fields.country.trim(),
      department: fields.department.trim(),
      city: fields.city.trim(),
      zone: fields.zone.trim() || null,
      bio: fields.bio.trim(),
      currency: fields.currency,
      ...(role === 'COMPANY'
        ? {
            owner_name: fields.owner_name.trim() || null,
            tax_id: fields.tax_id.trim() || null,
          }
        : {}),
    }
    register.mutate(payload)
  }

  const submitIdentify = (event: FormEvent) => {
    event.preventDefault()
    setFormError(null)
    if (!accountId.trim()) {
      setFormError('Escribe el identificador de la cuenta.')
      return
    }
    identify.mutate(accountId)
  }

  if (user) {
    return (
      <div className="auth-page auth-page--active">
        <div className="auth-page__aside">
          <h1>Sesión activa.</h1>
          <p>
            Estás como <strong>{user.name}</strong> ({user.role === 'COMPANY' ? 'empresa' : 'cliente'}).
          </p>
        </div>
        <div className="auth-page__form">
          <h2>¿Qué quieres hacer?</h2>
          <Link
            to={user.role === 'COMPANY' ? '/empresa' : '/panel'}
            className="btn btn--primary btn--lg btn--full"
          >
            Ir a mi panel
          </Link>
          <Link to="/perfil" className="btn btn--outline btn--full">
            Ver mi perfil
          </Link>
          <Button variant="ghost" fullWidth onClick={clearSession}>
            Cerrar sesión y usar otra cuenta
          </Button>
        </div>
      </div>
    )
  }

  return (
    <div className="auth-page">
      <aside className="auth-page__aside">
        <h1>Entra a tu próxima experiencia.</h1>
        <p>
          Una cuenta te permite reservar cupos, guardar eventos, recibir recomendaciones y llevar
          tus tiquetes.
        </p>
        <ul className="auth-page__list">
          <li>Reserva con tu cupo y tu modalidad.</li>
          <li>Consulta y cancela desde tu panel.</li>
          <li>Publica eventos si representas una empresa.</li>
        </ul>
        <div className="auth-page__notice">
          <ShieldAlert aria-hidden="true" size={18} />
          <p>
            Este es un prototipo local: no hay contraseña ni autenticación real. No uses datos
            personales sensibles.
          </p>
        </div>
      </aside>

      <div className="auth-page__form">
        <div className="auth-tabs" role="tablist" aria-label="Acceso a la cuenta">
          <button
            type="button"
            role="tab"
            aria-selected={mode === 'registro'}
            className={mode === 'registro' ? 'auth-tab is-active' : 'auth-tab'}
            onClick={() => switchMode('registro')}
          >
            Crear cuenta
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={mode === 'identificar'}
            className={mode === 'identificar' ? 'auth-tab is-active' : 'auth-tab'}
            onClick={() => switchMode('identificar')}
          >
            Ya tengo cuenta
          </button>
        </div>

        {mode === 'registro' ? (
          <form onSubmit={submitRegister} noValidate>
            <fieldset className="role-picker">
              <legend>Tipo de cuenta</legend>
              <label className={role === 'CLIENT' ? 'role-option is-active' : 'role-option'}>
                <input
                  type="radio"
                  name="role"
                  value="CLIENT"
                  checked={role === 'CLIENT'}
                  onChange={() => setRole('CLIENT')}
                />
                <span>
                  <strong>Cliente</strong>
                  <small>Descubre, reserva y guarda experiencias.</small>
                </span>
              </label>
              <label className={role === 'COMPANY' ? 'role-option is-active' : 'role-option'}>
                <input
                  type="radio"
                  name="role"
                  value="COMPANY"
                  checked={role === 'COMPANY'}
                  onChange={() => setRole('COMPANY')}
                />
                <span>
                  <strong>Empresa</strong>
                  <small>Publica eventos y opera reservas.</small>
                </span>
              </label>
            </fieldset>

            <div className="form-grid">
              <Field
                label={role === 'COMPANY' ? 'Nombre de la empresa' : 'Nombre completo'}
                htmlFor="register-name"
                error={errors.name}
                required
              >
                <Input
                  id="register-name"
                  value={fields.name}
                  onChange={(event) => updateField('name', event.target.value)}
                  autoComplete="name"
                  invalid={Boolean(errors.name)}
                />
              </Field>
              <Field label="Correo electrónico" htmlFor="register-email" error={errors.email} required>
                <Input
                  id="register-email"
                  type="email"
                  value={fields.email}
                  onChange={(event) => updateField('email', event.target.value)}
                  autoComplete="email"
                  invalid={Boolean(errors.email)}
                />
              </Field>
              <Field label="País" htmlFor="register-country" error={errors.country} required>
                <Input
                  id="register-country"
                  value={fields.country}
                  onChange={(event) => updateField('country', event.target.value)}
                  autoComplete="country-name"
                  invalid={Boolean(errors.country)}
                />
              </Field>
              <Field label="Departamento" htmlFor="register-department" error={errors.department} required>
                <Input
                  id="register-department"
                  value={fields.department}
                  onChange={(event) => updateField('department', event.target.value)}
                  autoComplete="address-level1"
                  invalid={Boolean(errors.department)}
                />
              </Field>
              <Field label="Ciudad" htmlFor="register-city" error={errors.city} required>
                <Input
                  id="register-city"
                  value={fields.city}
                  onChange={(event) => updateField('city', event.target.value)}
                  autoComplete="address-level2"
                  invalid={Boolean(errors.city)}
                />
              </Field>
              <Field
                label={role === 'COMPANY' ? 'Zona de operación' : 'Zona o barrio'}
                htmlFor="register-zone"
                hint="Opcional. Ayuda a ubicar la cuenta."
              >
                <Input
                  id="register-zone"
                  value={fields.zone}
                  onChange={(event) => updateField('zone', event.target.value)}
                />
              </Field>
            </div>

            {role === 'COMPANY' ? (
              <div className="form-grid">
                <Field label="Representante legal" htmlFor="register-owner" hint="Opcional.">
                  <Input
                    id="register-owner"
                    value={fields.owner_name}
                    onChange={(event) => updateField('owner_name', event.target.value)}
                  />
                </Field>
                <Field label="NIT o identificación tributaria" htmlFor="register-tax" hint="Opcional.">
                  <Input
                    id="register-tax"
                    value={fields.tax_id}
                    onChange={(event) => updateField('tax_id', event.target.value)}
                  />
                </Field>
                <Field label="Moneda de operación" htmlFor="register-currency">
                  <Select
                    id="register-currency"
                    value={fields.currency}
                    onChange={(event) => updateField('currency', event.target.value)}
                  >
                    <option value="COP">COP · Peso colombiano</option>
                    <option value="USD">USD · Dólar</option>
                    <option value="EUR">EUR · Euro</option>
                  </Select>
                </Field>
              </div>
            ) : null}

            <Field
              label="Descripción pública"
              htmlFor="register-bio"
              hint="Opcional. Aparece en tu perfil público."
            >
              <Textarea
                id="register-bio"
                rows={3}
                maxLength={1200}
                value={fields.bio}
                onChange={(event) => updateField('bio', event.target.value)}
                placeholder={
                  role === 'COMPANY'
                    ? 'Qué tipo de experiencias organiza tu empresa.'
                    : 'Qué tipo de eventos disfrutas.'
                }
              />
            </Field>

            {formError ? (
              <p className="form-alert" role="alert">
                {formError}
              </p>
            ) : null}

            <Button
              type="submit"
              size="lg"
              fullWidth
              loading={register.isPending}
              icon={<ArrowRight size={17} />}
            >
              Crear cuenta
            </Button>
            <p className="auth-page__fine">
              Sin contraseña. La sesión se guarda en este navegador y se identifica por el ID de la
              cuenta.
            </p>
          </form>
        ) : (
          <form onSubmit={submitIdentify} noValidate>
            <KeyRound aria-hidden="true" size={26} className="auth-page__key" />
            <h2>Recupera tu sesión</h2>
            <p className="auth-page__explain">
              Si creaste una cuenta en este navegador, tu identificador está en la página de perfil.
              Pégalo aquí para continuar.
            </p>
            <Field
              label="Identificador de cuenta"
              htmlFor="account-id"
              hint="Formato UUID, por ejemplo: 6f0c2f3e-…"
            >
              <Input
                id="account-id"
                value={accountId}
                onChange={(event) => {
                  setAccountId(event.target.value)
                  setFormError(null)
                }}
                placeholder="Pega el identificador"
                autoComplete="off"
                spellCheck={false}
              />
            </Field>
            {formError ? (
              <p className="form-alert" role="alert">
                {formError}
              </p>
            ) : null}
            <Button type="submit" size="lg" fullWidth loading={identify.isPending}>
              Continuar
            </Button>
            <p className="auth-page__fine">
              Esto no es autenticación: cualquiera que conozca un identificador puede abrir la
              cuenta. Es una limitación conocida del prototipo.
            </p>
          </form>
        )}
      </div>
    </div>
  )
}

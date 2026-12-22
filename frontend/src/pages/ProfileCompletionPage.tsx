import { useState, type FormEvent } from 'react'
import { Navigate, useNavigate, useSearchParams } from 'react-router-dom'
import { usePageTitle } from '../hooks/usePageTitle'
import { ApiError, errorMessage } from '../lib/errors'
import { safeNextPath, useSession } from '../state/session'
import type { ProfilePayload, Role } from '../lib/types'
import { Button } from '../components/ui/Button'
import { Field, useFieldId } from '../components/ui/Field'
import { Input } from '../components/ui/Input'
import { Loading } from '../components/ui/Loading'
import { Select } from '../components/ui/Select'
import { Textarea } from '../components/ui/Textarea'

interface Fields {
  name: string
  country: string
  department: string
  city: string
  zone: string
  bio: string
  owner_name: string
  tax_id: string
  currency: string
}

const initialFields: Fields = {
  name: '',
  country: 'Colombia',
  department: '',
  city: '',
  zone: '',
  bio: '',
  owner_name: '',
  tax_id: '',
  currency: 'COP',
}

const roleCopy: Record<Role, { title: string; lede: string }> = {
  CLIENT: {
    title: 'Completa tu perfil de cliente',
    lede: 'Usaremos estos datos para tu cuenta y tus reservas. No puedes elegir el rol desde aquí.',
  },
  COMPANY: {
    title: 'Completa el perfil de tu empresa',
    lede: 'El rol de empresa viene del grupo COMPANY de Cognito. Completa los datos operativos.',
  },
  ADMIN: {
    title: 'Completa tu perfil administrativo',
    lede: 'El rol ADMIN viene de Cognito. El panel administrativo no está disponible en esta versión.',
  },
}

export function ProfileCompletionPage() {
  const [searchParams] = useSearchParams()
  const navigate = useNavigate()
  const { status, pendingRole, completeProfile } = useSession()
  const [fields, setFields] = useState<Fields>(initialFields)
  const [errors, setErrors] = useState<Record<string, string>>({})
  const [formError, setFormError] = useState<string | null>(null)
  const [submitting, setSubmitting] = useState(false)
  const nameId = useFieldId('profile-name')
  const countryId = useFieldId('profile-country')
  const departmentId = useFieldId('profile-department')
  const cityId = useFieldId('profile-city')
  const zoneId = useFieldId('profile-zone')
  const bioId = useFieldId('profile-bio')
  const ownerId = useFieldId('profile-owner')
  const taxId = useFieldId('profile-tax')
  const currencyId = useFieldId('profile-currency')

  const role = pendingRole ?? 'CLIENT'
  const next = safeNextPath(
    searchParams.get('next'),
    role === 'COMPANY' ? '/empresa' : role === 'ADMIN' ? '/' : '/panel',
  )
  const copy = roleCopy[role]

  usePageTitle('Completar perfil')

  if (status === 'loading') {
    return (
      <div className="auth-page">
        <div className="auth-page__form">
          <Loading label="Preparando tu perfil" />
        </div>
      </div>
    )
  }

  if (status === 'authenticated') {
    return <Navigate to={next} replace />
  }

  if (status === 'anonymous' || status === 'unconfigured' || status === 'error') {
    return <Navigate to="/ingresar" replace />
  }

  const update = (field: keyof Fields, value: string) => {
    setFields((current) => ({ ...current, [field]: value }))
    setErrors((current) => {
      const nextErrors = { ...current }
      delete nextErrors[field]
      return nextErrors
    })
    setFormError(null)
  }

  const submit = async (event: FormEvent) => {
    event.preventDefault()
    setFormError(null)
    const nextErrors: Record<string, string> = {}
    if (fields.name.trim().length < 2) nextErrors.name = 'Escribe tu nombre.'
    if (!fields.country.trim()) nextErrors.country = 'Indica el país.'
    if (!fields.department.trim()) nextErrors.department = 'Indica el departamento.'
    if (!fields.city.trim()) nextErrors.city = 'Indica la ciudad.'
    setErrors(nextErrors)
    if (Object.keys(nextErrors).length > 0) return

    const payload: ProfilePayload = {
      name: fields.name.trim(),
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

    setSubmitting(true)
    try {
      const account = await completeProfile(payload)
      navigate(
        account.role === 'COMPANY'
          ? '/empresa'
          : account.role === 'ADMIN'
            ? '/'
            : safeNextPath(searchParams.get('next'), '/panel'),
        { replace: true },
      )
    } catch (caught) {
      if (caught instanceof ApiError) {
        setErrors(caught.fieldErrors)
      }
      setFormError(errorMessage(caught))
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <div className="auth-page">
      <div className="auth-page__aside">
        <span className="eyebrow">Cuenta verificada</span>
        <h1>{copy.title}</h1>
        <p>{copy.lede}</p>
        <p className="auth-page__fine">
          Tu identidad y tu rol ya fueron validados por el backend. Este formulario solo crea el
          perfil local que referencia tus reservas y eventos.
        </p>
      </div>
      <form className="auth-page__form" onSubmit={submit} noValidate>
        <h2>Datos de la cuenta</h2>
        {formError ? (
          <p className="form-alert" role="alert">
            {formError}
          </p>
        ) : null}

        <Field label="Nombre" htmlFor={nameId} error={errors.name} required>
          <Input
            id={nameId}
            value={fields.name}
            onChange={(event) => update('name', event.target.value)}
            autoComplete="name"
            invalid={Boolean(errors.name)}
          />
        </Field>
        <Field label="País" htmlFor={countryId} error={errors.country} required>
          <Input
            id={countryId}
            value={fields.country}
            onChange={(event) => update('country', event.target.value)}
            autoComplete="country-name"
            invalid={Boolean(errors.country)}
          />
        </Field>
        <div className="form-grid">
          <Field label="Departamento" htmlFor={departmentId} error={errors.department} required>
            <Input
              id={departmentId}
              value={fields.department}
              onChange={(event) => update('department', event.target.value)}
              autoComplete="address-level1"
              invalid={Boolean(errors.department)}
            />
          </Field>
          <Field label="Ciudad" htmlFor={cityId} error={errors.city} required>
            <Input
              id={cityId}
              value={fields.city}
              onChange={(event) => update('city', event.target.value)}
              autoComplete="address-level2"
              invalid={Boolean(errors.city)}
            />
          </Field>
        </div>
        <Field label="Zona o barrio" htmlFor={zoneId} hint="Opcional">
          <Input
            id={zoneId}
            value={fields.zone}
            onChange={(event) => update('zone', event.target.value)}
            autoComplete="address-level3"
          />
        </Field>
        <Field label="Biografía" htmlFor={bioId} hint="Máximo 1200 caracteres">
          <Textarea
            id={bioId}
            value={fields.bio}
            onChange={(event) => update('bio', event.target.value)}
            maxLength={1200}
            rows={3}
          />
        </Field>

        {role === 'COMPANY' ? (
          <>
            <Field label="Representante legal" htmlFor={ownerId} hint="Opcional">
              <Input
                id={ownerId}
                value={fields.owner_name}
                onChange={(event) => update('owner_name', event.target.value)}
              />
            </Field>
            <Field label="NIT o identificación fiscal" htmlFor={taxId} hint="Opcional">
              <Input
                id={taxId}
                value={fields.tax_id}
                onChange={(event) => update('tax_id', event.target.value)}
              />
            </Field>
            <Field label="Moneda" htmlFor={currencyId}>
              <Select
                id={currencyId}
                value={fields.currency}
                onChange={(event) => update('currency', event.target.value)}
              >
                <option value="COP">COP</option>
                <option value="USD">USD</option>
                <option value="EUR">EUR</option>
              </Select>
            </Field>
          </>
        ) : null}

        <Button type="submit" variant="primary" size="lg" fullWidth loading={submitting}>
          Guardar perfil y continuar
        </Button>
      </form>
    </div>
  )
}

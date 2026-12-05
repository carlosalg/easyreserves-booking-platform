import { useEffect, useState, type FormEvent } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { ArrowLeft, CalendarPlus, Image as ImageIcon } from 'lucide-react'
import { useSession } from '../../state/session'
import { useToast } from '../../state/toast'
import { useCreateEvent } from '../../hooks/events'
import { usePageTitle } from '../../hooks/usePageTitle'
import { errorMessage } from '../../lib/errors'
import { toDateTimeLocal } from '../../lib/format'
import {
  firstError,
  futureDateTime,
  isUrl,
  minLength,
  nonNegativeNumber,
  positiveInteger,
  required,
} from '../../lib/validation'
import { CompanyPageHeader } from '../../components/company/CompanyPageHeader'
import { Button } from '../../components/ui/Button'
import { Field } from '../../components/ui/Field'
import { Input } from '../../components/ui/Input'
import { Select } from '../../components/ui/Select'
import { Textarea } from '../../components/ui/Textarea'

const categories = [
  'Música',
  'Cultura',
  'Deportes',
  'Naturaleza',
  'Gastronomía',
  'Entretenimiento',
  'Educación',
]

export function CreateEventPage() {
  const { user } = useSession()
  const navigate = useNavigate()
  const { push } = useToast()
  const mutation = useCreateEvent()
  const [title, setTitle] = useState('')
  const [category, setCategory] = useState('')
  const [date, setDate] = useState('')
  const [city, setCity] = useState(user?.city ?? '')
  const [zone, setZone] = useState(user?.zone ?? '')
  const [price, setPrice] = useState('')
  const [capacity, setCapacity] = useState('')
  const [description, setDescription] = useState('')
  const [image, setImage] = useState('')
  const [imageFailed, setImageFailed] = useState(false)
  const [errors, setErrors] = useState<Record<string, string | null>>({})
  const [formError, setFormError] = useState<string | null>(null)

  usePageTitle('Crear evento')
  const minimumDate = toDateTimeLocal(new Date(Date.now() + 60 * 60 * 1000))

  useEffect(() => {
    setImageFailed(false)
  }, [image])

  if (!user) return null

  const submit = (event: FormEvent) => {
    event.preventDefault()
    setFormError(null)
    const nextErrors = {
      title: minLength(title, 3, 'El nombre'),
      category: required(category, 'La categoría'),
      date: futureDateTime(date),
      city: required(city, 'La ciudad'),
      capacity: positiveInteger(capacity, 'El cupo total'),
      price: nonNegativeNumber(price, 'El precio'),
      image: isUrl(image) ? null : 'La imagen debe ser una URL http o https.',
    }
    setErrors(nextErrors)
    const first = firstError(nextErrors)
    if (first) {
      setFormError(first)
      return
    }
    mutation.mutate(
      {
        company_id: user.id,
        title: title.trim(),
        category,
        date: new Date(date).toISOString(),
        city: city.trim(),
        country: user.country,
        department: user.department,
        zone: zone.trim() || null,
        price: Number(price),
        currency: user.currency || 'COP',
        capacity: Number(capacity),
        description: description.trim(),
        image: image.trim() || null,
      },
      {
        onSuccess: (created) => {
          push('success', 'Evento publicado', 'Ya está visible en la cartelera.')
          navigate(`/empresa/eventos/${created.id}`, { replace: true })
        },
        onError: (mutationError) => setFormError(errorMessage(mutationError)),
      },
    )
  }

  return (
    <div className="company-page">
      <Link to="/empresa/eventos" className="text-link">
        <ArrowLeft aria-hidden="true" size={15} />
        Volver a eventos
      </Link>
      <CompanyPageHeader
        title="Crear evento"
        description="Publica la información esencial. La fecha debe ser futura y el cupo mayor que cero."
      />

      <form className="event-form" onSubmit={submit} noValidate>
        <section className="form-section">
          <h2>Lo esencial</h2>
          <div className="form-grid">
            <Field label="Nombre del evento" htmlFor="event-title" error={errors.title} required>
              <Input
                id="event-title"
                value={title}
                onChange={(event) => setTitle(event.target.value)}
                maxLength={140}
                invalid={Boolean(errors.title)}
                placeholder="Noche de jazz en el patio"
              />
            </Field>
            <Field label="Categoría" htmlFor="event-category" error={errors.category} required>
              <Select
                id="event-category"
                value={category}
                onChange={(event) => setCategory(event.target.value)}
                invalid={Boolean(errors.category)}
              >
                <option value="">Selecciona una categoría</option>
                {categories.map((option) => (
                  <option key={option} value={option}>
                    {option}
                  </option>
                ))}
              </Select>
            </Field>
            <Field label="Fecha y hora" htmlFor="event-date" error={errors.date} required>
              <Input
                id="event-date"
                type="datetime-local"
                value={date}
                min={minimumDate}
                onChange={(event) => setDate(event.target.value)}
                invalid={Boolean(errors.date)}
              />
            </Field>
            <Field label="Ciudad" htmlFor="event-city" error={errors.city} required>
              <Input
                id="event-city"
                value={city}
                onChange={(event) => setCity(event.target.value)}
                invalid={Boolean(errors.city)}
              />
            </Field>
            <Field label="Zona o barrio" htmlFor="event-zone" hint="Opcional, ayuda a ubicar el lugar.">
              <Input
                id="event-zone"
                value={zone}
                onChange={(event) => setZone(event.target.value)}
                maxLength={120}
              />
            </Field>
          </div>
        </section>

        <section className="form-section">
          <h2>Precio y cupo</h2>
          <div className="form-grid">
            <Field
              label={`Precio por persona (${user.currency || 'COP'})`}
              htmlFor="event-price"
              error={errors.price}
              required
            >
              <Input
                id="event-price"
                inputMode="decimal"
                value={price}
                onChange={(event) => setPrice(event.target.value)}
                placeholder="0"
                invalid={Boolean(errors.price)}
              />
            </Field>
            <Field label="Cupo total" htmlFor="event-capacity" error={errors.capacity} required>
              <Input
                id="event-capacity"
                inputMode="numeric"
                value={capacity}
                onChange={(event) => setCapacity(event.target.value)}
                placeholder="100"
                invalid={Boolean(errors.capacity)}
              />
            </Field>
          </div>
          <p className="form-note">
            El cupo se descuenta con cada reserva confirmada y se libera si el titular cancela.
          </p>
        </section>

        <section className="form-section">
          <h2>Presentación</h2>
          <Field
            label="Descripción"
            htmlFor="event-description"
            hint="Cuenta qué va a pasar, qué incluye y qué debe saber el público."
          >
            <Textarea
              id="event-description"
              rows={5}
              value={description}
              onChange={(event) => setDescription(event.target.value)}
              placeholder="Una noche de música en vivo en el patio de la casa…"
            />
          </Field>
          <Field
            label="Imagen del evento"
            htmlFor="event-image"
            error={errors.image}
            hint="URL pública de una imagen. Si no la agregas, se usará un cartel tipográfico."
          >
            <Input
              id="event-image"
              type="url"
              value={image}
              onChange={(event) => setImage(event.target.value)}
              placeholder="https://…"
              invalid={Boolean(errors.image)}
            />
          </Field>
          {image ? (
            <div className="image-preview">
              {imageFailed ? (
                <p className="image-preview__error">
                  <ImageIcon aria-hidden="true" size={18} />
                  No pudimos cargar esa imagen. Revisa que la URL sea pública.
                </p>
              ) : (
                <img
                  src={image}
                  alt="Vista previa del evento"
                  onError={() => setImageFailed(true)}
                />
              )}
            </div>
          ) : null}
        </section>

        {formError ? (
          <p className="form-alert" role="alert">
            {formError}
          </p>
        ) : null}

        <div className="event-form__actions">
          <Button type="submit" size="lg" loading={mutation.isPending} icon={<CalendarPlus size={17} />}>
            Publicar evento
          </Button>
          <Link to="/empresa/eventos" className="btn btn--ghost">
            Cancelar
          </Link>
        </div>
      </form>
    </div>
  )
}

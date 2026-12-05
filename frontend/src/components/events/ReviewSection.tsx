import { useState } from 'react'
import { MessageSquare, Star } from 'lucide-react'
import type { Account, Review } from '../../lib/types'
import { formatDateShort } from '../../lib/format'
import { errorMessage } from '../../lib/errors'
import { useClientBookings } from '../../hooks/bookings'
import { useCreateReview, useReviews } from '../../hooks/community'
import { useToast } from '../../state/toast'
import { Button } from '../ui/Button'
import { StarPicker, StarRating } from '../ui/StarRating'
import { Textarea } from '../ui/Textarea'
import { Field, useFieldId } from '../ui/Field'
import { EmptyState } from '../ui/EmptyState'
import { ErrorState } from '../ui/ErrorState'
import { Loading } from '../ui/Loading'

function reviewAverage(reviews: Review[]): number | null {
  if (reviews.length === 0) return null
  return reviews.reduce((total, review) => total + review.stars, 0) / reviews.length
}

export function ReviewSection({ eventId, user }: { eventId: string; user: Account | null }) {
  const { push } = useToast()
  const reviews = useReviews(eventId)
  const bookings = useClientBookings(user?.role === 'CLIENT' ? user.id : undefined)
  const mutation = useCreateReview(eventId, user?.id)
  const [stars, setStars] = useState(5)
  const [comment, setComment] = useState('')
  const [error, setError] = useState<string | null>(null)
  const commentId = useFieldId('review-comment')

  const attended = Boolean(
    bookings.data?.some((booking) => booking.event_id === eventId && booking.status === 'COMPLETED'),
  )
  const alreadyReviewed = Boolean(
    reviews.data?.some((review) => review.customer_id === user?.id),
  )
  const average = reviews.data ? reviewAverage(reviews.data) : null

  const submit = () => {
    setError(null)
    mutation.mutate(
      { stars, comment },
      {
        onSuccess: () => {
          setComment('')
          push('success', 'Reseña publicada', 'Gracias por compartir tu experiencia.')
        },
        onError: (mutationError) => setError(errorMessage(mutationError)),
      },
    )
  }

  return (
    <section className="review-section" id="reviews" aria-labelledby="reviews-title">
      <div className="section-heading">
        <div className="review-section__head">
          <h2 id="reviews-title">Reseñas</h2>
          <StarRating value={average} count={reviews.data?.length} size={15} />
        </div>
      </div>

      {user?.role === 'CLIENT' ? (
        attended && !alreadyReviewed ? (
          <div className="review-form">
            <h3>Cuéntanos cómo fue</h3>
            <p>Tu asistencia está confirmada por la empresa. La reseña será pública.</p>
            <StarPicker value={stars} onChange={setStars} disabled={mutation.isPending} />
            <Field label="Comentario" htmlFor={commentId} hint="Opcional, máximo 1200 caracteres.">
              <Textarea
                id={commentId}
                value={comment}
                onChange={(event) => setComment(event.target.value)}
                rows={3}
                maxLength={1200}
                placeholder="¿Qué te gustó? ¿Qué debería saber alguien que vaya?"
              />
            </Field>
            {error ? (
              <p className="form-alert" role="alert">
                {error}
              </p>
            ) : null}
            <Button onClick={submit} loading={mutation.isPending} icon={<Star size={16} />}>
              Publicar reseña
            </Button>
          </div>
        ) : alreadyReviewed ? (
          <p className="review-note">
            <Star aria-hidden="true" size={15} /> Ya publicaste una reseña de este evento.
          </p>
        ) : (
          <p className="review-note">
            Podrás reseñar este evento cuando la empresa confirme tu asistencia.
          </p>
        )
      ) : user?.role === 'COMPANY' ? (
        <p className="review-note">Las cuentas de empresa no publican reseñas de clientes.</p>
      ) : (
        <p className="review-note">
          Las reseñas las escriben clientes que asistieron al evento.
        </p>
      )}

      {reviews.isLoading ? (
        <Loading label="Cargando reseñas" />
      ) : reviews.isError ? (
        <ErrorState
          message="No pudimos cargar las reseñas de este evento."
          onRetry={() => reviews.refetch()}
          compact
        />
      ) : reviews.data && reviews.data.length > 0 ? (
        <ul className="review-list">
          {reviews.data.map((review) => (
            <li key={review.id} className="review">
              <div className="review__head">
                <strong>{review.customer_name}</strong>
                <span className="review__stars" aria-label={`${review.stars} de 5`}>
                  {Array.from({ length: 5 }).map((_, index) => (
                    <Star
                      key={index}
                      aria-hidden="true"
                      size={13}
                      fill={index < review.stars ? 'currentColor' : 'none'}
                    />
                  ))}
                </span>
                <span className="review__date">{formatDateShort(review.created_at)}</span>
              </div>
              {review.comment ? <p>{review.comment}</p> : null}
            </li>
          ))}
        </ul>
      ) : (
        <EmptyState
          icon={<MessageSquare size={20} />}
          title="Todavía no hay reseñas"
          description="Las primeras impresiones aparecerán aquí después de que los asistentes califiquen el evento."
          compact
        />
      )}
    </section>
  )
}

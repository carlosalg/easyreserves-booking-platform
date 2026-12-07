import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api } from '../lib/api'
import { queryKeys } from '../lib/queryKeys'
import type { BookingPayload } from '../lib/types'
import { useIdempotencyKey } from './useIdempotencyKey'

export function useClientBookings(customerId: string | undefined) {
  return useQuery({
    queryKey: queryKeys.clientBookings(customerId ?? ''),
    queryFn: () => api.listClientBookings(customerId as string),
    enabled: Boolean(customerId),
    staleTime: 10_000,
  })
}

export function useCreateBooking(eventId: string) {
  const queryClient = useQueryClient()
  const idempotency = useIdempotencyKey()
  return useMutation({
    mutationFn: (payload: BookingPayload) =>
      api.createBooking(
        eventId,
        payload,
        idempotency.keyFor(
          JSON.stringify({
            eventId,
            quantity: payload.quantity,
            kind: payload.kind,
          }),
        ),
      ),
    onSuccess: (booking) => {
      idempotency.reset()
      queryClient.invalidateQueries({ queryKey: queryKeys.events })
      queryClient.invalidateQueries({ queryKey: queryKeys.event(eventId) })
      queryClient.invalidateQueries({
        queryKey: queryKeys.clientBookings(booking.customer_id),
      })
      queryClient.invalidateQueries({
        queryKey: queryKeys.recommendations(booking.customer_id),
      })
      queryClient.setQueryData(queryKeys.ticket(booking.id), undefined)
    },
  })
}

export function useCancelBooking() {
  const queryClient = useQueryClient()
  const idempotency = useIdempotencyKey()
  return useMutation({
    mutationFn: ({
      bookingId,
      reason,
    }: {
      bookingId: string
      reason?: string
    }) =>
      api.cancelBooking(
        bookingId,
        idempotency.keyFor(
          JSON.stringify({ bookingId, reason: reason?.trim() || null }),
        ),
        reason?.trim() || undefined,
      ),
    onSuccess: (booking) => {
      idempotency.reset()
      queryClient.invalidateQueries({ queryKey: queryKeys.events })
      queryClient.invalidateQueries({ queryKey: queryKeys.event(booking.event_id) })
      queryClient.invalidateQueries({ queryKey: queryKeys.clientBookings(booking.customer_id) })
      queryClient.invalidateQueries({
        queryKey: queryKeys.recommendations(booking.customer_id),
      })
      queryClient.invalidateQueries({ queryKey: queryKeys.ticket(booking.id) })
    },
  })
}

export function useTicket(bookingId: string | undefined, enabled = true) {
  return useQuery({
    queryKey: queryKeys.ticket(bookingId ?? ''),
    queryFn: () => api.getTicket(bookingId as string),
    enabled: Boolean(bookingId) && enabled,
    staleTime: 5_000,
  })
}

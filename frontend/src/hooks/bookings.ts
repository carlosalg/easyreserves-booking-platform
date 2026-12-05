import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api } from '../lib/api'
import { queryKeys } from '../lib/queryKeys'
import type { BookingPayload } from '../lib/types'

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
  return useMutation({
    mutationFn: (payload: BookingPayload) => api.createBooking(eventId, payload),
    onSuccess: (booking) => {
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

export function useCancelBooking(customerId: string | undefined) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (bookingId: string) => api.cancelBooking(bookingId, customerId as string),
    onSuccess: (booking) => {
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

export function useTicket(bookingId: string | undefined) {
  return useQuery({
    queryKey: queryKeys.ticket(bookingId ?? ''),
    queryFn: () => api.getTicket(bookingId as string),
    enabled: Boolean(bookingId),
    staleTime: 5_000,
  })
}

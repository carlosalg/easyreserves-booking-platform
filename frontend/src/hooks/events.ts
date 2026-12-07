import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api } from '../lib/api'
import { queryKeys } from '../lib/queryKeys'
import type { CreateEventPayload } from '../lib/types'
import { useIdempotencyKey } from './useIdempotencyKey'

export function useEvents() {
  return useQuery({
    queryKey: queryKeys.events,
    queryFn: api.listEvents,
    staleTime: 30_000,
  })
}

export function useEvent(eventId: string | undefined) {
  return useQuery({
    queryKey: queryKeys.event(eventId ?? ''),
    queryFn: () => api.getEvent(eventId as string),
    enabled: Boolean(eventId),
    staleTime: 15_000,
  })
}

export function useCreateEvent() {
  const queryClient = useQueryClient()
  const idempotency = useIdempotencyKey()
  return useMutation({
    mutationFn: (payload: CreateEventPayload) =>
      api.createEvent(
        payload,
        idempotency.keyFor(JSON.stringify(payload)),
      ),
    onSuccess: (event) => {
      idempotency.reset()
      queryClient.invalidateQueries({ queryKey: queryKeys.events })
      queryClient.invalidateQueries({ queryKey: queryKeys.dashboard(event.company_id) })
      queryClient.setQueryData(queryKeys.event(event.id), event)
    },
  })
}

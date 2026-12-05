import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api } from '../lib/api'
import { queryKeys } from '../lib/queryKeys'
import type { CreateEventPayload } from '../lib/types'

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
  return useMutation({
    mutationFn: (payload: CreateEventPayload) => api.createEvent(payload),
    onSuccess: (event) => {
      queryClient.invalidateQueries({ queryKey: queryKeys.events })
      queryClient.invalidateQueries({ queryKey: queryKeys.dashboard(event.company_id) })
      queryClient.setQueryData(queryKeys.event(event.id), event)
    },
  })
}

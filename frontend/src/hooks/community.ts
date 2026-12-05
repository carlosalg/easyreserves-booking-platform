import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api } from '../lib/api'
import { queryKeys } from '../lib/queryKeys'
import type { Account } from '../lib/types'

export function usePublicProfile(userId: string | undefined) {
  return useQuery({
    queryKey: queryKeys.profile(userId ?? ''),
    queryFn: () => api.publicProfile(userId as string),
    enabled: Boolean(userId),
    staleTime: 30_000,
  })
}

export function useRecommendations(customerId: string | undefined) {
  return useQuery({
    queryKey: queryKeys.recommendations(customerId ?? ''),
    queryFn: () => api.recommendations(customerId as string),
    enabled: Boolean(customerId),
    staleTime: 30_000,
  })
}

export function useReviews(eventId: string | undefined) {
  return useQuery({
    queryKey: queryKeys.reviews(eventId ?? ''),
    queryFn: () => api.listReviews(eventId as string),
    enabled: Boolean(eventId),
    staleTime: 15_000,
  })
}

export function useCreateReview(eventId: string, customerId: string | undefined) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: ({ stars, comment }: { stars: number; comment: string }) =>
      api.createReview(eventId, customerId as string, stars, comment),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: queryKeys.reviews(eventId) })
      queryClient.invalidateQueries({ queryKey: queryKeys.event(eventId) })
      queryClient.invalidateQueries({ queryKey: queryKeys.events })
    },
  })
}

export function useFavorites(customerId: string | undefined) {
  return useQuery({
    queryKey: queryKeys.favorites(customerId ?? ''),
    queryFn: () => api.listFavorites(customerId as string),
    enabled: Boolean(customerId),
    staleTime: 15_000,
  })
}

export function useToggleFavorite(customerId: string | undefined) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: ({ eventId, favorite }: { eventId: string; favorite: boolean }) =>
      favorite ? api.addFavorite(customerId as string, eventId) : api.removeFavorite(customerId as string, eventId),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: queryKeys.favorites(customerId ?? '') })
    },
  })
}

export function useUpdateAccount(userId: string | undefined) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (
      payload: Partial<Pick<Account, 'name' | 'bio' | 'avatar' | 'zone' | 'show_activity'>>,
    ) => api.updateAccount(userId as string, payload),
    onSuccess: (account) => {
      queryClient.invalidateQueries({ queryKey: queryKeys.profile(userId ?? '') })
      queryClient.invalidateQueries({ queryKey: queryKeys.events })
      return account
    },
  })
}

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api } from '../lib/api'
import { queryKeys } from '../lib/queryKeys'

export function useCompanyDashboard(companyId: string | undefined) {
  return useQuery({
    queryKey: queryKeys.dashboard(companyId ?? ''),
    queryFn: () => api.companyDashboard(companyId as string),
    enabled: Boolean(companyId),
    staleTime: 15_000,
  })
}

export function useCompanyBookings(companyId: string | undefined) {
  return useQuery({
    queryKey: queryKeys.companyBookings(companyId ?? ''),
    queryFn: () => api.listCompanyBookings(companyId as string),
    enabled: Boolean(companyId),
    staleTime: 10_000,
  })
}

export function useCompanyFinance(companyId: string | undefined) {
  return useQuery({
    queryKey: queryKeys.finance(companyId ?? ''),
    queryFn: () => api.companyFinance(companyId as string),
    enabled: Boolean(companyId),
    staleTime: 15_000,
  })
}

export function useAddExpense(companyId: string | undefined) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: ({
      eventId,
      description,
      amount,
    }: {
      eventId: string
      description: string
      amount: number
    }) => api.addExpense(companyId as string, eventId, description, amount),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: queryKeys.finance(companyId ?? '') })
      queryClient.invalidateQueries({ queryKey: queryKeys.dashboard(companyId ?? '') })
      queryClient.invalidateQueries({ queryKey: queryKeys.events })
    },
  })
}

export function useMarkAttendance(companyId: string | undefined) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (bookingId: string) => api.markAttendance(companyId as string, bookingId),
    onSuccess: (booking) => {
      queryClient.invalidateQueries({ queryKey: queryKeys.companyBookings(companyId ?? '') })
      queryClient.invalidateQueries({ queryKey: queryKeys.dashboard(companyId ?? '') })
      queryClient.invalidateQueries({ queryKey: queryKeys.finance(companyId ?? '') })
      queryClient.invalidateQueries({ queryKey: queryKeys.events })
      queryClient.invalidateQueries({ queryKey: queryKeys.event(booking.event_id) })
    },
  })
}

export const queryKeys = {
  events: ['events'] as const,
  event: (eventId: string) => ['events', eventId] as const,
  reviews: (eventId: string) => ['events', eventId, 'reviews'] as const,
  clientBookings: (customerId: string) => ['clients', customerId, 'bookings'] as const,
  favorites: (customerId: string) => ['clients', customerId, 'favorites'] as const,
  recommendations: (customerId: string) => ['clients', customerId, 'recommendations'] as const,
  ticket: (bookingId: string) => ['tickets', bookingId] as const,
  dashboard: (companyId: string) => ['companies', companyId, 'dashboard'] as const,
  companyBookings: (companyId: string) => ['companies', companyId, 'bookings'] as const,
  finance: (companyId: string) => ['companies', companyId, 'finance'] as const,
  profile: (userId: string) => ['profiles', userId] as const,
}

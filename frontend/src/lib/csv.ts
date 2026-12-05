import type { Booking } from './types'
import { bookingKindLabels, bookingStatusLabels } from './format'

function cell(value: string | number): string {
  return `"${String(value).replaceAll('"', '""')}"`
}

export function downloadBookingsCsv(bookings: Booking[], eventTitle: string) {
  const rows = [
    [
      'Tiquete',
      'Cliente',
      'Personas',
      'Modalidad',
      'Estado',
      'Total',
      'Creada',
      'Asistencia',
    ],
    ...bookings.map((booking) => [
      booking.ticket_code,
      booking.customer?.name ?? '',
      booking.quantity,
      bookingKindLabels[booking.kind],
      bookingStatusLabels[booking.status],
      booking.total,
      booking.created_at,
      booking.attended_at ?? '',
    ]),
  ]
  const csv = rows.map((row) => row.map(cell).join(',')).join('\n')
  const blob = new Blob([`\ufeff${csv}`], { type: 'text/csv;charset=utf-8' })
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = `reservas-${eventTitle.replace(/[^a-z0-9]+/gi, '-').toLowerCase()}.csv`
  document.body.appendChild(link)
  link.click()
  link.remove()
  URL.revokeObjectURL(url)
}

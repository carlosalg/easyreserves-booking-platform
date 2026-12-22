import type { BookingKind } from './types'

export interface BookingPlan {
  kind: BookingKind
  label: string
  minimum: number
  discount: number
  fixed?: number
  description: string
}

export const bookingPlans: BookingPlan[] = [
  {
    kind: 'INDIVIDUAL',
    label: 'Individual',
    minimum: 1,
    discount: 0,
    description: 'Una persona, sin descuento.',
  },
  {
    kind: 'PAREJA',
    label: 'Pareja',
    minimum: 2,
    discount: 5,
    fixed: 2,
    description: 'Exactamente dos personas, 5 % menos.',
  },
  {
    kind: 'FAMILIAR',
    label: 'Familiar',
    minimum: 3,
    discount: 10,
    description: 'Desde tres personas, 10 % menos.',
  },
  {
    kind: 'ESCOLAR',
    label: 'Escolar',
    minimum: 20,
    discount: 20,
    description: 'Desde veinte personas, 20 % menos.',
  },
]

export function planFor(kind: BookingKind): BookingPlan {
  return bookingPlans.find((plan) => plan.kind === kind) ?? bookingPlans[0]
}

export function quote(price: number, quantity: number, kind: BookingKind) {
  const plan = planFor(kind)
  const base = price * quantity
  const discountAmount = Math.round((base * plan.discount) / 100)
  return {
    base,
    discountPercent: plan.discount,
    discountAmount,
    total: base - discountAmount,
  }
}

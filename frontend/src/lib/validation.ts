export function required(value: string, label: string): string | null {
  return value.trim() ? null : `${label} es obligatorio.`
}

export function validEmail(value: string): string | null {
  if (!value.trim()) return 'El correo es obligatorio.'
  return /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(value.trim())
    ? null
    : 'Escribe un correo válido.'
}

export function minLength(value: string, length: number, label: string): string | null {
  return value.trim().length >= length ? null : `${label} debe tener al menos ${length} caracteres.`
}

export function positiveInteger(value: string, label: string): string | null {
  if (!value.trim()) return `${label} es obligatorio.`
  const parsed = Number(value)
  if (!Number.isSafeInteger(parsed) || parsed <= 0) {
    return `${label} debe ser un número entero mayor que cero.`
  }
  return null
}

export function nonNegativeNumber(value: string, label: string): string | null {
  if (value.trim() === '') return `${label} es obligatorio.`
  const parsed = Number(value)
  if (!Number.isFinite(parsed) || parsed < 0) {
    return `${label} debe ser cero o un valor positivo.`
  }
  return null
}

export function positiveNumber(value: string, label: string): string | null {
  if (value.trim() === '') return `${label} es obligatorio.`
  const parsed = Number(value)
  if (!Number.isFinite(parsed) || parsed <= 0) {
    return `${label} debe ser mayor que cero.`
  }
  return null
}

export function futureDateTime(value: string): string | null {
  if (!value) return 'Selecciona la fecha y la hora.'
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return 'La fecha no es válida.'
  if (date.getTime() <= Date.now()) return 'La fecha y la hora deben ser futuras.'
  return null
}

export function isUrl(value: string): boolean {
  if (!value.trim()) return true
  try {
    const url = new URL(value)
    return url.protocol === 'http:' || url.protocol === 'https:'
  } catch {
    return false
  }
}

export function firstError(errors: Record<string, string | null>): string | null {
  return Object.values(errors).find((value): value is string => Boolean(value)) ?? null
}

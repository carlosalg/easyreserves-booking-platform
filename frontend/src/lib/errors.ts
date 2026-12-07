export interface FieldErrors {
  [field: string]: string
}

export class ApiError extends Error {
  readonly status: number
  readonly fieldErrors: FieldErrors
  readonly correlationId?: string

  constructor(
    status: number,
    message: string,
    fieldErrors: FieldErrors = {},
    correlationId?: string,
  ) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.fieldErrors = fieldErrors
    this.correlationId = correlationId
  }
}

const validationMessages: Record<string, string> = {
  'Field required': 'Este campo es obligatorio.',
  'Input should be a valid string': 'Escribe un valor válido.',
  'Input should be a valid integer': 'Escribe un número entero.',
  'Input should be a valid number': 'Escribe un número válido.',
  'Input should be greater than 0': 'El valor debe ser mayor que cero.',
  'String should have at least 1 character': 'Este campo no puede quedar vacío.',
}

interface FastApiValidationItem {
  loc?: Array<string | number>
  msg?: string
  type?: string
}

function isValidationItem(value: unknown): value is FastApiValidationItem {
  return typeof value === 'object' && value !== null && 'msg' in value
}

export function apiErrorFrom(
  status: number,
  payload: unknown,
  correlationId?: string,
): ApiError {
  if (typeof payload === 'object' && payload !== null && 'detail' in payload) {
    const detail = (payload as { detail: unknown }).detail
    if (typeof detail === 'string') {
      return new ApiError(status, detail, {}, correlationId)
    }
    if (Array.isArray(detail) && detail.every(isValidationItem)) {
      const fieldErrors: FieldErrors = {}
      for (const item of detail) {
        const field = item.loc?.filter((part) => part !== 'body').at(-1)
        const message = item.msg ?? 'Revisa este campo.'
        if (typeof field === 'string') {
          fieldErrors[field] = validationMessages[message] ?? message
        }
      }
      const first = Object.values(fieldErrors)[0]
      return new ApiError(
        status,
        first ?? 'Revisa los datos del formulario.',
        fieldErrors,
        correlationId,
      )
    }
  }
  if (status >= 500) {
    return new ApiError(
      status,
      'El servidor no pudo completar la operación. Inténtalo de nuevo.',
      {},
      correlationId,
    )
  }
  return new ApiError(
    status,
    'No se pudo completar la operación.',
    {},
    correlationId,
  )
}

export function errorMessage(error: unknown): string {
  if (error instanceof ApiError) return error.message
  if (error instanceof Error && error.message) return error.message
  return 'Ocurrió un error inesperado.'
}

export function isNetworkError(error: unknown): boolean {
  return error instanceof ApiError && error.status === 0
}

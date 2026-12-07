import { useRef } from 'react'
import { newIdempotencyKey } from '../lib/idempotency'

interface KeyState {
  scope: string
  key: string
}

/**
 * Conserva una clave por acción lógica. Un reintento con el mismo alcance
 * reutiliza la clave; una acción distinta recibe una clave nueva.
 */
export function useIdempotencyKey() {
  const state = useRef<KeyState | null>(null)

  const keyFor = (scope: string): string => {
    if (!state.current || state.current.scope !== scope) {
      state.current = { scope, key: newIdempotencyKey() }
    }
    return state.current.key
  }

  const reset = (): void => {
    state.current = null
  }

  return { keyFor, reset }
}

/**
 * Genera una clave estable para una acción lógica. El navegador moderno usa
 * `crypto.randomUUID`; el fallback mantiene el formato aceptado por la API.
 */
export function newIdempotencyKey(): string {
  const cryptoApi = globalThis.crypto as
    | (Crypto & { randomUUID?: () => string })
    | undefined
  if (cryptoApi && typeof cryptoApi.randomUUID === 'function') {
    return cryptoApi.randomUUID()
  }
  const suffix = Math.random().toString(36).slice(2, 12)
  return `er-${Date.now().toString(36)}-${suffix}`
}

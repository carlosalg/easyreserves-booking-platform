const LOCAL_TOKEN_KEY = 'easyreserves.auth.local.v1'

export function readLocalToken(): string | null {
  try {
    return window.sessionStorage.getItem(LOCAL_TOKEN_KEY)
  } catch {
    return null
  }
}

export function storeLocalToken(token: string): void {
  try {
    window.sessionStorage.setItem(LOCAL_TOKEN_KEY, token)
  } catch {
    // La sesión sigue en memoria mientras la pestaña esté abierta.
  }
}

export function clearLocalToken(): void {
  try {
    window.sessionStorage.removeItem(LOCAL_TOKEN_KEY)
  } catch {
    // No hay nada que limpiar si el almacenamiento está bloqueado.
  }
}

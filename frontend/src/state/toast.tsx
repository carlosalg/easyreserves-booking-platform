import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
  type ReactNode,
} from 'react'
import { createPortal } from 'react-dom'
import { CheckCircle2, Info, TriangleAlert, X } from 'lucide-react'

type ToastTone = 'success' | 'error' | 'info'

interface ToastItem {
  id: string
  tone: ToastTone
  title: string
  message?: string
}

interface ToastValue {
  push: (tone: ToastTone, title: string, message?: string) => void
}

const ToastContext = createContext<ToastValue | null>(null)

export function ToastProvider({ children }: { children: ReactNode }) {
  const [items, setItems] = useState<ToastItem[]>([])
  const timers = useRef<number[]>([])

  useEffect(() => {
    const activeTimers = timers.current
    return () => {
      activeTimers.forEach((timer) => window.clearTimeout(timer))
    }
  }, [])

  const remove = useCallback((id: string) => {
    setItems((current) => current.filter((item) => item.id !== id))
  }, [])

  const push = useCallback(
    (tone: ToastTone, title: string, message?: string) => {
      const id =
        typeof crypto !== 'undefined' && 'randomUUID' in crypto
          ? crypto.randomUUID()
          : `${Date.now()}-${Math.random()}`
      setItems((current) => [...current.slice(-2), { id, tone, title, message }])
      const timer = window.setTimeout(() => remove(id), 5600)
      timers.current.push(timer)
    },
    [remove],
  )

  const value = useMemo(() => ({ push }), [push])

  return (
    <ToastContext.Provider value={value}>
      {children}
      {createPortal(
        <div className="toast-region" role="status" aria-live="polite" aria-atomic="false">
          {items.map((item) => {
            const Icon =
              item.tone === 'success' ? CheckCircle2 : item.tone === 'error' ? TriangleAlert : Info
            return (
              <div key={item.id} className={`toast toast--${item.tone}`}>
                <Icon aria-hidden="true" size={18} strokeWidth={1.8} />
                <div className="toast__body">
                  <p className="toast__title">{item.title}</p>
                  {item.message ? <p className="toast__message">{item.message}</p> : null}
                </div>
                <button
                  type="button"
                  className="toast__close"
                  onClick={() => remove(item.id)}
                  aria-label="Cerrar notificación"
                >
                  <X aria-hidden="true" size={16} />
                </button>
              </div>
            )
          })}
        </div>,
        document.body,
      )}
    </ToastContext.Provider>
  )
}

export function useToast(): ToastValue {
  const context = useContext(ToastContext)
  if (!context) throw new Error('useToast debe usarse dentro de ToastProvider')
  return context
}

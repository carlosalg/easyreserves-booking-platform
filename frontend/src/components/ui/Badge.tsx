import type { ReactNode } from 'react'
import { cx } from '../../lib/cx'

type BadgeTone = 'ink' | 'cobalt' | 'signal' | 'lime' | 'success' | 'danger' | 'muted' | 'paper'

export function Badge({
  tone = 'muted',
  children,
  className,
}: {
  tone?: BadgeTone | string
  children: ReactNode
  className?: string
}) {
  return <span className={cx('badge', `badge--${tone}`, className)}>{children}</span>
}

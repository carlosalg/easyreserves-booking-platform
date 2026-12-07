import { forwardRef, type TextareaHTMLAttributes } from 'react'
import { cx } from '../../lib/cx'

interface TextareaProps extends TextareaHTMLAttributes<HTMLTextAreaElement> {
  invalid?: boolean
}

export const Textarea = forwardRef<HTMLTextAreaElement, TextareaProps>(function Textarea(
  { className, invalid, ...rest },
  ref,
) {
  return (
    <textarea
      ref={ref}
      className={cx('textarea', invalid && 'input--invalid', className)}
      aria-invalid={invalid || undefined}
      {...rest}
    />
  )
})

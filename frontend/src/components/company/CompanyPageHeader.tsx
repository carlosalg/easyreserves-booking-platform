import type { ReactNode } from 'react'

export function CompanyPageHeader({
  title,
  description,
  actions,
}: {
  title: string
  description?: string
  actions?: ReactNode
}) {
  return (
    <header className="company-heading">
      <div>
        <h1>{title}</h1>
        {description ? <p>{description}</p> : null}
      </div>
      {actions ? <div className="company-heading__actions">{actions}</div> : null}
    </header>
  )
}

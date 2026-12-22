import { cn } from '@/lib/utils'

/** A raised surface: soft shadow, hairline edge, rounded corners. */
export function Card({ className, ...props }) {
  return (
    <div
      className={cn('rounded-xl border bg-card text-card-foreground shadow-card', className)}
      {...props}
    />
  )
}

export function CardHeader({ className, ...props }) {
  return <div className={cn('flex flex-col gap-1 p-5', className)} {...props} />
}

export function CardTitle({ className, ...props }) {
  return <h2 className={cn('text-base font-semibold leading-snug', className)} {...props} />
}

export function CardDescription({ className, ...props }) {
  return <p className={cn('max-w-prose text-sm text-muted-foreground', className)} {...props} />
}

export function CardContent({ className, ...props }) {
  return <div className={cn('px-5 pb-5', className)} {...props} />
}

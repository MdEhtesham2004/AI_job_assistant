import { cn } from '@/lib/utils'

/** Native select styled like the other inputs. */
export function Select({ className, children, ...props }) {
  return (
    <select
      className={cn(
        'flex h-10 w-full rounded-lg border border-input bg-card px-3 py-1 text-sm',
        'focus-visible:border-ring focus-visible:outline-none focus-visible:ring-4 focus-visible:ring-ring/20',
        className,
      )}
      {...props}
    >
      {children}
    </select>
  )
}

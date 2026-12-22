import { BriefcaseBusiness } from 'lucide-react'

import { cn } from '@/lib/utils'

/** The FindMyJobs logo: gradient tile + wordmark. `inverted` for use on the brand gradient. */
export function BrandMark({ className, inverted = false }) {
  return (
    <span className={cn('inline-flex items-center gap-2.5', className)}>
      <span
        className={cn(
          'grid size-8 shrink-0 place-items-center rounded-lg',
          inverted ? 'bg-white/15 ring-1 ring-white/30' : 'bg-brand shadow-card',
        )}
        aria-hidden="true"
      >
        <BriefcaseBusiness className="size-4.5 text-white" />
      </span>
      <span className="text-h3 font-extrabold tracking-tight">
        FindMy<span className={inverted ? 'opacity-80' : 'text-brand'}>Jobs</span>
      </span>
    </span>
  )
}

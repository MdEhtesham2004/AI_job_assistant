import { ChevronDown } from 'lucide-react'
import { useRef, useState } from 'react'

import { useDismiss } from '@/lib/useDismiss'
import { cn } from '@/lib/utils'

import { NO_SEARCH } from '../api'

const SHOWN = 5

function GroupButton({ label, count, active, onClick, className }) {
  return (
    <button
      type="button"
      aria-pressed={active}
      title={label}
      onClick={onClick}
      className={cn(
        'inline-flex h-8 max-w-64 items-center gap-1.5 rounded-full border px-3 text-sm font-medium',
        active ? 'border-primary bg-primary text-primary-foreground' : 'bg-card hover:bg-accent',
        className,
      )}
    >
      <span className="truncate">{label}</span>{' '}
      <span className={cn('text-xs', !active && 'text-muted-foreground')}>{count}</span>
    </button>
  )
}

/** One button per search keyword; the biggest groups first, the rest under "More searches". */
export function KeywordGroups({ data, value, onChange }) {
  const [open, setOpen] = useState(false)
  const menuRef = useRef(null)
  useDismiss(open, menuRef, () => setOpen(false))
  if (!data || (data.groups.length === 0 && !value)) return null

  const isActive = (group) => group.keyword.toLowerCase() === value.trim().toLowerCase()
  const groups = [...data.groups]
  // A chosen group that the tab or the filters emptied stays visible, so it can be left.
  if (value && value !== NO_SEARCH && !groups.some(isActive)) {
    groups.push({ keyword: value, count: 0 })
  }
  const shown = groups.filter((group, index) => index < SHOWN || isActive(group))
  const rest = groups.filter((group) => !shown.includes(group))
  const choose = (keyword) => {
    setOpen(false)
    onChange(keyword)
  }
  const button = (group, className) => (
    <GroupButton
      key={group.keyword}
      label={group.keyword}
      count={group.count}
      active={isActive(group)}
      onClick={() => choose(group.keyword)}
      className={className}
    />
  )

  return (
    <div role="group" aria-label="Jobs by search" className="mb-4 flex flex-wrap gap-2">
      <GroupButton
        label="All searches"
        count={data.total}
        active={!value}
        onClick={() => choose('')}
      />
      {shown.map((group) => button(group))}
      {(data.other > 0 || value === NO_SEARCH) && (
        <GroupButton
          label="Other"
          count={data.other}
          active={value === NO_SEARCH}
          onClick={() => choose(NO_SEARCH)}
        />
      )}
      {rest.length > 0 && (
        <div className="relative" ref={menuRef}>
          <button
            type="button"
            aria-expanded={open}
            aria-haspopup="true"
            onClick={() => setOpen((old) => !old)}
            className="inline-flex h-8 items-center gap-1 rounded-full border bg-card px-3 text-sm font-medium hover:bg-accent"
          >
            More searches ({rest.length})
            <ChevronDown className="size-4" aria-hidden="true" />
          </button>
          {open && (
            <div className="absolute left-0 z-20 mt-1 flex max-h-72 w-64 flex-col overflow-y-auto rounded-md border bg-card p-1 shadow-overlay">
              {rest.map((group) =>
                button(group, 'w-full shrink-0 justify-between rounded-md border-transparent'),
              )}
            </div>
          )}
        </div>
      )}
    </div>
  )
}

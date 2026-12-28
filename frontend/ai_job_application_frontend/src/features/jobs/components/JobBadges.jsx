import { Badge } from '@/components/ui/badge'

import { QUALITY_LABELS, STATE_LABELS } from '../api'

// Phase 21: green is kept for match scores; a full description is the normal case.
const QUALITY_VARIANT = { complete: 'outline', partial: 'warning', missing: 'destructive' }
const STATE_VARIANT = {
  new: 'default',
  saved: 'default',
  analyzed: 'default',
  skipped: 'outline',
  archived: 'outline',
}

export function QualityBadge({ quality }) {
  return <Badge variant={QUALITY_VARIANT[quality]}>{QUALITY_LABELS[quality] ?? quality}</Badge>
}

export function JobStateBadge({ state }) {
  if (!state) return null
  return <Badge variant={STATE_VARIANT[state]}>{STATE_LABELS[state] ?? state}</Badge>
}

export function ExpiredBadge({ expired }) {
  if (!expired) return null
  return (
    <Badge variant="outline" title="No search has returned this job for 30 days; it may be closed">
      Expired
    </Badge>
  )
}

// The application went out; later steps (interview, offer…) still mean "applied" in a list.
const WENT_OUT = ['applied', 'responded', 'interview', 'no_response', 'offer', 'rejected']

/** Applied / Not sent, so the list shows which jobs are still left to apply to. */
export function ApplicationTag({ status }) {
  if (!status || status === 'withdrawn') return null
  return WENT_OUT.includes(status) ? (
    <Badge variant="success">Applied</Badge>
  ) : (
    <Badge variant="outline" title="An application is prepared but has not gone out yet">
      Not sent
    </Badge>
  )
}

const RUN_STATUS = {
  queued: { variant: 'outline', label: 'Queued' },
  running: { variant: 'warning', label: 'Searching…' },
  succeeded: { variant: 'success', label: 'Done' },
  failed: { variant: 'destructive', label: 'Failed' },
}

export function RunStatusBadge({ status }) {
  const style = RUN_STATUS[status] ?? RUN_STATUS.queued
  return <Badge variant={style.variant}>{style.label}</Badge>
}

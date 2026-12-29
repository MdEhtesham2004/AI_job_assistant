import { Bookmark, BookmarkCheck, ExternalLink, EyeOff, RotateCcw } from 'lucide-react'
import { Link } from 'react-router'
import { toast } from 'sonner'

import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { useHideCompany } from '@/features/account/hooks'
import { scoreTone } from '@/features/resumes/score'
import { formatRelative } from '@/lib/format'
import { cn } from '@/lib/utils'

import { DECISION_LABELS, yearsAsked } from '../api'
import { useSetJobState } from '../hooks'
import { ApplicationTag, ExpiredBadge, JobStateBadge, QualityBadge } from './JobBadges'
import { MatchScoreAction } from './MatchScore'

const TONE_TEXT = {
  success: 'text-success',
  warning: 'text-warning',
  destructive: 'text-destructive',
}

const TONE_TILE = {
  success: 'bg-success/10 text-success ring-success/20',
  warning: 'bg-warning/10 text-warning ring-warning/20',
  destructive: 'bg-destructive/10 text-destructive ring-destructive/20',
}

/** The score is the first thing you read in a row: a tinted tile in its own column. */
function ScoreCell({ job }) {
  const scored = job.match_score !== null && job.match_score !== undefined
  const fresh = scored && !job.score_stale
  return (
    <div className="text-center" aria-hidden={!scored}>
      <span
        className={cn(
          'tabular grid size-14 place-items-center rounded-xl text-h3 font-extrabold ring-1 ring-inset',
          fresh
            ? TONE_TILE[scoreTone(job.match_score)]
            : 'bg-muted text-muted-foreground ring-border',
        )}
      >
        {scored ? job.match_score : '–'}
      </span>
      <span className="mt-1 block text-caption text-muted-foreground">
        {fresh ? 'match' : scored ? 'older resume' : 'no score'}
      </span>
    </div>
  )
}

/** One job in a list: score, title, company, place, freshness, state and quick actions. */
export function JobRow({ job, label, selected, onSelect }) {
  const setState = useSetJobState()
  const change = (state) => setState.mutate({ id: job.id, state })
  const hideCompany = useHideCompany()
  const hide = () =>
    setState.mutate(
      { id: job.id, state: 'skipped' },
      {
        onSuccess: () =>
          toast.success('Job hidden.', {
            action: {
              label: `Hide all from ${job.company}`,
              onClick: () => hideCompany.mutate({ company: job.company, hidden: true }),
            },
          }),
      },
    )
  const years = yearsAsked(job)
  const hidden = job.state === 'skipped' || job.state === 'archived'
  const fresh = job.match_score !== null && job.match_score !== undefined && !job.score_stale

  return (
    <li
      className={cn(
        'grid gap-x-4 gap-y-2 px-5 py-4 transition-colors hover:bg-muted/40 sm:items-center',
        onSelect
          ? 'grid-cols-[auto_3.75rem_minmax(0,1fr)] sm:grid-cols-[auto_3.75rem_minmax(0,1fr)_auto]'
          : 'grid-cols-[3.75rem_minmax(0,1fr)] sm:grid-cols-[3.75rem_minmax(0,1fr)_auto]',
        selected && 'bg-primary/5',
      )}
    >
      {onSelect && (
        <input
          type="checkbox"
          className="size-4 accent-primary"
          checked={Boolean(selected)}
          onChange={(e) => onSelect(e.target.checked)}
          aria-label={`Select ${job.title}`}
        />
      )}
      <ScoreCell job={job} />
      <div className="min-w-0">
        <Link
          to={`/jobs/${job.id}`}
          className="text-base font-semibold leading-snug hover:text-primary hover:underline"
        >
          {job.title}
        </Link>
        <p className="truncate text-sm text-muted-foreground">
          {job.company}
          {job.location ? ` · ${job.location}` : ''}
          {job.is_remote ? ' · Remote' : ''}
          {years ? ` · ${years}` : ''}
          {job.posted_at ? ` · posted ${formatRelative(job.posted_at)}` : ''}
        </p>
        <div className="mt-1.5 flex flex-wrap items-center gap-1.5">
          {fresh && job.decision && (
            <span className={cn('text-xs font-semibold', TONE_TEXT[scoreTone(job.match_score)])}>
              {DECISION_LABELS[job.decision]}
            </span>
          )}
          {label}
          <ApplicationTag status={job.application_status} />
          {/* Only what's worth noticing: the score shows "Analyzed", the tab shows "New". */}
          {!['new', 'analyzed'].includes(job.state) && <JobStateBadge state={job.state} />}
          {job.source === 'company_board' && (
            <Badge variant="outline" title="From the company's own job board">
              Company site
            </Badge>
          )}
          <ExpiredBadge expired={job.expired} />
          {job.description_quality !== 'complete' && (
            <QualityBadge quality={job.description_quality} />
          )}
          {!fresh && <MatchScoreAction job={job} hideBadge />}
        </div>
      </div>
      <div
        className={cn(
          'flex shrink-0 items-center gap-1 sm:col-start-auto',
          onSelect ? 'col-start-3' : 'col-start-2',
        )}
      >
        {job.apply_url && (
          <a
            href={job.apply_url}
            target="_blank"
            rel="noreferrer"
            className="inline-flex h-9 items-center gap-1 rounded-lg px-2.5 text-sm font-semibold text-primary hover:bg-accent [&_svg]:size-4"
            aria-label={`Apply for ${job.title} (opens a new tab)`}
          >
            <ExternalLink aria-hidden="true" />
            Apply
          </a>
        )}
        {hidden ? (
          <Button
            variant="ghost"
            size="sm"
            disabled={setState.isPending}
            onClick={() => change('new')}
            aria-label={`Restore ${job.title}`}
          >
            <RotateCcw />
            Restore
          </Button>
        ) : (
          <>
            <Button
              variant="ghost"
              size="sm"
              disabled={setState.isPending}
              onClick={() => change(job.state === 'saved' ? 'new' : 'saved')}
              aria-label={job.state === 'saved' ? `Unsave ${job.title}` : `Save ${job.title}`}
            >
              {job.state === 'saved' ? <BookmarkCheck /> : <Bookmark />}
            </Button>
            <Button
              variant="ghost"
              size="sm"
              disabled={setState.isPending}
              onClick={hide}
              aria-label={`Hide ${job.title}`}
            >
              <EyeOff />
            </Button>
          </>
        )}
      </div>
    </li>
  )
}

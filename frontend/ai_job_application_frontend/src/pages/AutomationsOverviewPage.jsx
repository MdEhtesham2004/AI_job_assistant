import { Link } from 'react-router'

import { PageHeader } from '@/components/common/PageHeader'
import { Card, CardContent } from '@/components/ui/card'
import { useDigest } from '@/features/hunt/api'
import { useSavedSearches } from '@/features/jobs/hooks'
import { useAutomation } from '@/features/outreach/hooks'
import { formatDateTime, formatRelative } from '@/lib/format'

function findStatus(searches) {
  if (!searches) return 'Loading…'
  const active = searches.filter((s) => s.kind === 'jobs' && s.is_active && !s.paused_reason)
  if (active.length === 0) return 'No search is running yet.'
  const next = active
    .map((s) => s.next_run_at)
    .filter(Boolean)
    .sort()[0]
  return `${active.length} search${active.length === 1 ? '' : 'es'} running${next ? ` · next ${formatRelative(next)}` : ''}.`
}

function prepareStatus(status) {
  if (!status) return 'Loading…'
  const when = status.scheduled
    ? `Runs every day at ${String(status.hour).padStart(2, '0')}:00`
    : 'Runs when you click'
  const last = status.last_run?.finished_at
  return `${when} · ${status.saved_ready} job${status.saved_ready === 1 ? '' : 's'} ready${last ? ` · last run ${formatDateTime(last)}` : ''}.`
}

function digestStatus(state) {
  if (!state) return 'Loading…'
  const d = state.digest
  if (!d) return 'Arrives every morning once you have new jobs.'
  if (!d.is_today) return `Last digest: ${d.digest_date}.`
  return `Today: ${d.jobs.length} best match${d.jobs.length === 1 ? '' : 'es'} from ${d.new_jobs} new job${d.new_jobs === 1 ? '' : 's'}.`
}

/** Phase 24: the three automations as one flow (find → prepare → review), with where results go. */
export default function AutomationsOverviewPage() {
  const searches = useSavedSearches().data
  const status = useAutomation().data
  const digest = useDigest().data

  const steps = [
    {
      title: 'Find jobs automatically',
      text: 'Your saved searches run on a schedule and add new jobs.',
      status: findStatus(searches),
      manage: '/automations/searches',
      results: { to: '/jobs', label: 'See them in My jobs' },
    },
    {
      title: 'Prepare applications',
      text: 'Scores jobs with an approved contact, prepares the resume and cover letter, and drafts the email.',
      status: prepareStatus(status),
      manage: '/automations/pipeline',
      results: { to: '/outbox', label: 'Drafts wait in the Outbox' },
    },
    {
      title: 'Daily best matches',
      text: 'Every morning, your best new matches on Home and by email.',
      status: digestStatus(digest),
      manage: '/automations/digest',
      results: { to: '/', label: 'See them on Home' },
    },
  ]

  return (
    <>
      <PageHeader
        title="Automations"
        description="What runs by itself, and where to find what it made. Nothing is sent without your approval."
      />
      <ol className="grid gap-4 md:grid-cols-3" aria-label="Automations">
        {steps.map((step, index) => (
          <li key={step.title}>
            <Card className="h-full">
              <CardContent className="flex h-full flex-col gap-2 py-5 text-sm">
                <p className="text-xs font-semibold text-muted-foreground">Step {index + 1}</p>
                <h2 className="text-base font-semibold">{step.title}</h2>
                <p className="text-muted-foreground">{step.text}</p>
                <p className="font-medium">{step.status}</p>
                <div className="mt-auto flex flex-wrap gap-x-4 gap-y-1 pt-2">
                  <Link
                    to={step.manage}
                    aria-label={`Manage ${step.title}`}
                    className="font-medium text-primary hover:underline"
                  >
                    Manage
                  </Link>
                  <Link to={step.results.to} className="text-primary hover:underline">
                    {step.results.label} →
                  </Link>
                </div>
              </CardContent>
            </Card>
          </li>
        ))}
      </ol>
    </>
  )
}

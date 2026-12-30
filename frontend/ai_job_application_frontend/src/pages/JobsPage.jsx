import {
  Bookmark,
  ChevronDown,
  Download,
  EyeOff,
  FileUp,
  Gauge,
  RotateCcw,
  SlidersHorizontal,
} from 'lucide-react'
import { useRef, useState } from 'react'
import { Link, useSearchParams } from 'react-router'

import { PageHeader } from '@/components/common/PageHeader'
import { Button } from '@/components/ui/button'
import { Card, CardContent } from '@/components/ui/card'
import { Dialog } from '@/components/ui/dialog'
import { Input } from '@/components/ui/input'
import { Select } from '@/components/ui/select'
import { COST_PER_SCORE_USD, viewFilters } from '@/features/jobs/api'
import { AddJobDialog } from '@/features/jobs/components/AddJobDialog'
import { KeywordGroups } from '@/features/jobs/components/KeywordGroups'
import { ScoringBar } from '@/features/jobs/components/ScoringBar'
import { JobRow } from '@/features/jobs/components/JobRow'
import {
  useAnalysisSummary,
  useAnalyzeBatch,
  useExportJobs,
  useJobCounts,
  useJobKeywords,
  useJobs,
  useSetJobsState,
} from '@/features/jobs/hooks'
import { useDismiss } from '@/lib/useDismiss'
import { cn } from '@/lib/utils'

const PAGE_SIZE = 20
// "Hidden" asks for skipped jobs; the API adds archived ones to that list.
const TABS = [
  { state: '', label: 'All', count: (c) => c.new + c.saved + c.analyzed },
  { state: 'saved', label: 'Saved', count: (c) => c.saved },
  { state: 'skipped', label: 'Hidden', count: (c) => c.skipped + c.archived },
]
// Links from before Phase 22 (?state=new, ?state=archived) open the matching tab.
const OLD_TABS = { new: '', archived: 'skipped' }
const POSTED = [
  { value: '', label: 'Any date' },
  { value: '1', label: 'Last 24 hours' },
  { value: '3', label: 'Last 3 days' },
  { value: '7', label: 'Last 7 days' },
  { value: '30', label: 'Last 30 days' },
]
const SOURCES = [
  { value: '', label: 'All sources' },
  { value: 'jsearch', label: 'JSearch' },
  { value: 'company_board', label: 'Company sites' },
  { value: 'manual', label: 'Added by me' },
  { value: 'legacy_sheet', label: 'Imported' },
]
const SORTS = [
  { value: 'posted', label: 'Newest posting' },
  { value: 'found', label: 'Recently found' },
  { value: 'company', label: 'Company A–Z' },
  { value: 'score', label: 'Best match' },
]
const MIN_SCORES = [
  { value: '', label: 'Any score' },
  { value: '50', label: 'Score ≥ 50' },
  { value: '65', label: 'Score ≥ 65' },
  { value: '85', label: 'Score ≥ 85' },
]

// Jobs whose description does not say stay in the list.
const MAX_YEARS = [
  { value: '', label: 'Any experience' },
  ...[1, 2, 3, 5, 8, 10].map((n) => ({
    value: String(n),
    label: `Asks ≤ ${n} yr${n > 1 ? 's' : ''}`,
  })),
]

const cost = (n) => `≈ $${Math.max(0.01, n * COST_PER_SCORE_USD).toFixed(2)}`

export default function JobsPage() {
  const [params, setParams] = useSearchParams()
  const filters = {
    state: OLD_TABS[params.get('state')] ?? params.get('state') ?? '',
    q: params.get('q') ?? '',
    location: params.get('location') ?? '',
    source: params.get('source') ?? '',
    posted_within_days: params.get('posted') ?? '',
    remote_only: params.get('remote') === '1',
    min_score: params.get('min') ?? '',
    max_years: params.get('years') ?? '',
    keyword: params.get('keyword') ?? '',
    sort: params.get('sort') ?? 'posted',
    page: Math.max(1, Number.parseInt(params.get('page') ?? '', 10) || 1),
    page_size: PAGE_SIZE,
  }
  const jobs = useJobs(filters)
  const view = viewFilters(filters)
  // The numbers do not depend on the chosen group or the order.
  const keywords = useJobKeywords({ ...view, keyword: '', sort: '' }).data
  const exporter = useExportJobs()
  const [moreOpen, setMoreOpen] = useState(false)
  const moreRef = useRef(null)
  useDismiss(moreOpen, moreRef, () => setMoreOpen(false))
  const activeFilters = [
    filters.location,
    filters.posted_within_days,
    filters.source,
    filters.min_score,
    filters.max_years,
    filters.remote_only,
  ].filter(Boolean).length
  const [filtersOpen, setFiltersOpen] = useState(activeFilters > 0)
  const [exportPrompt, setExportPrompt] = useState(null)
  const exportAfterScoring = useRef(null)
  const summary = useAnalysisSummary(view)
  const batch = useAnalyzeBatch({
    onDone: () => {
      if (exportAfterScoring.current) exporter.mutate(exportAfterScoring.current)
      exportAfterScoring.current = null
    },
    // Scoring did not finish: forget the export, or a later "Score all" would download it.
    onStop: () => {
      exportAfterScoring.current = null
    },
  })
  const unscored = summary.data?.to_score ?? 0
  const onExport = (withDescriptions) => {
    setMoreOpen(false)
    const body = { ...view, include_description: withDescriptions }
    // Saved jobs: offer to score the unscored ones first (admin request; never automatic).
    if (filters.state === 'saved' && unscored > 0) setExportPrompt({ count: unscored, body })
    else exporter.mutate(body)
  }
  const counts = useJobCounts().data
  const data = jobs.data
  const [selected, setSelected] = useState(() => new Set())
  const setJobsState = useSetJobsState()
  // Only what is on screen counts, so a tick on another page or tab is never acted on.
  const picked = data?.items.filter((job) => selected.has(job.id)) ?? []
  const allPicked = Boolean(data?.items.length) && picked.length === data.items.length
  const pick = (id, on) =>
    setSelected((old) => {
      const next = new Set(old)
      if (on) next.add(id)
      else next.delete(id)
      return next
    })
  const bulk = (state) =>
    setJobsState.mutate(
      { ids: picked.map((job) => job.id), state },
      { onSettled: () => setSelected(new Set()) },
    )
  const totalPages = data ? Math.max(1, Math.ceil(data.total / PAGE_SIZE)) : 1

  /** Change URL params; any filter change goes back to page 1. */
  const update = (changes) => {
    const next = new URLSearchParams(params)
    for (const [key, value] of Object.entries(changes)) {
      if (value === '' || value === null || value === false) next.delete(key)
      else next.set(key, String(value))
    }
    if (!('page' in changes)) next.delete('page')
    setParams(next)
  }

  const onSearch = (event) => {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    // The location box only exists while the Filters panel is open.
    const location = form.get('location')?.trim() ?? filters.location
    update({ q: form.get('q').trim(), location })
  }

  return (
    <>
      <PageHeader
        title="Jobs"
        description="Every job your searches found. Save the interesting ones, hide the rest."
        actions={
          <>
            <div className="relative" ref={moreRef}>
              <Button
                variant="outline"
                aria-expanded={moreOpen}
                aria-haspopup="true"
                onClick={() => setMoreOpen((open) => !open)}
              >
                More
                <ChevronDown />
              </Button>
              {moreOpen && (
                <div className="absolute right-0 z-20 mt-1 flex w-56 flex-col rounded-md border bg-card p-1 shadow-overlay [&>*]:justify-start">
                  <Button
                    variant="ghost"
                    size="sm"
                    disabled={exporter.isPending}
                    onClick={() => onExport(false)}
                  >
                    <Download />
                    Export CSV
                  </Button>
                  <Button
                    variant="ghost"
                    size="sm"
                    disabled={exporter.isPending}
                    onClick={() => onExport(true)}
                  >
                    <Download />
                    Export CSV with descriptions
                  </Button>
                  <Link
                    to="/jobs/import"
                    className="inline-flex h-8 items-center gap-2 rounded-md px-3 text-sm font-medium hover:bg-accent [&_svg]:size-4"
                  >
                    <FileUp aria-hidden="true" />
                    Import CSV
                  </Link>
                </div>
              )}
            </div>
            <AddJobDialog />
          </>
        }
      />

      <div className="mb-4 flex flex-wrap gap-1 border-b" role="tablist">
        {TABS.map((tab) => (
          <button
            key={tab.label}
            type="button"
            role="tab"
            aria-selected={filters.state === tab.state}
            aria-controls="jobs-list"
            onClick={() => update({ state: tab.state })}
            className={cn(
              '-mb-px border-b-2 px-3 py-2 text-sm font-medium',
              filters.state === tab.state
                ? 'border-primary text-primary'
                : 'border-transparent text-muted-foreground hover:text-foreground',
            )}
          >
            {tab.label}
            {counts && <span className="ml-1.5 text-xs">{tab.count(counts)}</span>}
          </button>
        ))}
      </div>

      <KeywordGroups
        data={keywords}
        value={filters.keyword}
        onChange={(keyword) => update({ keyword })}
      />

      <form onSubmit={onSearch} className="mb-4" key={`${filters.q}|${filters.location}`}>
        <div className="flex flex-wrap gap-2">
          <Input
            name="q"
            defaultValue={filters.q}
            placeholder="Search title or company, then press Enter"
            aria-label="Title or company"
            className="min-w-48 flex-1"
          />
          <Select
            aria-label="Sort"
            className="w-auto"
            value={filters.sort}
            onChange={(e) => update({ sort: e.target.value === 'posted' ? '' : e.target.value })}
          >
            {SORTS.map((option) => (
              <option key={option.value} value={option.value}>
                {option.label}
              </option>
            ))}
          </Select>
          <Button
            type="button"
            variant="outline"
            className={cn(activeFilters && 'border-primary text-primary')}
            aria-expanded={filtersOpen}
            onClick={() => setFiltersOpen((open) => !open)}
          >
            <SlidersHorizontal />
            Filters{activeFilters ? ` · ${activeFilters}` : ''}
          </Button>
          {/* Enter in either text box searches. */}
          <button type="submit" className="sr-only" tabIndex={-1}>
            Search
          </button>
        </div>
        {filtersOpen && (
          <div className="mt-2 grid gap-2 rounded-lg border p-3 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-[1.5fr_1fr_1fr_1fr_1fr_auto]">
            <Input
              name="location"
              defaultValue={filters.location}
              placeholder="Location, then press Enter"
              aria-label="Location"
            />
            <Select
              aria-label="Posted"
              value={filters.posted_within_days}
              onChange={(e) => update({ posted: e.target.value })}
            >
              {POSTED.map((option) => (
                <option key={option.value} value={option.value}>
                  {option.label}
                </option>
              ))}
            </Select>
            <Select
              aria-label="Source"
              value={filters.source}
              onChange={(e) => update({ source: e.target.value })}
            >
              {SOURCES.map((option) => (
                <option key={option.value} value={option.value}>
                  {option.label}
                </option>
              ))}
            </Select>
            <Select
              aria-label="Minimum score"
              value={filters.min_score}
              onChange={(e) => update({ min: e.target.value })}
            >
              {MIN_SCORES.map((option) => (
                <option key={option.value} value={option.value}>
                  {option.label}
                </option>
              ))}
            </Select>
            <Select
              aria-label="Experience asked"
              title="Jobs that do not say how many years they need stay in the list"
              value={filters.max_years}
              onChange={(e) => update({ years: e.target.value })}
            >
              {MAX_YEARS.map((option) => (
                <option key={option.value} value={option.value}>
                  {option.label}
                </option>
              ))}
            </Select>
            <label className="flex items-center gap-2 text-sm">
              <input
                type="checkbox"
                className="size-4 accent-primary"
                checked={filters.remote_only}
                onChange={(e) => update({ remote: e.target.checked ? '1' : '' })}
              />
              Remote only
            </label>
          </div>
        )}
      </form>

      {/* Hidden jobs were put away: never offer to spend AI on them. */}
      {filters.state !== 'skipped' && (
        <ScoringBar
          summary={summary}
          batch={batch}
          saved={filters.state === 'saved'}
          onScore={() => batch.start(view)}
        />
      )}

      {data?.items.length > 0 && (
        <div className="mb-2 flex min-h-9 flex-wrap items-center gap-2 px-1 text-sm">
          <label className="flex items-center gap-2">
            <input
              type="checkbox"
              className="size-4 accent-primary"
              checked={allPicked}
              onChange={(e) =>
                setSelected(new Set(e.target.checked ? data.items.map((job) => job.id) : []))
              }
            />
            Select all on this page
          </label>
          {picked.length > 0 && (
            <>
              <span className="text-muted-foreground">· {picked.length} selected</span>
              {filters.state === 'skipped' ? (
                <Button
                  size="sm"
                  variant="outline"
                  disabled={setJobsState.isPending}
                  onClick={() => bulk('new')}
                >
                  <RotateCcw />
                  Restore
                </Button>
              ) : (
                <>
                  <Button
                    size="sm"
                    variant="outline"
                    disabled={setJobsState.isPending}
                    onClick={() => bulk('saved')}
                  >
                    <Bookmark />
                    Save
                  </Button>
                  <Button
                    size="sm"
                    variant="outline"
                    disabled={setJobsState.isPending}
                    onClick={() => bulk('skipped')}
                  >
                    <EyeOff />
                    Hide
                  </Button>
                </>
              )}
              <Button size="sm" variant="ghost" onClick={() => setSelected(new Set())}>
                Clear
              </Button>
            </>
          )}
        </div>
      )}

      <Card id="jobs-list" role="tabpanel" aria-label="Jobs">
        <CardContent className="p-0">
          <ul className={cn('divide-y', jobs.isPlaceholderData && 'opacity-60')}>
            {jobs.isPending && (
              <li className="px-5 py-8 text-center text-muted-foreground">Loading…</li>
            )}
            {jobs.isError && (
              <li className="px-5 py-8 text-center text-destructive">{jobs.error.message}</li>
            )}
            {data?.items.length === 0 && (
              <li className="px-5 py-8 text-center text-muted-foreground">
                No jobs here.{' '}
                <Link to="/jobs/search" className="text-primary hover:underline">
                  Run a search
                </Link>{' '}
                or change the filters.
              </li>
            )}
            {data?.items.map((job) => (
              <JobRow
                key={job.id}
                job={job}
                selected={selected.has(job.id)}
                onSelect={(on) => pick(job.id, on)}
              />
            ))}
          </ul>
        </CardContent>
      </Card>

      {data && data.total > PAGE_SIZE && (
        <div className="mt-4 flex items-center justify-end gap-2 text-sm">
          <span className="text-muted-foreground">
            Page {filters.page} of {totalPages} · {data.total} jobs
          </span>
          <Button
            variant="outline"
            size="sm"
            disabled={filters.page <= 1}
            onClick={() => update({ page: filters.page - 1 })}
          >
            Previous
          </Button>
          <Button
            variant="outline"
            size="sm"
            disabled={filters.page >= totalPages}
            onClick={() => update({ page: filters.page + 1 })}
          >
            Next
          </Button>
        </div>
      )}

      <Dialog
        open={Boolean(exportPrompt)}
        onClose={() => setExportPrompt(null)}
        title="Score your saved jobs first?"
        description={`${exportPrompt?.count} saved job${exportPrompt?.count === 1 ? ' has' : 's have'} no match score yet. Scoring adds the score columns to the export (${cost(exportPrompt?.count ?? 0)} of AI usage).`}
      >
        <div className="flex flex-wrap justify-end gap-2">
          <Button variant="outline" onClick={() => setExportPrompt(null)}>
            Cancel
          </Button>
          <Button
            variant="outline"
            onClick={() => {
              setExportPrompt(null)
              exporter.mutate(exportPrompt.body)
            }}
          >
            Export without scores
          </Button>
          <Button
            onClick={() => {
              setExportPrompt(null)
              exportAfterScoring.current = exportPrompt.body
              batch.start(view)
            }}
          >
            <Gauge />
            Score, then export
          </Button>
        </div>
      </Dialog>
    </>
  )
}

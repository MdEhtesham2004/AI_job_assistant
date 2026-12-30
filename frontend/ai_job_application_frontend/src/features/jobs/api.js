import { api } from '@/api/client'

/** Drop empty values so the URL only carries active filters. */
export function toQuery(params) {
  const search = new URLSearchParams()
  for (const [key, value] of Object.entries(params)) {
    if (value === undefined || value === null || value === '' || value === false) continue
    search.set(key, String(value))
  }
  return search.toString()
}

export const jobsApi = {
  search: (body) => api.post('/jobs/search', body),
  searches: () => api.get('/jobs/searches'),
  searchRun: (id) => api.get(`/jobs/searches/${id}`),
  loadMore: (id) => api.post(`/jobs/searches/${id}/more`),
  exportCsv: (filters) => api.download(`/jobs/export.csv?${toQuery(filters)}`, 'jobs.csv'),
  suggestedRoles: () => api.get('/jobs/suggested-roles'),
  counts: () => api.get('/jobs/counts'),
  keywords: (filters) => api.get(`/jobs/keywords?${toQuery(filters)}`),
  list: (filters) => api.get(`/jobs?${toQuery(filters)}`),
  get: (id) => api.get(`/jobs/${id}`),
  update: (id, changes) => api.patch(`/jobs/${id}`, changes),
  fetchDescription: (id) => api.post(`/jobs/${id}/fetch-description`),
  // Phase 9 — match scores, only when asked
  analyze: (id, force = false) => api.post(`/jobs/${id}/analyze`, force ? { force } : undefined),
  analysisSummary: (filters) => api.get(`/jobs/analysis-summary?${toQuery(filters)}`),
  analyzeBatch: (filters) => api.post(`/jobs/analyze-batch?${toQuery(filters)}`),
  scanText: (body) => api.post('/jobs/scan-text', body),
  // Phase 10 — tailored resume and cover letter
  documents: (id) => api.get(`/jobs/${id}/documents`),
  tailor: (id) => api.post(`/jobs/${id}/tailored-resume`),
  coverLetter: (id, contactName) =>
    api.post(`/jobs/${id}/cover-letter`, { contact_name: contactName || null }),
  editTailored: (versionId, parsed) => api.put(`/resumes/versions/${versionId}/content`, parsed),
  editCoverLetter: (letterId, changes) => api.patch(`/cover-letters/${letterId}`, changes),
}

/** The `keyword` filter for jobs no search found (added, imported, LinkedIn). */
export const NO_SEARCH = '-'

export const DECISION_LABELS = {
  use_master: 'Apply with your resume',
  tailor: 'Tailor first',
  skip: 'Weak match',
}

/** Rough AI cost per scored job, shown before batch scoring (live: ≈ $0.001). */
export const COST_PER_SCORE_USD = 0.001

/** Filters for "the current view" — the list's filters without paging. */
export function viewFilters(filters) {
  // eslint-disable-next-line no-unused-vars -- paging is not part of the view
  const { page, page_size, ...view } = filters
  return view
}

export const savedSearchesApi = {
  list: () => api.get('/saved-searches'),
  create: (body) => api.post('/saved-searches', body),
  update: (id, changes) => api.patch(`/saved-searches/${id}`, changes),
  remove: (id) => api.delete(`/saved-searches/${id}`),
  run: (id) => api.post(`/saved-searches/${id}/run`),
}

export const PAGE_OPTIONS = [
  { value: 1, label: '~10 jobs (1 request)' },
  { value: 2, label: '~20 jobs (2 requests)' },
  { value: 3, label: '~30 jobs (3 requests)' },
]

export const DATE_POSTED_OPTIONS = [
  { value: 'today', label: 'Today' },
  { value: '3days', label: 'Last 3 days' },
  { value: 'week', label: 'Last week' },
  { value: 'month', label: 'Last month' },
  { value: 'all', label: 'Any time' },
]

export const STATE_LABELS = {
  new: 'New',
  saved: 'Saved',
  analyzed: 'Analyzed',
  skipped: 'Hidden',
  archived: 'Hidden',
}

export const QUALITY_LABELS = {
  complete: 'Full description',
  partial: 'Partial description',
  missing: 'No description',
}

/** "Asks 3–5 yrs", from the job description; null when it does not say. */
export function yearsAsked({ years_min: min, years_max: max }) {
  if (min === null || min === undefined) return null
  if (max === null || max === undefined) return `Asks ${min}+ yrs`
  return `Asks ${min === max ? min : `${min}–${max}`} yrs`
}

/** Schedules offered in the UI; anything else is shown as its cron text. */
export const SCHEDULE_PRESETS = [
  { cron: '0 8 * * *', label: 'Every day at 08:00' },
  { cron: '0 9 * * *', label: 'Every day at 09:00' },
  { cron: '0 8,18 * * *', label: 'Twice a day (08:00 and 18:00)' },
  { cron: '0 9 * * 1-5', label: 'Weekdays at 09:00' },
  { cron: '0 9 * * 1', label: 'Every Monday at 09:00' },
]

// Custom schedule builder (Phase 23): friendly choices <-> the cron text the API stores.
export const WEEKDAYS = [
  { value: '1', label: 'Mon' },
  { value: '2', label: 'Tue' },
  { value: '3', label: 'Wed' },
  { value: '4', label: 'Thu' },
  { value: '5', label: 'Fri' },
  { value: '6', label: 'Sat' },
  { value: '0', label: 'Sun' },
]
export const HOUR_STEPS = [1, 2, 3, 4, 6, 8, 12]

/** { repeat: 'daily'|'weekdays'|'days'|'hours', time: 'HH:MM', days: ['1','4'], hours } → cron */
export function buildCron({ repeat, time, days, hours }) {
  if (repeat === 'hours') return `0 */${hours} * * *`
  const [hour, minute] = (time || '09:00').split(':').map(Number)
  const dayPart = { daily: '*', weekdays: '1-5' }[repeat] ?? [...days].sort().join(',')
  return `${minute} ${hour} * * ${dayPart}`
}

/** The inverse of buildCron; null for any cron the builder cannot show. */
export function parseCron(cron) {
  const text = (cron ?? '').trim().split(/\s+/).join(' ')
  const hoursMatch = /^0 \*\/(\d{1,2}) \* \* \*$/.exec(text)
  if (hoursMatch && HOUR_STEPS.includes(Number(hoursMatch[1]))) {
    return { repeat: 'hours', hours: Number(hoursMatch[1]), time: '09:00', days: [] }
  }
  const match = /^(\d{1,2}) (\d{1,2}) \* \* (\*|1-5|[0-6](?:,[0-6])*)$/.exec(text)
  if (!match || Number(match[1]) > 59 || Number(match[2]) > 23) return null
  const time = `${match[2].padStart(2, '0')}:${match[1].padStart(2, '0')}`
  if (match[3] === '*') return { repeat: 'daily', time, days: [], hours: 4 }
  if (match[3] === '1-5') return { repeat: 'weekdays', time, days: [], hours: 4 }
  return { repeat: 'days', time, days: [...new Set(match[3].split(','))], hours: 4 }
}

/** Plain English for a cron the builder understands: "Mon, Thu at 10:00". */
function describeCron(cron) {
  const parsed = parseCron(cron)
  if (!parsed) return null
  if (parsed.repeat === 'hours') {
    return parsed.hours === 1 ? 'Every hour' : `Every ${parsed.hours} hours`
  }
  if (parsed.repeat === 'daily') return `Every day at ${parsed.time}`
  if (parsed.repeat === 'weekdays') return `Weekdays at ${parsed.time}`
  const names = WEEKDAYS.filter((day) => parsed.days.includes(day.value)).map((d) => d.label)
  return `${names.join(', ')} at ${parsed.time}`
}

export function describeSchedule(cron) {
  return (
    SCHEDULE_PRESETS.find((preset) => preset.cron === cron)?.label ??
    describeCron(cron) ??
    `Custom: ${cron}`
  )
}

/** "React Native · in Hyderabad · remote" */
export function describeQuery(query) {
  return [query.keywords, query.location && `in ${query.location}`, query.remote_only && 'remote']
    .filter(Boolean)
    .join(' · ')
}

import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { makeJob, makeRun } from '@/test/jobFixtures'
import { jsonResponse, mockApi, renderWithProviders } from '@/test/utils'

import JobSearchPage from './JobSearchPage'

afterEach(() => vi.unstubAllGlobals())

const USAGE = {
  jsearch_month: { used: 3, limit: 60, left: 57 },
  max_jobs_per_search: 20,
  load_more_allowed: true,
}

describe('JobSearchPage', () => {
  it('fills the form from a suggested role and shows the results', async () => {
    const fetchMock = mockApi({
      'GET /jobs/suggested-roles': {
        roles: ['Mobile Engineer'],
        location: 'Hyderabad',
        hint: null,
      },
      'GET /jobs/searches': [],
      'GET /usage': USAGE,
      'POST /jobs/search': { task_id: 't1', run_id: 'r1' },
      'GET /jobs/searches/r1': {
        ...makeRun({ results_count: 2, new_jobs_count: 1, can_load_more: true }),
        jobs: [
          { ...makeJob(), is_new: true },
          { ...makeJob({ id: 'j2', title: 'Mobile Dev' }), is_new: false },
        ],
      },
      'POST /jobs/searches/r1/more': { task_id: 't2', run_id: 'r1' },
    })
    renderWithProviders(<JobSearchPage />)

    await userEvent.click(await screen.findByRole('button', { name: 'Mobile Engineer' }))
    expect(screen.getByLabelText('Location')).toHaveValue('Hyderabad')
    expect(screen.queryByLabelText('Experience')).not.toBeInTheDocument()
    await userEvent.click(screen.getByLabelText('Remote jobs only'))
    await userEvent.click(screen.getByLabelText('Part-time'))
    await userEvent.click(screen.getByLabelText('Freelance / contract'))
    await userEvent.selectOptions(screen.getByLabelText('Results'), '2')
    await userEvent.click(screen.getByRole('button', { name: 'Search jobs' }))

    expect(
      await screen.findByText('2 jobs · 1 just added · 1 already in your list'),
    ).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'React Native Developer' })).toBeInTheDocument()
    expect(screen.getByText('Just added')).toBeInTheDocument()
    expect(screen.getByText('Already in your list')).toBeInTheDocument()
    const post = fetchMock.mock.calls.find(([, init]) => init?.method === 'POST')
    expect(JSON.parse(post[1].body)).toEqual({
      keywords: 'Mobile Engineer',
      location: 'Hyderabad',
      experience: null,
      remote_only: true,
      country: 'in',
      date_posted: 'week',
      num_pages: 2,
      employment_types: ['PARTTIME', 'CONTRACTOR'],
    })

    await userEvent.click(screen.getByRole('button', { name: 'Load more results' }))
    await vi.waitFor(() =>
      expect(fetchMock.mock.calls.some(([url]) => String(url).endsWith('/r1/more'))).toBe(true),
    )
  })

  it('offers fresh jobs when the results came from the shared catalog', async () => {
    const query = {
      keywords: 'React Native',
      location: 'Hyderabad',
      experience: null,
      remote_only: false,
      country: 'in',
      date_posted: 'week',
      num_pages: 1,
      from_catalog: true,
      pages_loaded: 0,
    }
    const fetchMock = mockApi({
      'GET /jobs/suggested-roles': { roles: [], location: null, hint: null },
      'GET /jobs/searches': [],
      'GET /usage': USAGE,
      'POST /jobs/search': (url, init) =>
        jsonResponse(
          JSON.parse(init.body).fresh
            ? { task_id: 't2', run_id: 'r2' }
            : { task_id: 't1', run_id: 'r1' },
        ),
      'GET /jobs/searches/r1': { ...makeRun({ query }), jobs: [{ ...makeJob(), is_new: true }] },
      'GET /jobs/searches/r2': { ...makeRun({ id: 'r2', status: 'running' }), jobs: [] },
    })
    renderWithProviders(<JobSearchPage />)

    await userEvent.type(await screen.findByLabelText('Job title or keywords'), 'React Native')
    await userEvent.click(screen.getByRole('button', { name: 'Search jobs' }))
    expect(await screen.findByText(/no search request used/)).toBeInTheDocument()

    await userEvent.click(screen.getByRole('button', { name: 'Fetch fresh jobs' }))
    await vi.waitFor(() => {
      const posts = fetchMock.mock.calls.filter(([, init]) => init?.method === 'POST')
      expect(JSON.parse(posts.at(-1)[1].body)).toEqual({
        keywords: 'React Native',
        location: 'Hyderabad',
        experience: null,
        remote_only: false,
        country: 'in',
        date_posted: 'week',
        num_pages: 1,
        employment_types: [],
        fresh: true,
      })
    })
    expect(await screen.findByText(/Searching JSearch/)).toBeInTheDocument() // the new run
  })

  it('validates keywords and shows the resume hint', async () => {
    const fetchMock = mockApi({
      'GET /jobs/suggested-roles': {
        roles: [],
        location: null,
        hint: 'Upload a resume to get role suggestions.',
      },
      'GET /jobs/searches': [],
    })
    renderWithProviders(<JobSearchPage />)

    expect(await screen.findByText(/Upload a resume/)).toBeInTheDocument()
    await userEvent.type(screen.getByLabelText('Job title or keywords'), 'x')
    await userEvent.click(screen.getByRole('button', { name: 'Search jobs' }))

    expect(await screen.findByText('Enter at least 2 characters.')).toBeInTheDocument()
    expect(fetchMock.mock.calls.some(([, init]) => init?.method === 'POST')).toBe(false)
  })

  it('only offers as many results as the admin allows', async () => {
    mockApi({
      'GET /jobs/suggested-roles': { roles: [], location: null, hint: null },
      'GET /jobs/searches': [],
      'GET /usage': USAGE,
    })
    renderWithProviders(<JobSearchPage />)

    expect(await screen.findByText(/57 of 60 left this month/)).toBeInTheDocument()
    const options = screen.getAllByRole('option', { name: /requests?\)/ }).map((o) => o.value)
    expect(options).toEqual(['1', '2'])
  })
})

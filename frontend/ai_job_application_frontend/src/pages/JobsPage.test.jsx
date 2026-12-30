import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { COUNTS, makeJob } from '@/test/jobFixtures'
import { jsonResponse, mockApi, renderWithProviders } from '@/test/utils'

import JobsPage from './JobsPage'

afterEach(() => vi.unstubAllGlobals())

const page = (items) => ({ items, total: items.length, page: 1, page_size: 20 })

describe('JobsPage', () => {
  it('lists jobs with their state, quality and apply link', async () => {
    mockApi({
      'GET /jobs': page([
        makeJob(),
        makeJob({
          id: 'j2',
          title: 'Flutter Dev',
          description_quality: 'missing',
          state: 'saved',
          expired: true,
          application_status: 'interview',
        }),
      ]),
      'GET /jobs/counts': COUNTS,
    })
    renderWithProviders(<JobsPage />)

    expect(await screen.findByRole('link', { name: 'React Native Developer' })).toHaveAttribute(
      'href',
      '/jobs/j1',
    )
    expect(screen.getByText('No description')).toBeInTheDocument()
    expect(screen.getAllByText('Expired')).toHaveLength(1) // only the old job
    expect(screen.getAllByText('Applied')).toHaveLength(1) // an interview still means applied
    expect(screen.getByRole('link', { name: /Apply for React Native Developer/ })).toHaveAttribute(
      'href',
      'https://abctech.com/careers/1',
    )
    expect(screen.getByRole('tab', { name: /All/ })).toHaveTextContent('3') // new + saved
    expect(screen.getByRole('tab', { name: /Hidden/ })).toHaveTextContent('3')
    expect(screen.getAllByRole('tab')).toHaveLength(3)
    expect(screen.queryByText('New')).not.toBeInTheDocument() // no "New" badge on every row
  })

  it('opens old links on the matching tab and keeps extra filters behind a button', async () => {
    const fetchMock = mockApi({ 'GET /jobs': page([makeJob()]), 'GET /jobs/counts': COUNTS })
    renderWithProviders(<JobsPage />, { route: '/jobs?state=archived&remote=1' })
    await screen.findByText('React Native Developer')

    expect(screen.getByRole('tab', { name: /Hidden/ })).toHaveAttribute('aria-selected', 'true')
    const listCall = () =>
      String(fetchMock.mock.calls.filter(([u]) => String(u).includes('/jobs?')).at(-1)[0])
    expect(listCall()).toContain('state=skipped')
    // One active filter: the panel starts open and the button counts it.
    expect(screen.getByRole('button', { name: 'Filters · 1' })).toHaveAttribute(
      'aria-expanded',
      'true',
    )
    await userEvent.click(screen.getByLabelText('Remote only'))
    await userEvent.click(screen.getByRole('button', { name: 'Filters' }))
    expect(screen.queryByLabelText('Location')).not.toBeInTheDocument()
  })

  it('separates the jobs by search keyword', async () => {
    const fetchMock = mockApi({
      'GET /jobs': page([makeJob()]),
      'GET /jobs/counts': COUNTS,
      'GET /jobs/keywords': {
        groups: ['React Native', 'Python', 'Java', 'Go', 'Rust', 'Data Analyst'].map(
          (keyword, i) => ({ keyword, count: 20 - i }),
        ),
        other: 4,
        total: 63,
      },
    })
    renderWithProviders(<JobsPage />, { route: '/jobs?page=2' })
    const listCall = () =>
      String(fetchMock.mock.calls.filter(([u]) => String(u).includes('/jobs?')).at(-1)[0])

    const all = await screen.findByRole('button', { name: 'All searches 63' })
    expect(all).toHaveAttribute('aria-pressed', 'true')
    expect(screen.queryByRole('button', { name: 'Data Analyst 15' })).not.toBeInTheDocument()

    await userEvent.click(screen.getByRole('button', { name: 'React Native 20' }))
    await vi.waitFor(() => expect(listCall()).toContain('keyword=React+Native'))
    expect(listCall()).toContain('page=1&') // a new group starts at its first page

    // A small group is under "More searches"; once chosen it gets its own button.
    await userEvent.click(screen.getByRole('button', { name: 'More searches (1)' }))
    await userEvent.click(screen.getByRole('button', { name: 'Data Analyst 15' }))
    await vi.waitFor(() => expect(listCall()).toContain('keyword=Data+Analyst'))
    expect(screen.getByRole('button', { name: 'Data Analyst 15' })).toHaveAttribute(
      'aria-pressed',
      'true',
    )
    expect(screen.queryByRole('button', { name: /More searches/ })).not.toBeInTheDocument()

    await userEvent.click(screen.getByRole('button', { name: 'Other 4' }))
    await vi.waitFor(() => expect(listCall()).toContain('keyword=-'))
    await userEvent.click(screen.getByRole('button', { name: 'All searches 63' }))
    await vi.waitFor(() => expect(listCall()).not.toContain('keyword='))
  })

  it('shows the years a job asks for and filters by them', async () => {
    const fetchMock = mockApi({
      'GET /jobs': page([
        makeJob({ years_min: 3, years_max: 5 }),
        makeJob({ id: 'j2', title: 'Senior Dev', years_min: 8, years_max: null }),
        makeJob({ id: 'j3', title: 'Silent Dev' }),
      ]),
      'GET /jobs/counts': COUNTS,
    })
    renderWithProviders(<JobsPage />)

    expect(await screen.findByText(/Asks 3–5 yrs/)).toBeInTheDocument()
    expect(screen.getByText(/Asks 8\+ yrs/)).toBeInTheDocument()
    expect(screen.getAllByText(/Asks \d/)).toHaveLength(2)

    await userEvent.click(screen.getByRole('button', { name: 'Filters' }))
    await userEvent.selectOptions(screen.getByLabelText('Experience asked'), '3')
    await vi.waitFor(() =>
      expect(
        fetchMock.mock.calls.filter(([u]) => String(u).includes('/jobs?')).at(-1)[0],
      ).toContain('max_years=3'),
    )
    expect(screen.getByRole('button', { name: 'Filters · 1' })).toBeInTheDocument()
  })

  it('closes the More menu on Escape and on a click outside', async () => {
    mockApi({ 'GET /jobs': page([makeJob()]), 'GET /jobs/counts': COUNTS })
    renderWithProviders(<JobsPage />)
    await screen.findByText('React Native Developer')

    await userEvent.click(screen.getByRole('button', { name: 'More' }))
    expect(screen.getByRole('button', { name: 'Export CSV' })).toBeInTheDocument()
    await userEvent.keyboard('{Escape}')
    expect(screen.queryByRole('button', { name: 'Export CSV' })).not.toBeInTheDocument()

    await userEvent.click(screen.getByRole('button', { name: 'More' }))
    await userEvent.click(screen.getByRole('heading', { name: 'Jobs' }))
    expect(screen.queryByRole('button', { name: 'Export CSV' })).not.toBeInTheDocument()
  })

  it('offers no paid scoring on the Hidden tab and survives a bad page number', async () => {
    const fetchMock = mockApi({
      'GET /jobs': page([makeJob({ state: 'skipped' })]),
      'GET /jobs/counts': COUNTS,
      'GET /jobs/analysis-summary': {
        to_score: 2,
        already_scored: 0,
        no_description: 0,
        over_limit: 0,
      },
    })
    renderWithProviders(<JobsPage />, { route: '/jobs?state=skipped&page=abc' })
    await screen.findByText('React Native Developer')

    expect(screen.queryByRole('button', { name: /Score/ })).not.toBeInTheDocument()
    expect(
      screen.getByRole('button', { name: 'Restore React Native Developer' }),
    ).toBeInTheDocument()
    const list = fetchMock.mock.calls.find(([u]) => String(u).includes('/jobs?'))
    expect(String(list[0])).not.toContain('NaN')
  })

  it('exports the current tab as CSV', async () => {
    const createObjectURL = vi.fn(() => 'blob:jobs')
    vi.stubGlobal('URL', Object.assign(URL, { createObjectURL, revokeObjectURL: vi.fn() }))
    const fetchMock = mockApi({
      'GET /jobs': page([makeJob()]),
      'GET /jobs/counts': COUNTS,
      'GET /jobs/export.csv': () =>
        new Response('﻿Title\r\nReact Native Developer\r\n', {
          headers: {
            'Content-Type': 'text/csv',
            'Content-Disposition': 'attachment; filename="jobs-saved-2026-10-02.csv"',
          },
        }),
    })
    renderWithProviders(<JobsPage />, { route: '/jobs?state=saved&page=2' })
    await screen.findByText('React Native Developer')

    await userEvent.click(screen.getByRole('button', { name: 'More' }))
    await userEvent.click(screen.getByRole('button', { name: 'Export CSV with descriptions' }))

    await vi.waitFor(() => expect(createObjectURL).toHaveBeenCalled())
    const url = String(fetchMock.mock.calls.find(([u]) => String(u).includes('export.csv'))[0])
    expect(url).toContain('state=saved')
    expect(url).toContain('include_description=true')
    expect(url).not.toContain('page=') // every page is exported
  })

  it('sends filters to the API and hides a job', async () => {
    const fetchMock = mockApi({
      'GET /jobs': page([makeJob()]),
      'GET /jobs/counts': COUNTS,
      'PATCH /jobs/j1': () => jsonResponse(makeJob({ state: 'skipped' })),
    })
    renderWithProviders(<JobsPage />)
    await screen.findByText('React Native Developer')

    await userEvent.click(screen.getByRole('tab', { name: /Saved/ }))
    await userEvent.selectOptions(screen.getByLabelText('Sort'), 'company')
    await userEvent.type(screen.getByLabelText('Title or company'), 'react{Enter}')

    await vi.waitFor(() => {
      const last = String(
        fetchMock.mock.calls.filter(([u]) => String(u).includes('/jobs?')).at(-1)[0],
      )
      expect(last).toContain('state=saved')
      expect(last).toContain('sort=company')
      expect(last).toContain('q=react')
    })

    await userEvent.click(screen.getByRole('button', { name: 'Hide React Native Developer' }))
    await vi.waitFor(() => {
      const patch = fetchMock.mock.calls.find(([, init]) => init?.method === 'PATCH')
      expect(JSON.parse(patch[1].body)).toEqual({ state: 'skipped' })
    })
  })

  it('saves the ticked jobs together', async () => {
    const fetchMock = mockApi({
      'GET /jobs': page([
        makeJob(),
        makeJob({ id: 'j2', title: 'Flutter Dev' }),
        makeJob({ id: 'j3', title: 'Go Dev' }),
      ]),
      'GET /jobs/counts': COUNTS,
      'PATCH /jobs/j1': () => jsonResponse(makeJob({ state: 'saved' })),
      'PATCH /jobs/j2': () => jsonResponse(makeJob({ id: 'j2', state: 'saved' })),
    })
    renderWithProviders(<JobsPage />)

    await userEvent.click(await screen.findByLabelText('Select React Native Developer'))
    await userEvent.click(screen.getByLabelText('Select Flutter Dev'))
    expect(screen.getByText('· 2 selected')).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Save' }))

    await vi.waitFor(() => {
      const patches = fetchMock.mock.calls.filter(([, init]) => init?.method === 'PATCH')
      expect(patches.map(([url]) => String(url).split('/').at(-1)).sort()).toEqual(['j1', 'j2'])
      for (const [, init] of patches) expect(JSON.parse(init.body)).toEqual({ state: 'saved' })
    })
    await vi.waitFor(() => expect(screen.queryByText(/selected/)).not.toBeInTheDocument())

    await userEvent.click(screen.getByLabelText('Select all on this page'))
    expect(screen.getByText('· 3 selected')).toBeInTheDocument()
  })
})

import { screen, within } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { makeSaved } from '@/test/jobFixtures'
import { mockApi, renderWithProviders } from '@/test/utils'

import AutomationsOverviewPage from './AutomationsOverviewPage'

afterEach(() => vi.unstubAllGlobals())

describe('AutomationsOverviewPage', () => {
  it('shows each automation with its status and where its results go', async () => {
    mockApi({
      'GET /saved-searches': [
        makeSaved(),
        makeSaved({ id: 's2', is_active: false }),
        makeSaved({ id: 's3', kind: 'linkedin' }), // recruiter searches are not job searches
      ],
      'GET /automation': {
        scheduled: true,
        hour: 7,
        ready: true,
        saved_ready: 2,
        max_jobs: 5,
        last_run: null,
      },
      'GET /digest': { digest: null, running_task_id: null },
    })
    renderWithProviders(<AutomationsOverviewPage />)

    expect(await screen.findByText(/^1 search running · next/)).toBeInTheDocument()
    expect(await screen.findByText('Runs every day at 07:00 · 2 jobs ready.')).toBeInTheDocument()
    expect(
      await screen.findByText('Arrives every morning once you have new jobs.'),
    ).toBeInTheDocument()

    const steps = within(screen.getByRole('list', { name: 'Automations' })).getAllByRole('listitem')
    expect(steps).toHaveLength(3)
    expect(screen.getByRole('link', { name: 'Manage Find jobs automatically' })).toHaveAttribute(
      'href',
      '/automations/searches',
    )
    expect(screen.getByRole('link', { name: /Drafts wait in the Outbox/ })).toHaveAttribute(
      'href',
      '/outbox',
    )
  })
})

import { render, screen } from '@testing-library/react'
import { createMemoryRouter, RouterProvider } from 'react-router'
import { describe, expect, it } from 'vitest'

import { AuthContext } from '@/auth/authContext'
import { routes } from '@/routes/routes'
import { makeAuth } from '@/test/utils'

// Google's reviewers and visitors open these links without an account.
function openAsVisitor(path) {
  const router = createMemoryRouter(routes, { initialEntries: [path] })
  render(
    <AuthContext.Provider value={makeAuth({ status: 'anonymous', user: null })}>
      <RouterProvider router={router} />
    </AuthContext.Provider>,
  )
}

describe('legal pages', () => {
  it('shows the privacy policy, with the Google Limited Use statement, to visitors', () => {
    openAsVisitor('/privacy')

    expect(screen.getByRole('heading', { level: 1, name: 'Privacy Policy' })).toBeInTheDocument()
    expect(screen.getByText(/including the Limited Use requirements/)).toBeInTheDocument()
  })

  it('shows the terms to visitors', () => {
    openAsVisitor('/terms')

    expect(screen.getByRole('heading', { level: 1, name: 'Terms of Service' })).toBeInTheDocument()
  })
})

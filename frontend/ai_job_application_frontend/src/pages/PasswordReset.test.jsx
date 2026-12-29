import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { Route, Routes } from 'react-router'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { errorResponse, makeAuth, mockApi, renderWithProviders } from '@/test/utils'

import ForgotPasswordPage from './ForgotPasswordPage'
import LoginPage from './LoginPage'
import ResetPasswordPage from './ResetPasswordPage'

const anonymous = makeAuth({ status: 'anonymous', user: null })
const FORGOT = 'POST /auth/forgot-password'
const RESET = 'POST /auth/reset-password'

function open(route, auth = anonymous) {
  return renderWithProviders(
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route path="/forgot-password" element={<ForgotPasswordPage />} />
      <Route path="/reset-password" element={<ResetPasswordPage />} />
    </Routes>,
    { route, auth },
  )
}

const sentBody = (fetchMock) => JSON.parse(fetchMock.mock.calls[0][1].body)

afterEach(() => vi.unstubAllGlobals())

describe('ForgotPasswordPage', () => {
  it('is reached from the sign-in page and asks for a link', async () => {
    const fetchMock = mockApi({ [FORGOT]: { message: 'ok' } })
    open('/login')

    await userEvent.click(screen.getByRole('link', { name: 'Forgot password?' }))
    await userEvent.type(screen.getByLabelText('Email'), 'me@example.com')
    await userEvent.click(screen.getByRole('button', { name: 'Send reset link' }))

    expect(await screen.findByText('Check your email')).toBeInTheDocument()
    expect(screen.getByRole('status')).toHaveTextContent('If me@example.com has an account')
    expect(sentBody(fetchMock)).toEqual({ email: 'me@example.com' })
  })

  it('checks the address before calling the API', async () => {
    const fetchMock = mockApi({})
    open('/forgot-password')

    await userEvent.type(screen.getByLabelText('Email'), 'not-an-email')
    await userEvent.click(screen.getByRole('button', { name: 'Send reset link' }))

    expect(await screen.findByText('Enter a valid email address')).toBeInTheDocument()
    expect(fetchMock).not.toHaveBeenCalled()
  })

  it('does not promise an email when the server cannot send one', async () => {
    mockApi({
      [FORGOT]: () => errorResponse(503, 'MAIL_NOT_CONFIGURED', 'This server cannot send email.'),
    })
    open('/forgot-password')

    await userEvent.type(screen.getByLabelText('Email'), 'me@example.com')
    await userEvent.click(screen.getByRole('button', { name: 'Send reset link' }))

    expect(await screen.findByRole('alert')).toHaveTextContent('This server cannot send email.')
    expect(screen.queryByText('Check your email')).not.toBeInTheDocument()
  })
})

describe('ResetPasswordPage', () => {
  async function save(password = 'a-strong-password', confirm = password) {
    await userEvent.type(screen.getByLabelText('New password'), password)
    await userEvent.type(screen.getByLabelText('Confirm new password'), confirm)
    await userEvent.click(screen.getByRole('button', { name: 'Save new password' }))
  }

  it('sends the token from the link and returns to sign-in', async () => {
    const fetchMock = mockApi({ [RESET]: { message: 'ok' } })
    open('/reset-password#token=abc.def.ghi')

    await save()

    expect(await screen.findByRole('button', { name: 'Sign in' })).toBeInTheDocument()
    expect(sentBody(fetchMock)).toEqual({
      token: 'abc.def.ghi',
      new_password: 'a-strong-password',
    })
    expect(anonymous.logout).not.toHaveBeenCalled()
  })

  it('signs out a browser that was still signed in', async () => {
    mockApi({ [RESET]: { message: 'ok' } })
    const auth = makeAuth({ logout: vi.fn().mockResolvedValue() })
    open('/reset-password#token=abc.def.ghi', auth)

    await save()

    expect(await screen.findByRole('button', { name: 'Sign in' })).toBeInTheDocument()
    expect(auth.logout).toHaveBeenCalledOnce()
  })

  it('offers a new link when this one expired or was used', async () => {
    mockApi({ [RESET]: () => errorResponse(422, 'INVALID_RESET_TOKEN', 'Invalid link.') })
    open('/reset-password#token=abc.def.ghi')

    await save()
    await userEvent.click(await screen.findByRole('link', { name: 'Get a new link' }))

    expect(screen.getByText('Forgot your password?')).toBeInTheDocument()
  })

  it('offers a new link when the token is missing', () => {
    open('/reset-password')

    expect(screen.getByRole('alert')).toHaveTextContent('This link does not work')
    expect(screen.queryByLabelText('New password')).not.toBeInTheDocument()
  })

  it('keeps the form open for a weak or mistyped password', async () => {
    const fetchMock = mockApi({
      [RESET]: () => errorResponse(422, 'WEAK_PASSWORD', 'The password is too simple.'),
    })
    open('/reset-password#token=abc.def.ghi')

    await save('a-strong-password', 'something-else')
    expect(await screen.findByText('Passwords do not match')).toBeInTheDocument()
    expect(fetchMock).not.toHaveBeenCalled()

    await userEvent.clear(screen.getByLabelText('New password'))
    await userEvent.clear(screen.getByLabelText('Confirm new password'))
    await save('aaaaaaaaaaaa')
    expect(await screen.findByText('The password is too simple.')).toBeInTheDocument()
  })
})

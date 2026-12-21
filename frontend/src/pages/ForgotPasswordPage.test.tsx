/** Requesting a password reset link: a failed request is shown and the form stays. */
import { fireEvent, render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { ToastProvider } from '../components/ToastNotification'
import { I18nProvider } from '../i18n'
import type * as ApiModule from '../services/api'
import { ApiError } from '../services/api'
import { ForgotPasswordPage } from './ForgotPasswordPage'

const { apiPost } = vi.hoisted(() => ({ apiPost: vi.fn() }))

vi.mock('../services/api', async (importOriginal) => ({
  ...(await importOriginal<typeof ApiModule>()),
  api: { post: apiPost },
}))

const SETTINGS = { languages: ['en'], default_locale: 'en', default_theme: 'light' }

function submitAddress() {
  render(
    <MemoryRouter>
      <I18nProvider settings={SETTINGS}>
        <ToastProvider>
          <ForgotPasswordPage />
        </ToastProvider>
      </I18nProvider>
    </MemoryRouter>,
  )
  fireEvent.change(screen.getByLabelText('Email'), { target: { value: 'a@example.com' } })
  fireEvent.click(screen.getByRole('button', { name: 'Send reset link' }))
}

describe('ForgotPasswordPage', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  it('says the link was sent once the server accepted the request', async () => {
    apiPost.mockResolvedValue(undefined)
    submitAddress()
    expect(
      await screen.findByText('If the address exists, a reset link has been sent.'),
    ).toBeInTheDocument()
    expect(apiPost).toHaveBeenCalledWith('/api/auth/forgot-password', {
      email: 'a@example.com',
      tenant: null,
    })
  })

  it('shows the reason when the request fails and keeps the form for another try', async () => {
    apiPost.mockRejectedValue(new ApiError(429, 'too_many_attempts'))
    submitAddress()
    expect(
      await screen.findByText('Too many failed attempts. Please wait a while and try again.'),
    ).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Send reset link' })).toBeEnabled()
    expect(
      screen.queryByText('If the address exists, a reset link has been sent.'),
    ).not.toBeInTheDocument()
  })
})

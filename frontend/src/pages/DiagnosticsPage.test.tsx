/** Diagnostic report list: a failed load is shown instead of looking like "no reports". */
import { render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { ToastProvider } from '../components/ToastNotification'
import { I18nProvider } from '../i18n'
import type * as ApiModule from '../services/api'
import { ApiError } from '../services/api'
import { DiagnosticsPage } from './DiagnosticsPage'

const { apiGet } = vi.hoisted(() => ({ apiGet: vi.fn() }))

vi.mock('../services/api', async (importOriginal) => ({
  ...(await importOriginal<typeof ApiModule>()),
  api: { get: apiGet },
}))

const SETTINGS = { languages: ['en'], default_locale: 'en', default_theme: 'light' }

describe('DiagnosticsPage', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  it('shows the reason when the list cannot be loaded', async () => {
    apiGet.mockRejectedValue(new ApiError(403, 'forbidden'))
    render(
      <MemoryRouter>
        <I18nProvider settings={SETTINGS}>
          <ToastProvider>
            <DiagnosticsPage />
          </ToastProvider>
        </I18nProvider>
      </MemoryRouter>,
    )
    expect(
      await screen.findByText('You do not have permission for this operation.'),
    ).toBeInTheDocument()
  })
})

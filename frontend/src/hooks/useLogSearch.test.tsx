/** A failed log search is shown instead of silently looking like "no entries". */
import { render, screen } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { ToastProvider } from '../components/ToastNotification'
import { I18nProvider } from '../i18n'
import type * as ApiModule from '../services/api'
import { ApiError } from '../services/api'
import { useLogSearch } from './useLogSearch'

const { apiGet } = vi.hoisted(() => ({ apiGet: vi.fn() }))

vi.mock('../services/api', async (importOriginal) => ({
  ...(await importOriginal<typeof ApiModule>()),
  api: { get: apiGet },
}))

const SETTINGS = { languages: ['en'], default_locale: 'en', default_theme: 'light' }
const FILTERS = {}

function Probe() {
  const { result, searching } = useLogSearch<{ id: number }>('/api/admin/logs', FILTERS, 0)
  return <p>{searching ? 'searching' : `total ${String(result.total)}`}</p>
}

function renderProbe() {
  render(
    <I18nProvider settings={SETTINGS}>
      <ToastProvider>
        <Probe />
      </ToastProvider>
    </I18nProvider>,
  )
}

describe('useLogSearch', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  it('returns the fetched page', async () => {
    apiGet.mockResolvedValue({ total: 3, entries: [] })
    renderProbe()
    expect(await screen.findByText('total 3')).toBeInTheDocument()
  })

  it('shows the reason when the fetch fails and stops the in-progress indicator', async () => {
    apiGet.mockRejectedValue(new ApiError(403, 'forbidden'))
    renderProbe()
    expect(
      await screen.findByText('You do not have permission for this operation.'),
    ).toBeInTheDocument()
    expect(screen.getByText('total 0')).toBeInTheDocument()
  })
})

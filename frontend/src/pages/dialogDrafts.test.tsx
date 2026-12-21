/**
 * Input dialogs that survive the sign-in round trip (ADR-0104): when the session expires the page
 * is rebuilt after signing in again, and the dialog comes back open with what was typed.
 */
import { fireEvent, render, screen, within } from '@testing-library/react'
import type { ReactNode } from 'react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { ToastProvider } from '../components/ToastNotification'
import { I18nProvider } from '../i18n'
import type * as ApiModule from '../services/api'
import { GroupsPage } from './GroupsPage'
import { RolesPage } from './RolesPage'

const { apiGet } = vi.hoisted(() => ({ apiGet: vi.fn() }))

vi.mock('../services/api', async (importOriginal) => ({
  ...(await importOriginal<typeof ApiModule>()),
  api: { get: apiGet },
}))

const SETTINGS = { languages: ['en'], default_locale: 'en', default_theme: 'light' }

function renderPage(page: ReactNode) {
  return render(
    <I18nProvider settings={SETTINGS}>
      <ToastProvider>{page}</ToastProvider>
    </I18nProvider>,
  )
}

describe('input dialogs across the sign-in round trip', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    apiGet.mockResolvedValue([])
  })

  afterEach(() => {
    window.sessionStorage.clear()
  })

  it('reopens the group dialog with its input', async () => {
    const first = renderPage(<GroupsPage />)
    fireEvent.click(await screen.findByRole('button', { name: 'Add group' }))
    fireEvent.change(within(screen.getByRole('dialog')).getByLabelText('Name'), {
      target: { value: 'Night shift' },
    })
    first.unmount()

    renderPage(<GroupsPage />)
    const reopened = within(await screen.findByRole('dialog'))
    expect(reopened.getByLabelText('Name')).toHaveValue('Night shift')

    fireEvent.click(reopened.getByRole('button', { name: 'Cancel' }))
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
    expect(window.sessionStorage.length).toBe(0)
  })

  it('reopens the role dialog with its input', async () => {
    const first = renderPage(<RolesPage />)
    fireEvent.click(await screen.findByRole('button', { name: 'Add role' }))
    fireEvent.change(within(screen.getByRole('dialog')).getByLabelText('Role name'), {
      target: { value: 'auditor' },
    })
    first.unmount()

    renderPage(<RolesPage />)
    const reopened = within(await screen.findByRole('dialog'))
    expect(reopened.getByLabelText('Role name')).toHaveValue('auditor')

    fireEvent.click(reopened.getByRole('button', { name: 'Cancel' }))
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
    expect(window.sessionStorage.length).toBe(0)
  })
})

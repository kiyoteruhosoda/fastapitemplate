/** The header's sign-out button says so when the sign-out did not reach the server. */
import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { createRef } from 'react'
import { MemoryRouter } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { I18nProvider } from '../i18n'
import { Header } from './Header'
import { ToastProvider } from './ToastNotification'

const { logout } = vi.hoisted(() => ({ logout: vi.fn() }))

vi.mock('../store/AuthContext', () => ({
  useAuth: () => ({ user: { username: 'admin' }, logout }),
}))
vi.mock('./NotificationBell', () => ({ NotificationBell: () => null }))
vi.mock('./RoleSwitcher', () => ({ RoleSwitcher: () => null }))

const SETTINGS = { languages: ['en'], default_locale: 'en', default_theme: 'light' }

function renderHeader() {
  render(
    <MemoryRouter>
      <I18nProvider settings={SETTINGS}>
        <ToastProvider>
          <Header navOpen={false} onToggleNav={() => undefined} toggleRef={createRef()} />
        </ToastProvider>
      </I18nProvider>
    </MemoryRouter>,
  )
}

describe('Header sign-out', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  it('reports a sign-out that did not reach the server', async () => {
    logout.mockRejectedValue(new TypeError('Failed to fetch'))
    renderHeader()
    fireEvent.click(screen.getByRole('button', { name: 'Logout' }))
    expect(await screen.findByText(/you are still signed in/)).toBeInTheDocument()
  })

  it('is busy until the sign-out is answered, and is not sent twice', async () => {
    let answer: () => void = () => undefined
    logout.mockReturnValue(
      new Promise<void>((resolve) => {
        answer = resolve
      }),
    )
    renderHeader()
    const button = screen.getByRole('button', { name: 'Logout' })
    fireEvent.click(button)
    fireEvent.click(button)
    expect(logout).toHaveBeenCalledTimes(1)
    expect(button).toHaveAttribute('aria-busy', 'true')
    answer()
    await waitFor(() => {
      expect(button).toHaveAttribute('aria-busy', 'false')
    })
  })

  it('says nothing when the sign-out went through', async () => {
    logout.mockResolvedValue(undefined)
    renderHeader()
    fireEvent.click(screen.getByRole('button', { name: 'Logout' }))
    await Promise.resolve()
    expect(screen.queryByText(/you are still signed in/)).not.toBeInTheDocument()
  })
})

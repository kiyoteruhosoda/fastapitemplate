/**
 * Diagnostic reports (ADR-0109): the list links to each report, and the report page shows the log
 * lines and offers deletion only with `diagnostics:write`.
 */
import { fireEvent, render, screen } from '@testing-library/react'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { ToastProvider } from '../components/ToastNotification'
import { I18nProvider } from '../i18n'
import type * as ApiModule from '../services/api'
import { DiagnosticReportPage } from './DiagnosticReportPage'
import { appVersionLabel, commentHead, DiagnosticsPage } from './DiagnosticsPage'

const { apiGet, apiDelete, scopes } = vi.hoisted(() => ({
  apiGet: vi.fn(),
  apiDelete: vi.fn(),
  scopes: { granted: [] as string[] },
}))

vi.mock('../services/api', async (importOriginal) => ({
  ...(await importOriginal<typeof ApiModule>()),
  api: { get: apiGet, post: vi.fn(), put: vi.fn(), delete: apiDelete },
}))

vi.mock('../store/AuthContext', () => ({
  useAuth: () => ({
    hasScope: (...codes: string[]) => codes.every((c) => scopes.granted.includes(c)),
  }),
}))

const SETTINGS = { languages: ['en'], default_locale: 'en', default_theme: 'light' }

const SUMMARY = {
  id: 7,
  report_id: '8c1d2f8e-1f7b-4d55-9d61-0d6f4b9f0a11',
  reason: 'crash',
  occurred_at: '2026-11-29T01:23:45Z',
  received_at: '2026-11-29T01:24:00Z',
  sender_user_id: 3,
  sender_name: 'hanako',
  app_name: 'FlutterBase',
  app_version: '1.20.3',
  app_build_number: '287',
  device_platform: 'android',
  comment: 'Tapped save twice',
  log_count: 1,
}

const REPORT = {
  ...SUMMARY,
  app: {
    name: 'FlutterBase',
    version: '1.20.3',
    build_number: '287',
    git_commit: '8658d23',
    build_date: null,
    flutter_version: '3.40.0',
    dart_version: '3.10.0',
    is_debug: false,
  },
  device: {
    platform: 'android',
    os_version: 'Android 16 (SDK 36)',
    model: 'Pixel 9',
    locale: 'ja_JP',
    time_zone: 'Asia/Tokyo',
  },
  installation_id: null,
  logs: [
    {
      timestamp: '2026-11-29T01:23:40Z',
      level: 'error',
      message: 'Save failed',
      error: 'StateError: closed',
      stack_trace: '#0 main (main.dart:1)',
    },
  ],
}

function renderAt(path: string) {
  render(
    <I18nProvider settings={SETTINGS}>
      <ToastProvider>
        <MemoryRouter initialEntries={[path]}>
          <Routes>
            <Route path="/admin/diagnostics" element={<DiagnosticsPage />} />
            <Route path="/admin/diagnostics/:id" element={<DiagnosticReportPage />} />
          </Routes>
        </MemoryRouter>
      </ToastProvider>
    </I18nProvider>,
  )
}

describe('DiagnosticsPage', () => {
  beforeEach(() => {
    apiGet.mockReset()
    apiDelete.mockReset()
  })

  it('lists reports with a link to each one', async () => {
    apiGet.mockResolvedValue({ entries: [SUMMARY], total: 1 })
    renderAt('/admin/diagnostics')

    expect(await screen.findByText('hanako')).toBeInTheDocument()
    expect(screen.getByText('FlutterBase 1.20.3 (287)')).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Open' })).toHaveAttribute(
      'href',
      '/admin/diagnostics/7',
    )
    expect(apiGet).toHaveBeenCalledWith('/api/admin/diagnostics?limit=50')
  })

  it('cuts long comments in the list and shows a dash for none', () => {
    expect(commentHead(null)).toBe('—')
    expect(commentHead('x'.repeat(61))).toBe(`${'x'.repeat(60)}…`)
    expect(appVersionLabel('1.0.0', null)).toBe('1.0.0')
  })
})

describe('DiagnosticReportPage', () => {
  beforeEach(() => {
    apiGet.mockReset()
    apiDelete.mockReset()
  })

  it('shows the log lines and hides deletion without diagnostics:write', async () => {
    scopes.granted = ['diagnostics:view']
    apiGet.mockResolvedValue(REPORT)
    renderAt('/admin/diagnostics/7')

    expect(await screen.findByText('Save failed')).toBeInTheDocument()
    expect(screen.getByText('Pixel 9')).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Delete' })).not.toBeInTheDocument()
    expect(apiGet).toHaveBeenCalledWith('/api/admin/diagnostics/7')
  })

  it('deletes and goes back to the list with diagnostics:write', async () => {
    scopes.granted = ['diagnostics:view', 'diagnostics:write']
    apiGet.mockImplementation((path: string) =>
      Promise.resolve(path === '/api/admin/diagnostics/7' ? REPORT : { entries: [], total: 0 }),
    )
    apiDelete.mockResolvedValue(undefined)
    renderAt('/admin/diagnostics/7')

    fireEvent.click(await screen.findByRole('button', { name: 'Delete' }))

    expect(apiDelete).toHaveBeenCalledWith('/api/admin/diagnostics/7')
    expect(await screen.findByText('No reports have arrived.')).toBeInTheDocument()
  })

  it('says the report is gone when the server answers 404', async () => {
    apiGet.mockRejectedValue(new Error('not found'))
    renderAt('/admin/diagnostics/99')

    expect(await screen.findByText(/The report was not found/)).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Back to the list' })).toBeInTheDocument()
  })
})

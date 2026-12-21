/** A render error shows a reload screen instead of leaving the page blank. */
import { fireEvent, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { I18nProvider } from '../i18n'
import { withSuppressedRenderErrors } from '../test-support/renderErrors'
import { ErrorBoundary } from './ErrorBoundary'

const SETTINGS = { languages: ['en'], default_locale: 'en', default_theme: 'light' }

function Broken(): never {
  throw new Error('render failed')
}

function renderWith(child: React.ReactNode) {
  return render(
    <I18nProvider settings={SETTINGS}>
      <ErrorBoundary>{child}</ErrorBoundary>
    </I18nProvider>,
  )
}

describe('ErrorBoundary', () => {
  afterEach(() => {
    vi.unstubAllGlobals()
  })

  it('shows the children while nothing throws', () => {
    renderWith(<p>content</p>)
    expect(screen.getByText('content')).toBeInTheDocument()
    expect(screen.queryByRole('alert')).not.toBeInTheDocument()
  })

  it('replaces a tree that throws while rendering with an explanation and a reload button', () => {
    withSuppressedRenderErrors(() => renderWith(<Broken />))
    expect(screen.getByRole('alert')).toHaveTextContent('This screen could not be shown.')

    const reload = vi.fn()
    vi.stubGlobal('location', { reload })
    fireEvent.click(screen.getByRole('button', { name: 'Reload' }))
    expect(reload).toHaveBeenCalledOnce()
  })
})

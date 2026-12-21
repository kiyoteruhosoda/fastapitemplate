/**
 * Last line of defence against an error thrown while rendering.
 *
 * React unmounts the whole tree when a render throws and nothing catches it, which leaves a
 * blank page with no way forward. This catches it at the top and shows a short explanation with
 * a reload button instead.
 *
 * Placed inside the language and theme providers (the fallback needs both) and outside
 * everything else. Errors in event handlers and promises do not come here; those are reported
 * where they happen.
 */
import { Component, type ErrorInfo, type ReactNode } from 'react'

import { useI18n } from '../i18n'

function CrashScreen() {
  const { t } = useI18n()
  return (
    <div className="auth-page">
      <div className="card" role="alert">
        <h1>{t('crash.title')}</h1>
        <p>{t('crash.hint')}</p>
        <button
          type="button"
          className="button-primary"
          onClick={() => {
            window.location.reload()
          }}
        >
          {t('update.reload')}
        </button>
      </div>
    </div>
  )
}

export class ErrorBoundary extends Component<{ children: ReactNode }, { crashed: boolean }> {
  override state = { crashed: false }

  static getDerivedStateFromError(): { crashed: boolean } {
    return { crashed: true }
  }

  override componentDidCatch(error: Error, info: ErrorInfo): void {
    console.error('Rendering failed', error, info.componentStack)
  }

  override render(): ReactNode {
    return this.state.crashed ? <CrashScreen /> : this.props.children
  }
}

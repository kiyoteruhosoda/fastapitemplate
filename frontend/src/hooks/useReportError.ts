/**
 * Shows a failed request as an error toast.
 *
 * For requests nobody awaits (the first load of a list, a search fired from an effect). Without
 * a handler such a failure only becomes an unhandled rejection: the screen stays on its initial
 * state and an empty list looks the same as "nothing registered".
 *
 * The returned function keeps its identity across renders, so it can be used inside effects
 * without re-running them.
 */
import { useCallback, useEffect, useRef } from 'react'

import { useToast } from '../components/ToastNotification'
import { useI18n } from '../i18n'
import { errorMessageKey } from '../services/api'

export function useReportError(): (error: unknown) => void {
  const { t } = useI18n()
  const { notify } = useToast()
  const latest = useRef((error: unknown) => {
    notify('error', t(errorMessageKey(error)))
  })

  // Follow the language: the text is looked up when the failure happens, not when the hook mounted
  useEffect(() => {
    latest.current = (error: unknown) => {
      notify('error', t(errorMessageKey(error)))
    }
  }, [notify, t])

  return useCallback((error: unknown) => {
    latest.current(error)
  }, [])
}

import { useState, type SubmitEvent } from 'react'
import { useParams } from 'react-router-dom'

import { ActionButton } from '../components/ActionButton'
import { AppMark } from '../components/AppMark'
import { useToast } from '../components/ToastNotification'
import { usePendingAction } from '../hooks/usePendingAction'
import { useI18n } from '../i18n'
import { api, errorMessageKey } from '../services/api'

export function ForgotPasswordPage() {
  const { t } = useI18n()
  const { notify } = useToast()
  const [email, setEmail] = useState('')
  const [sent, setSent] = useState(false)
  // Look up within the same tenant as the entry point (ADR-0079 §4)
  const { tenant } = useParams<{ tenant?: string }>()

  const [submit, submitting] = usePendingAction(async (e: SubmitEvent) => {
    e.preventDefault()
    try {
      await api.post('/api/auth/forgot-password', { email, tenant: tenant ?? null })
      setSent(true)
    } catch (error) {
      // Stay on the form so the address can be sent again
      notify('error', t(errorMessageKey(error)))
    }
  })

  return (
    <div className="auth-page">
      <form className="card" onSubmit={submit}>
        <AppMark size={44} />
        <h1>{t('forgot.title')}</h1>
        {sent ? (
          <p>{t('forgot.sent')}</p>
        ) : (
          <>
            <label>
              {t('login.email')}
              <input
                type="email"
                value={email}
                onChange={(e) => {
                  setEmail(e.target.value)
                }}
                required
              />
            </label>
            <ActionButton type="submit" pending={submitting}>
              {t('forgot.submit')}
            </ActionButton>
          </>
        )}
      </form>
    </div>
  )
}

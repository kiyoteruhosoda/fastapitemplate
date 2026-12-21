/**
 * Adding / removing people outside tenants (operators, support staff)
 * (ADR-0079 §1, §5, ADR-0084 §4. Requires `system:manage`).
 *
 * People outside tenants do not belong to any tenant. When adding, choose the role (operator or
 * support), and the person who receives the invitation email sets their password. You cannot
 * remove yourself or the last operator (the server refuses).
 */
import { useEffect, useState, type SubmitEvent } from 'react'

import { ActionButton } from '../components/ActionButton'
import { FormDialog } from '../components/FormDialog'
import { useToast } from '../components/ToastNotification'
import { usePendingAction } from '../hooks/usePendingAction'
import { usePendingRows } from '../hooks/usePendingRows'
import { useReportError } from '../hooks/useReportError'
import { useSessionDraft } from '../hooks/useSessionDraft'
import { useI18n } from '../i18n'
import { api, errorMessageKey } from '../services/api'
import { useAuth } from '../store/AuthContext'

/** Roles given to people outside tenants (`master_data.SYSTEM_ROLES`) */
const SYSTEM_ROLES = ['system-admin', 'system-support'] as const
type SystemRole = (typeof SYSTEM_ROLES)[number]

interface Administrator {
  id: number
  email: string
  username: string
  is_active: boolean
  role: string | null
}

/** Input of the "add" dialog. */
interface Draft {
  email: string
  username: string
  role: SystemRole
}

const EMPTY_DRAFT: Draft = { email: '', username: '', role: 'system-admin' }

export function SystemAdministratorsPage() {
  const { t } = useI18n()
  const { notify } = useToast()
  const reportError = useReportError()
  const { user } = useAuth()
  const [administrators, setAdministrators] = useState<Administrator[]>([])
  // The person being added; null while the dialog is closed. Kept across the sign-in round trip
  // when the session expires (ADR-0104)
  const [draft, setDraft] = useSessionDraft<Draft>('system-administrators')
  const { pendingActionOf, runForRow } = usePendingRows<'removal'>()

  const reload = () =>
    api.get<Administrator[]>('/api/system/administrators').then(setAdministrators)

  useEffect(() => {
    void reload().catch(reportError)
  }, [reportError])

  const [add, saving] = usePendingAction(async (e: SubmitEvent) => {
    e.preventDefault()
    if (draft === null) return
    try {
      const designation = await api.post<{ invitation_sent: boolean }>(
        '/api/system/administrators',
        draft,
      )
      notify(
        'success',
        t(
          designation.invitation_sent ? 'tenants.invitationSent' : 'systemAdmins.invitationNotSent',
        ),
      )
      setDraft(null)
      await reload()
    } catch (err) {
      notify('error', t(errorMessageKey(err)))
    }
  })

  const remove = (administrator: Administrator) =>
    runForRow(administrator.id, 'removal', async () => {
      try {
        await api.delete(`/api/system/administrators/${String(administrator.id)}`)
        await reload()
      } catch (err) {
        notify('error', t(errorMessageKey(err)))
      }
    })

  return (
    <div className="card">
      <div className="card-head">
        <h1>{t('systemAdmins.title')}</h1>
        <button
          type="button"
          className="button-primary"
          onClick={() => {
            setDraft(EMPTY_DRAFT)
          }}
        >
          {t('systemAdmins.add')}
        </button>
      </div>
      <p className="hint">{t('systemAdmins.hint')}</p>
      {draft && (
        <FormDialog
          title={t('systemAdmins.add')}
          onClose={() => {
            setDraft(null)
          }}
        >
          <form className="dialog-form" onSubmit={add}>
            <label>
              {t('login.email')}
              <input
                type="email"
                value={draft.email}
                required
                onChange={(e) => {
                  setDraft({ ...draft, email: e.target.value })
                }}
              />
            </label>
            <label>
              {t('tenants.adminName')}
              <input
                value={draft.username}
                required
                onChange={(e) => {
                  setDraft({ ...draft, username: e.target.value })
                }}
              />
            </label>
            <label>
              {t('systemAdmins.role')}
              <select
                value={draft.role}
                onChange={(e) => {
                  setDraft({ ...draft, role: e.target.value as SystemRole })
                }}
              >
                {SYSTEM_ROLES.map((name) => (
                  <option key={name} value={name}>
                    {t(`systemAdmins.role.${name}`)}
                  </option>
                ))}
              </select>
            </label>
            <div className="dialog-actions">
              <button
                type="button"
                onClick={() => {
                  setDraft(null)
                }}
              >
                {t('common.cancel')}
              </button>
              <ActionButton type="submit" pending={saving}>
                {t('common.add')}
              </ActionButton>
            </div>
          </form>
        </FormDialog>
      )}
      <div className="table-scroll">
        <table>
          <thead>
            <tr>
              <th>{t('tenants.adminName')}</th>
              <th>{t('login.email')}</th>
              <th>{t('systemAdmins.role')}</th>
              <th>{t('common.actions')}</th>
            </tr>
          </thead>
          <tbody>
            {administrators.map((administrator) => (
              <tr key={administrator.id}>
                <th scope="row">{administrator.username}</th>
                <td>{administrator.email}</td>
                <td>{administrator.role ? t(`systemAdmins.role.${administrator.role}`) : ''}</td>
                <td className="row-actions">
                  {administrator.id !== user?.user_id && (
                    <ActionButton
                      type="button"
                      className="button-danger"
                      pending={pendingActionOf(administrator.id) === 'removal'}
                      onClick={() => {
                        void remove(administrator)
                      }}
                    >
                      {t('common.delete')}
                    </ActionButton>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  )
}

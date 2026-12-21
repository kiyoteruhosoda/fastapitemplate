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

interface Role {
  id: number
  name: string
  permissions: string[]
  /** Template shared by all tenants. Its content cannot be changed (ADR-0079 §3). */
  shared: boolean
}

interface Permission {
  id: number
  code: string
}

/** Operations that can run within a row (decides where the running marker shows). */
type RowAction = 'update' | 'removal'

export function RolesPage() {
  const { t } = useI18n()
  const { notify } = useToast()
  const reportError = useReportError()
  const [roles, setRoles] = useState<Role[]>([])
  const [permissions, setPermissions] = useState<Permission[]>([])
  // The name being added; null while the dialog is closed. Kept across the sign-in round trip
  // when the session expires (ADR-0104)
  const [name, setName] = useSessionDraft<string>('roles')
  const { pendingActionOf, runForRow } = usePendingRows<RowAction>()

  const reload = () => api.get<Role[]>('/api/admin/roles').then(setRoles)

  useEffect(() => {
    void reload().catch(reportError)
    void api
      .get<Permission[]>('/api/admin/permissions')
      .then(setPermissions)
      .catch(() => {
        setPermissions([])
      })
  }, [reportError])

  const [create, creating] = usePendingAction(async (e: SubmitEvent) => {
    e.preventDefault()
    if (!name?.trim()) return
    try {
      await api.post('/api/admin/roles', { name, permissions: [] })
      setName(null)
      await reload()
    } catch (err) {
      notify('error', t(errorMessageKey(err)))
    }
  })

  /** Update one row. Further operations on that row are not accepted until it finishes. */
  const runExclusively = (roleId: number, action: RowAction, request: () => Promise<unknown>) =>
    runForRow(roleId, action, async () => {
      try {
        await request()
        await reload()
      } catch (err) {
        notify('error', t(errorMessageKey(err)))
      }
    })

  const togglePermission = (role: Role, code: string) => {
    const next = role.permissions.includes(code)
      ? role.permissions.filter((c) => c !== code)
      : [...role.permissions, code]
    return runExclusively(role.id, 'update', () =>
      api.put(`/api/admin/roles/${role.id}`, { permissions: next }),
    )
  }

  const remove = (role: Role) =>
    runExclusively(role.id, 'removal', () => api.delete(`/api/admin/roles/${role.id}`))

  return (
    <div className="card">
      <div className="card-head">
        <h1>{t('roles.title')}</h1>
        <button
          type="button"
          className="button-primary"
          onClick={() => {
            setName('')
          }}
        >
          {t('roles.add')}
        </button>
      </div>
      {name !== null && (
        <FormDialog
          title={t('roles.add')}
          onClose={() => {
            setName(null)
          }}
        >
          <form className="dialog-form" onSubmit={create}>
            <label>
              {t('roles.name')}
              <input
                value={name}
                onChange={(e) => {
                  setName(e.target.value)
                }}
                required
              />
            </label>
            <p className="hint">{t('roles.addHint')}</p>
            <div className="dialog-actions">
              <button
                type="button"
                onClick={() => {
                  setName(null)
                }}
              >
                {t('common.cancel')}
              </button>
              <ActionButton type="submit" pending={creating}>
                {t('common.add')}
              </ActionButton>
            </div>
          </form>
        </FormDialog>
      )}
      <div className="table-scroll">
        <table className="matrix">
          <thead>
            <tr>
              <th>{t('roles.name')}</th>
              {/* Permission codes are long, so write them vertically (see the `.matrix` rules). */}
              {permissions.map((p) => (
                <th key={p.id} className="vertical">
                  <code>{p.code}</code>
                </th>
              ))}
              <th>{t('common.actions')}</th>
            </tr>
          </thead>
          <tbody>
            {roles.map((role) => {
              const rowAction = pendingActionOf(role.id)
              const busy = rowAction !== null
              return (
                <tr key={role.id}>
                  {/* Column that stays during horizontal scroll (fixed by `.matrix`). */}
                  <th scope="row">
                    {role.name}
                    {role.shared && <span className="hint"> {t('roles.shared')}</span>}
                  </th>
                  {permissions.map((p) => (
                    <td key={p.id}>
                      <input
                        type="checkbox"
                        aria-label={`${role.name}: ${p.code}`}
                        checked={role.permissions.includes(p.code)}
                        disabled={busy || role.shared}
                        onChange={() => {
                          void togglePermission(role, p.code)
                        }}
                      />
                    </td>
                  ))}
                  <td>
                    {!role.shared && (
                      <ActionButton
                        type="button"
                        className="button-danger"
                        pending={rowAction === 'removal'}
                        disabled={busy}
                        onClick={() => {
                          void remove(role)
                        }}
                      >
                        {t('common.delete')}
                      </ActionButton>
                    )}
                    {/* Toggling a checkbox shows no change on press, so mark the row. */}
                    {rowAction === 'update' && (
                      <span className="spinner" role="status" aria-label={t('common.processing')} />
                    )}
                  </td>
                </tr>
              )
            })}
          </tbody>
        </table>
      </div>
    </div>
  )
}

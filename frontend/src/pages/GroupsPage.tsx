/**
 * Group management (ADR-0081 §3. Requires `group:manage`).
 *
 * A group only bundles "who and who" and holds no permissions (permissions belong to roles).
 * Used as announcement recipients. Membership is edited in the dialog, choosing from active users.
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

interface Member {
  id: number
  username: string
  email: string
}

interface Group {
  id: number
  name: string
  description: string
  members: Member[]
}

/** Content being edited. New if there is no `id`. */
interface Draft {
  id: number | null
  name: string
  description: string
  memberIds: number[]
}

const EMPTY_DRAFT: Draft = { id: null, name: '', description: '', memberIds: [] }

export function GroupsPage() {
  const { t } = useI18n()
  const { notify } = useToast()
  const reportError = useReportError()
  const [groups, setGroups] = useState<Group[]>([])
  const [candidates, setCandidates] = useState<Member[]>([])
  // Kept across the sign-in round trip when the session expires (ADR-0104)
  const [draft, setDraft] = useSessionDraft<Draft>('groups')
  const { pendingActionOf, runForRow } = usePendingRows<'removal'>()

  const reload = () => api.get<Group[]>('/api/admin/groups').then(setGroups)

  useEffect(() => {
    void reload().catch(reportError)
    void api
      .get<Member[]>('/api/admin/groups/users')
      .then(setCandidates)
      .catch(() => {
        setCandidates([])
      })
  }, [reportError])

  const toggleMember = (id: number) => {
    setDraft((current) =>
      current === null
        ? current
        : {
            ...current,
            memberIds: current.memberIds.includes(id)
              ? current.memberIds.filter((m) => m !== id)
              : [...current.memberIds, id],
          },
    )
  }

  const [save, saving] = usePendingAction(async (e: SubmitEvent) => {
    e.preventDefault()
    if (draft === null) return
    const body = { name: draft.name, description: draft.description, member_ids: draft.memberIds }
    try {
      if (draft.id === null) await api.post('/api/admin/groups', body)
      else await api.put(`/api/admin/groups/${String(draft.id)}`, body)
      setDraft(null)
      await reload()
    } catch (err) {
      notify('error', t(errorMessageKey(err)))
    }
  })

  const remove = (group: Group) =>
    runForRow(group.id, 'removal', async () => {
      try {
        await api.delete(`/api/admin/groups/${String(group.id)}`)
        await reload()
      } catch (err) {
        notify('error', t(errorMessageKey(err)))
      }
    })

  // Suspended users are not offered as candidates, but are listed if already members so they
  // can be removed.
  const choices = draft
    ? [
        ...candidates,
        ...(groups.find((g) => g.id === draft.id)?.members ?? []).filter(
          (m) => !candidates.some((c) => c.id === m.id),
        ),
      ]
    : []

  return (
    <div className="card">
      <div className="card-head">
        <h1>{t('groups.title')}</h1>
        <button
          type="button"
          className="button-primary"
          onClick={() => {
            setDraft(EMPTY_DRAFT)
          }}
        >
          {t('groups.add')}
        </button>
      </div>
      <p className="hint">{t('groups.hint')}</p>
      {draft && (
        <FormDialog
          title={t(draft.id === null ? 'groups.add' : 'groups.edit')}
          onClose={() => {
            setDraft(null)
          }}
        >
          <form className="dialog-form" onSubmit={save}>
            <label>
              {t('groups.name')}
              <input
                value={draft.name}
                maxLength={100}
                required
                onChange={(e) => {
                  setDraft({ ...draft, name: e.target.value })
                }}
              />
            </label>
            <label>
              {t('groups.description')}
              <input
                value={draft.description}
                maxLength={255}
                onChange={(e) => {
                  setDraft({ ...draft, description: e.target.value })
                }}
              />
            </label>
            <fieldset className="chip-choice">
              <legend>{t('groups.members')}</legend>
              {choices.map((member) => (
                <label key={member.id} className="chip-option">
                  <input
                    type="checkbox"
                    checked={draft.memberIds.includes(member.id)}
                    onChange={() => {
                      toggleMember(member.id)
                    }}
                  />
                  {member.username}
                </label>
              ))}
            </fieldset>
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
                {t('common.save')}
              </ActionButton>
            </div>
          </form>
        </FormDialog>
      )}
      {groups.length === 0 ? (
        <p className="hint">{t('groups.empty')}</p>
      ) : (
        <div className="table-scroll">
          <table>
            <thead>
              <tr>
                <th>{t('groups.name')}</th>
                <th>{t('groups.description')}</th>
                <th>{t('groups.members')}</th>
                <th>{t('common.actions')}</th>
              </tr>
            </thead>
            <tbody>
              {groups.map((group) => {
                const removing = pendingActionOf(group.id) === 'removal'
                return (
                  <tr key={group.id}>
                    <th scope="row">{group.name}</th>
                    <td>{group.description}</td>
                    <td>
                      {group.members.length === 0
                        ? '—'
                        : group.members.map((m) => m.username).join(', ')}
                    </td>
                    <td className="row-actions">
                      <button
                        type="button"
                        disabled={removing}
                        onClick={() => {
                          setDraft({
                            id: group.id,
                            name: group.name,
                            description: group.description,
                            memberIds: group.members.map((m) => m.id),
                          })
                        }}
                      >
                        {t('common.edit')}
                      </button>
                      <ActionButton
                        type="button"
                        className="button-danger"
                        pending={removing}
                        onClick={() => {
                          void remove(group)
                        }}
                      >
                        {t('common.delete')}
                      </ActionButton>
                    </td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>
      )}
    </div>
  )
}

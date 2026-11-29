/**
 * One diagnostic report (ADR-0109): when and why it was sent, the build, the device and every log
 * line. People with `diagnostics:write` can delete it (recorded in the audit log).
 */
import { useEffect, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'

import { ActionButton } from '../components/ActionButton'
import { useToast } from '../components/ToastNotification'
import { usePendingAction } from '../hooks/usePendingAction'
import { useI18n } from '../i18n'
import { api, errorMessageKey } from '../services/api'
import { formatWithLocalZone } from '../services/localTime'
import { orEmpty } from '../services/logSearch'
import { useAuth } from '../store/AuthContext'
import { appVersionLabel } from './DiagnosticsPage'

interface LogLine {
  timestamp: string
  level: string
  message: string
  error: string | null
  stack_trace: string | null
}

interface DiagnosticReport {
  id: number
  report_id: string
  reason: string
  comment: string | null
  occurred_at: string
  received_at: string
  sender_user_id: number
  sender_name: string
  app: {
    name: string
    version: string
    build_number: string | null
    git_commit: string | null
    build_date: string | null
    flutter_version: string | null
    dart_version: string | null
    is_debug: boolean
  }
  device: {
    platform: string
    os_version: string | null
    model: string | null
    locale: string | null
    time_zone: string | null
  }
  installation_id: string | null
  logs: LogLine[]
}

const LIST_PATH = '/admin/diagnostics'

function LogDetail({ line }: { line: LogLine }) {
  const { t } = useI18n()
  if (line.error === null && line.stack_trace === null) return null
  return (
    <details>
      <summary>{t('diagnostics.showError')}</summary>
      <pre className="trace">
        {[line.error, line.stack_trace].filter((part) => part !== null).join('\n\n')}
      </pre>
    </details>
  )
}

function Facts({ rows }: { rows: [string, string][] }) {
  return (
    <table>
      <tbody>
        {rows.map(([label, value]) => (
          <tr key={label}>
            <th scope="row">{label}</th>
            <td>{value}</td>
          </tr>
        ))}
      </tbody>
    </table>
  )
}

export function DiagnosticReportPage() {
  const { t, locale } = useI18n()
  const { hasScope } = useAuth()
  const { notify } = useToast()
  const navigate = useNavigate()
  const { id = '' } = useParams<{ id: string }>()
  const [report, setReport] = useState<DiagnosticReport | null>(null)
  const [missing, setMissing] = useState(false)

  useEffect(() => {
    void api
      .get<DiagnosticReport>(`/api/admin/diagnostics/${encodeURIComponent(id)}`)
      .then(setReport)
      .catch(() => {
        setMissing(true)
      })
  }, [id])

  const [remove, removing] = usePendingAction(async () => {
    try {
      await api.delete(`/api/admin/diagnostics/${encodeURIComponent(id)}`)
      void navigate(LIST_PATH)
    } catch (err) {
      notify('error', t(errorMessageKey(err)))
    }
  })

  const back = <Link to={LIST_PATH}>{t('diagnostics.backToList')}</Link>
  if (missing) {
    return (
      <div className="card">
        <p className="hint">{t('error.diagnostic_report_not_found')}</p>
        {back}
      </div>
    )
  }
  if (report === null) return <p className="loading">{t('common.loading')}</p>

  const { app, device } = report
  return (
    <div className="card">
      <div className="card-head">
        <h1>{t('diagnostics.reportTitle', { id: report.id })}</h1>
        {hasScope('diagnostics:write') && (
          <ActionButton
            type="button"
            className="button-danger"
            pending={removing}
            onClick={() => {
              remove()
            }}
          >
            {t('common.delete')}
          </ActionButton>
        )}
      </div>
      {back}
      <h2>{t('diagnostics.summary')}</h2>
      <Facts
        rows={[
          [t('diagnostics.receivedAt'), formatWithLocalZone(report.received_at, locale)],
          [t('diagnostics.occurredAt'), formatWithLocalZone(report.occurred_at, locale)],
          [t('diagnostics.reason'), t(`diagnostics.reason.${report.reason}`)],
          [t('diagnostics.sender'), report.sender_name],
          [t('diagnostics.comment'), orEmpty(report.comment)],
          [t('diagnostics.reportId'), report.report_id],
        ]}
      />
      <h2>{t('diagnostics.app')}</h2>
      <Facts
        rows={[
          [t('diagnostics.appName'), app.name],
          [t('diagnostics.appVersion'), appVersionLabel(app.version, app.build_number)],
          [t('diagnostics.gitCommit'), orEmpty(app.git_commit)],
          [t('diagnostics.buildDate'), orEmpty(app.build_date)],
          [
            t('diagnostics.toolchain'),
            `${orEmpty(app.flutter_version)} / ${orEmpty(app.dart_version)}`,
          ],
          [t('diagnostics.debugBuild'), app.is_debug ? t('diagnostics.yes') : t('diagnostics.no')],
        ]}
      />
      <h2>{t('diagnostics.device')}</h2>
      <Facts
        rows={[
          [t('diagnostics.platform'), device.platform],
          [t('diagnostics.osVersion'), orEmpty(device.os_version)],
          [t('diagnostics.model'), orEmpty(device.model)],
          [t('diagnostics.locale'), orEmpty(device.locale)],
          [t('diagnostics.timeZone'), orEmpty(device.time_zone)],
          [t('diagnostics.installationId'), orEmpty(report.installation_id)],
        ]}
      />
      <h2>{t('diagnostics.logs', { count: report.logs.length })}</h2>
      {report.logs.length === 0 ? (
        <p className="hint">{t('diagnostics.noLogs')}</p>
      ) : (
        <div className="table-scroll">
          <table>
            <thead>
              <tr>
                <th>{t('diagnostics.time')}</th>
                <th>{t('logs.level')}</th>
                <th>{t('logs.message')}</th>
              </tr>
            </thead>
            <tbody>
              {report.logs.map((line, index) => (
                // Lines have no id; their order never changes on this page
                <tr key={index}>
                  <td className="timestamp">{formatWithLocalZone(line.timestamp, locale)}</td>
                  <td>
                    <span className={`level level-${line.level.toLowerCase()}`}>{line.level}</span>
                  </td>
                  <td>
                    {line.message}
                    <LogDetail line={line} />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  )
}

/**
 * Diagnostic reports sent by the apps in the quality improvement mode (ADR-0109). Newest first,
 * one row per report; the row's link opens the whole report (`/admin/diagnostics/:id`).
 *
 * Only reports of the viewer's own tenant are listed (the server filters them).
 */
import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'

import { useReportError } from '../hooks/useReportError'
import { useI18n } from '../i18n'
import { api } from '../services/api'
import { formatWithLocalZone } from '../services/localTime'
import { buildLogQuery, hasNextPage, orEmpty, pageRange } from '../services/logSearch'

export interface DiagnosticReportSummary {
  id: number
  report_id: string
  reason: string
  occurred_at: string
  received_at: string
  sender_user_id: number
  sender_name: string
  app_name: string
  app_version: string
  app_build_number: string | null
  device_platform: string
  comment: string | null
  log_count: number
}

interface DiagnosticReportPage {
  entries: DiagnosticReportSummary[]
  total: number
}

const PAGE_SIZE = 50
/** Length of the comment shown in the list (the whole comment is on the report's page) */
const COMMENT_HEAD_LENGTH = 60

/** First part of the comment, with an ellipsis when cut. */
export function commentHead(comment: string | null): string {
  if (comment === null || comment === '') return orEmpty(null)
  return comment.length > COMMENT_HEAD_LENGTH
    ? `${comment.slice(0, COMMENT_HEAD_LENGTH)}…`
    : comment
}

/** `1.20.3 (287)`, or just the version when there is no build number. */
export function appVersionLabel(version: string, buildNumber: string | null): string {
  return buildNumber === null ? version : `${version} (${buildNumber})`
}

export function DiagnosticsPage() {
  const { t, locale } = useI18n()
  const [reports, setReports] = useState<DiagnosticReportPage>({ entries: [], total: 0 })
  const [page, setPage] = useState(0)
  const reportError = useReportError()

  useEffect(() => {
    void api
      .get<DiagnosticReportPage>(`/api/admin/diagnostics${buildLogQuery({}, page, PAGE_SIZE)}`)
      .then(setReports)
      .catch(reportError)
  }, [page, reportError])

  const range = pageRange(reports.total, page, reports.entries.length, PAGE_SIZE)

  return (
    <div className="card">
      <h1>{t('diagnostics.title')}</h1>
      <p className="hint">{t('diagnostics.hint')}</p>
      {reports.entries.length === 0 ? (
        <p className="hint">{t('diagnostics.empty')}</p>
      ) : (
        <div className="table-scroll">
          <table>
            <thead>
              <tr>
                <th>{t('diagnostics.receivedAt')}</th>
                <th>{t('diagnostics.app')}</th>
                <th>{t('diagnostics.reason')}</th>
                <th>{t('diagnostics.sender')}</th>
                <th>{t('diagnostics.comment')}</th>
                <th />
              </tr>
            </thead>
            <tbody>
              {reports.entries.map((report) => (
                <tr key={report.id}>
                  <td className="timestamp">{formatWithLocalZone(report.received_at, locale)}</td>
                  <td>
                    {report.app_name} {appVersionLabel(report.app_version, report.app_build_number)}
                  </td>
                  <td>{t(`diagnostics.reason.${report.reason}`)}</td>
                  <td>{report.sender_name}</td>
                  <td>{commentHead(report.comment)}</td>
                  <td>
                    <Link to={`/admin/diagnostics/${String(report.id)}`}>
                      {t('diagnostics.open')}
                    </Link>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      <div className="pager">
        <button
          type="button"
          disabled={page === 0}
          onClick={() => {
            setPage(page - 1)
          }}
        >
          {t('audit.previous')}
        </button>
        <span>
          {t('items.range', { first: range.first, last: range.last, total: reports.total })}
        </span>
        <button
          type="button"
          disabled={!hasNextPage(reports.total, page, PAGE_SIZE)}
          onClick={() => {
            setPage(page + 1)
          }}
        >
          {t('audit.next')}
        </button>
      </div>
    </div>
  )
}

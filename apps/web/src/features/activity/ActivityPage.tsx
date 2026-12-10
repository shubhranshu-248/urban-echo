import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router'
import { useAppeal, useMe, useMyReports, type MyReport } from '../../api/hooks'
import { StatusBadge } from '../../components/StatusBadge'
import { formatDate } from '../../lib/format'

export function ActivityPage() {
  const { t } = useTranslation()
  const me = useMe().data
  const reports = useMyReports()
  if (!me) return null
  return (
    <section className="mx-auto max-w-3xl px-4 py-10">
      <h1 className="text-2xl font-semibold">{t('activity.title')}</h1>
      <p className="mt-2 text-navy-700">
        {t('activity.signedInAs', { name: me.display_name, role: t(`roles.${me.role}`) })}
      </p>

      <h2 className="mt-8 text-lg font-semibold">{t('activity.reportsTitle')}</h2>
      {reports.isPending && <p className="mt-3 text-sm">{t('common.loading')}</p>}
      {reports.isError && <p className="mt-3 text-sm text-amber-600">{t('common.error')}</p>}
      {reports.data?.length === 0 && (
        <div className="mt-3 rounded-xl border border-dashed border-navy-100 bg-white p-6 text-center text-navy-700">
          <p>{t('activity.empty')}</p>
          <Link to="/report" className="mt-3 inline-block underline">
            {t('activity.reportCta')}
          </Link>
        </div>
      )}
      <ul className="mt-3 space-y-2">
        {reports.data?.map((r) => (
          <li key={r.id} className="rounded-xl border border-navy-100 bg-white p-4">
            <Link to={`/issues/${r.issue_id}`} className="block">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="font-medium">
                  {r.issue_ref} · {r.issue_title}
                </span>
                <StatusBadge status={r.issue_status} />
              </div>
              <p className="mt-1 text-xs text-navy-700">
                {t(`observation.${r.observation_type}`)} · {formatDate(r.created_at)}
                {r.moderation_state === 'held' && (
                  <span className="text-amber-600"> · {t('issue.held')}</span>
                )}
                {r.moderation_state === 'unreviewed' && <span> · {t('issue.unreviewed')}</span>}
              </p>
              <p className="mt-2 line-clamp-2 text-sm">{r.description}</p>
            </Link>
            {r.moderation_state === 'rejected' && <AppealBox report={r} />}
          </li>
        ))}
      </ul>
    </section>
  )
}

function AppealBox({ report }: { report: MyReport }) {
  const { t } = useTranslation()
  const appeal = useAppeal()
  const [reason, setReason] = useState('')
  const [open, setOpen] = useState(false)
  return (
    <div className="mt-2 rounded-md bg-amber-50 p-2 text-sm">
      <p className="text-amber-600">
        {t('activity.rejected', {
          reason: report.moderation_reason ? t(`reasons.${report.moderation_reason}`) : '',
        })}
      </p>
      {report.appeal_outcome ? (
        <p>{t(`activity.appeal_${report.appeal_outcome}`)}</p>
      ) : report.appealed || appeal.isSuccess ? (
        <p>{t('activity.appealPending')}</p>
      ) : open ? (
        <form
          className="mt-1 flex flex-wrap gap-2"
          onSubmit={(e) => {
            e.preventDefault()
            appeal.mutate({ reportId: report.id, reason })
          }}
        >
          <input
            value={reason}
            onChange={(e) => setReason(e.target.value)}
            aria-label={t('activity.appealReason')}
            placeholder={t('activity.appealReason')}
            className="min-w-60 flex-1 rounded-md border border-navy-100 bg-white px-2 py-1"
          />
          <button
            type="submit"
            disabled={reason.trim().length < 10 || appeal.isPending}
            className="rounded-md bg-navy-900 px-3 py-1 text-white disabled:opacity-50"
          >
            {t('activity.appealSend')}
          </button>
        </form>
      ) : (
        <button type="button" className="underline" onClick={() => setOpen(true)}>
          {t('activity.appealCta')}
        </button>
      )}
    </div>
  )
}

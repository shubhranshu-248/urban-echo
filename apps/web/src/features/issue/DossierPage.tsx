import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, useParams } from 'react-router'
import { useCategories, useIssue } from '../../api/hooks'
import { priorityDetailText } from '../../lib/priority'
import { formatDate } from '../../lib/format'

/**
 * A printable record of one issue for a ward office, an RWA meeting or a reporter.
 * The browser's "Save as PDF" makes the file, so no PDF library ships to every visitor.
 * It shows exactly what the public issue page shows: no names, same location rules.
 */
export function DossierPage() {
  const { t } = useTranslation()
  const id = Number(useParams().id)
  const issue = useIssue(id)
  const categories = useCategories()
  const [generatedAt] = useState(() => new Date().toISOString())
  if (issue.isPending) return <p className="p-6">{t('common.loading')}</p>
  if (issue.isError) return <p className="p-6">{t('issue.notFound')}</p>
  const d = issue.data
  const cat = categories.data?.find((c) => c.id === d.category_id)
  const url = `${window.location.origin}/issues/${d.id}`
  const facts: [string, string][] = [
    [t('dossier.status'), t(`issueStatus.${d.status}`)],
    [t('dossier.category'), cat ? t(`category.${cat.slug}`, { defaultValue: cat.name }) : ''],
    [t('dossier.area'), d.area_name ?? '—'],
    [
      t('dossier.location'),
      `${d.point.lat.toFixed(5)}, ${d.point.lng.toFixed(5)}${d.approximate_location ? ` (${t('dossier.approximate')})` : ''}`,
    ],
    [t('dossier.firstReported'), formatDate(d.created_at)],
    [t('dossier.lastObserved'), formatDate(d.last_observed_at)],
    [t('dossier.reports'), String(d.report_count)],
    [t('dossier.scores'), t('dossier.scoresValue', { p: d.priority, s: d.severity, c: d.confidence })],
    [t('dossier.evidence'), d.evidence_levels.map((l) => t(`evidence.${l}`)).join(' · ')],
  ]

  return (
    <article className="mx-auto max-w-3xl bg-white px-8 py-8 text-sm print:max-w-none print:px-0 print:py-0">
      <div className="mb-6 flex justify-between gap-3 print:hidden">
        <Link to={`/issues/${d.id}`} className="underline">
          ← {t('dossier.back')}
        </Link>
        <button
          type="button"
          onClick={() => window.print()}
          className="rounded-md bg-navy-900 px-4 py-2 font-medium text-white"
        >
          {t('dossier.print')}
        </button>
      </div>

      <header className="border-b-2 border-navy-900 pb-3">
        <p className="text-xs uppercase tracking-widest text-navy-700">{t('dossier.kicker')}</p>
        <h1 className="mt-1 text-2xl font-semibold">
          {d.ref} · {d.title}
        </h1>
        <p className="mt-1 text-xs text-navy-700">
          {t('dossier.generated', { when: formatDate(generatedAt) })} · {url}
        </p>
        {d.synthetic && <p className="mt-2 font-medium text-amber-600">{t('dossier.synthetic')}</p>}
      </header>

      <table className="mt-4 w-full">
        <tbody>
          {facts.map(([k, v]) => (
            <tr key={k} className="border-b border-navy-100">
              <th scope="row" className="w-44 py-1.5 pr-3 text-left align-top font-medium">
                {k}
              </th>
              <td className="py-1.5">{v}</td>
            </tr>
          ))}
        </tbody>
      </table>

      <h2 className="mt-6 text-base font-semibold">{t('dossier.whyPriority')}</h2>
      <ul className="mt-1 list-disc pl-5">
        {d.priority_parts.map((p) => (
          <li key={p.key}>
            {t(`priority.part.${p.key}`, { defaultValue: p.key })}: +{p.points}
            {(() => {
              const why = priorityDetailText(p, t)
              return why ? ` (${why})` : ''
            })()}
          </li>
        ))}
      </ul>

      {d.resolution && (
        <>
          <h2 className="mt-6 text-base font-semibold">{t('dossier.fix')}</h2>
          <p className="mt-1">
            {t(`resolution.outcome.${d.resolution.outcome}`)} · {formatDate(d.resolution.submitted_at)} ·{' '}
            {d.resolution.note}
          </p>
          {d.watch_until && <p>{t('dossier.watchUntil', { when: formatDate(d.watch_until) })}</p>}
        </>
      )}

      <h2 className="mt-6 text-base font-semibold">
        {t('dossier.observations', { count: d.reports.length })}
      </h2>
      <ol className="mt-1 space-y-1">
        {d.reports.map((r) => (
          <li key={r.id} className="break-inside-avoid">
            <span className="font-medium">{formatDate(r.created_at)}</span> ·{' '}
            {t(`observation.${r.observation_type}`)}: {r.description ?? t('issue.noDescription')}
            {r.photos.length > 0 && ` (${t('dossier.photos', { count: r.photos.length })})`}
          </li>
        ))}
      </ol>

      <h2 className="mt-6 text-base font-semibold">{t('issue.timelineTitle')}</h2>
      <table className="mt-1 w-full">
        <tbody>
          {d.timeline.map((e, i) => (
            <tr key={i} className="break-inside-avoid border-b border-navy-100 align-top">
              <td className="w-40 py-1 pr-3 text-xs text-navy-700">{formatDate(e.created_at)}</td>
              <td className="py-1">
                {t(`issue.event.${e.type.replace('.', '_')}`, {
                  defaultValue: e.type,
                  ref: typeof e.data.ref === 'string' ? e.data.ref : '',
                  from: e.from_status ? t(`issueStatus.${e.from_status}`) : '',
                  to: e.to_status ? t(`issueStatus.${e.to_status}`) : '',
                })}
                {e.actor_role && (
                  <span className="text-navy-700">
                    {' '}
                    · {t(`roles.${e.actor_role}`, { defaultValue: e.actor_role })}
                  </span>
                )}
                {e.reason && <span className="text-navy-700"> · {e.reason}</span>}
              </td>
            </tr>
          ))}
        </tbody>
      </table>

      <footer className="mt-8 border-t border-navy-100 pt-3 text-xs text-navy-700">
        {t('dossier.footer')}
      </footer>
    </article>
  )
}

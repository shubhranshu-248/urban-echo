import { useTranslation } from 'react-i18next'
import { Link, useParams } from 'react-router'
import { ApiError } from '../../api/client'
import {
  useCategories,
  useFollow,
  useIssue,
  useMe,
  useIssueSummary,
  type IssueDetail,
  type IssueSummary,
} from '../../api/hooks'
import { PriorityBreakdown } from '../../components/PriorityBreakdown'
import { NotesSection, ResolutionCard, StaffPanel, WatchBanner } from './IssueLifecycle'
import { ScoreBar } from '../../components/ScoreBar'
import { EvidenceLevels, IssueChips, StatusBadge } from '../../components/StatusBadge'
import { formatDate, relativeTime } from '../../lib/format'
import { formatDistance } from '../../lib/geo'

export function IssuePage() {
  const { t } = useTranslation()
  const id = Number(useParams().id)
  const issue = useIssue(id)
  const summary = useIssueSummary(id)
  const categories = useCategories()

  if (issue.isPending) return <IssueSkeleton summary={summary} />
  if (issue.isError) {
    const missing = issue.error instanceof ApiError && issue.error.status === 404
    return (
      <section className="mx-auto max-w-3xl px-4 py-10">
        <p className="text-navy-700">{missing ? t('issue.notFound') : t('common.error')}</p>
        <Link to="/" className="mt-4 inline-block underline">
          {t('issue.back')}
        </Link>
      </section>
    )
  }
  const d = issue.data
  const cat = categories.data?.find((c) => c.id === d.category_id)
  const hazardLabel = (key: string) =>
    cat?.hazard_flags.find((h) => h.key === key)?.label ?? key.replaceAll('_', ' ')

  return (
    <article className="mx-auto max-w-5xl px-4 py-8">
      <Link to="/" className="text-sm underline">
        ← {t('issue.back')}
      </Link>
      <header className="mt-3 flex flex-wrap items-start justify-between gap-4">
        <div>
          <p className="text-sm text-navy-700">
            {d.ref} · {cat ? t(`category.${cat.slug}`, { defaultValue: cat.name }) : ''}
            {d.area_name ? ` · ${d.area_name}` : ''}
          </p>
          <h1 className="mt-1 text-2xl font-semibold tracking-tight">{d.title}</h1>
          <p className="mt-1 text-sm text-navy-700">
            {t('issue.firstReported', { when: relativeTime(d.created_at) })} ·{' '}
            {t('issue.lastObserved', { when: relativeTime(d.last_observed_at) })}
          </p>
        </div>
        <div className="flex flex-col items-end gap-2">
          <StatusBadge status={d.status} />
          <FollowButton issue={d} />
          <Link to={`/issues/${d.id}/dossier`} className="text-sm underline">
            {t('dossier.open')}
          </Link>
          <Link
            to={`/report?issue=${d.id}`}
            className="rounded-md bg-navy-900 px-4 py-2 text-sm font-medium text-white hover:bg-navy-800"
          >
            {t('issue.addObservation')}
          </Link>
        </div>
      </header>

      <div className="mt-4 flex flex-wrap gap-1.5">
        <IssueChips synthetic={d.synthetic} recurrences={d.recurrence_count} />
        <EvidenceLevels levels={d.evidence_levels} />
      </div>
      {d.approximate_location && <p className="mt-2 text-xs text-navy-700">{t('issue.approximate')}</p>}
      <div className="mt-3">
        <WatchBanner issue={d} />
      </div>

      <div className="mt-6 grid gap-6 md:grid-cols-[3fr_2fr]">
        <div className="space-y-6">
          <StaffPanel issue={d} />
          <ResolutionCard issue={d} />
          {d.links.length > 0 && <Links issue={d} />}
          <Reports issue={d} />
          <NotesSection issue={d} />
          <Timeline issue={d} />
        </div>
        <aside
          data-tour="scores"
          className="space-y-5 rounded-xl border border-navy-100 bg-white p-5"
          aria-labelledby="scores"
        >
          <h2 id="scores" className="font-semibold">
            {t('issue.scoresTitle')}
          </h2>
          <PriorityBreakdown value={d.priority} parts={d.priority_parts} hints={d.priority_hints} />
          <ScoreBar
            label={t('score.severity')}
            value={d.severity}
            parts={d.severity_parts}
            hint={t('score.severityHint')}
          />
          <ScoreBar
            label={t('score.confidence')}
            value={d.confidence}
            parts={d.confidence_parts}
            hint={t('score.confidenceHint')}
          />
          {d.hazard_flags.length > 0 && (
            <div>
              <h3 className="text-sm font-medium">{t('issue.hazards')}</h3>
              <ul className="mt-1 flex flex-wrap gap-1.5">
                {d.hazard_flags.map((h) => (
                  <li key={h} className="rounded bg-amber-50 px-1.5 py-0.5 text-xs text-amber-600">
                    ⚠ {hazardLabel(h)}
                  </li>
                ))}
              </ul>
            </div>
          )}
        </aside>
      </div>
    </article>
  )
}

function Links({ issue }: { issue: IssueDetail }) {
  const { t } = useTranslation()
  return (
    <section aria-labelledby="links">
      <h2 id="links" className="font-semibold">
        {t('links.title')}
      </h2>
      <ul className="mt-2 space-y-2">
        {issue.links.map((l) => (
          <li
            key={`${l.type}-${l.direction}-${l.issue_id}`}
            className="flex flex-wrap items-center gap-2 rounded-xl border border-navy-100 bg-white p-3 text-sm"
          >
            <span className="text-navy-700">{t(`links.${l.type}_${l.direction}`)}</span>
            <Link to={`/issues/${l.issue_id}`} className="font-medium underline">
              {l.ref}: {l.title}
            </Link>
            <StatusBadge status={l.status} />
          </li>
        ))}
      </ul>
    </section>
  )
}

function Reports({ issue }: { issue: IssueDetail }) {
  const { t } = useTranslation()
  return (
    <section aria-labelledby="reports" data-tour="reports">
      <h2 id="reports" className="font-semibold">
        {t('issue.reportsTitle')} ({issue.reports.length})
      </h2>
      <ul className="mt-2 space-y-3">
        {issue.reports.map((r) => (
          <li key={r.id} className="rounded-xl border border-navy-100 bg-white p-4">
            <div className="flex flex-wrap items-center gap-2 text-xs text-navy-700">
              <span className="font-medium text-navy-900">{t(`observation.${r.observation_type}`)}</span>
              <time dateTime={r.created_at}>{formatDate(r.created_at)}</time>
              {r.is_mine && (
                <span className="rounded bg-teal-50 px-1.5 text-teal-600">{t('issue.yours')}</span>
              )}
              {r.moderation_state === 'unreviewed' && (
                <span className="rounded border border-dashed border-amber-600/50 px-1.5 text-amber-600">
                  {t('issue.unreviewed')}
                </span>
              )}
              {r.moderation_state === 'held' && <span className="text-amber-600">{t('issue.held')}</span>}
            </div>
            <p className="mt-2 whitespace-pre-line">{r.description ?? t('issue.noDescription')}</p>
            {r.photos.length > 0 && (
              <ul className="mt-3 grid grid-cols-2 gap-2 sm:grid-cols-3">
                {r.photos.map((p) => (
                  <li key={p.id}>
                    <a href={p.url} target="_blank" rel="noreferrer">
                      <img
                        src={p.url}
                        alt={t('issue.photoAlt')}
                        width={p.width}
                        height={p.height}
                        loading="lazy"
                        className="aspect-[4/3] w-full rounded-md object-cover"
                      />
                    </a>
                    <PhotoProvenance prov={p.provenance} />
                  </li>
                ))}
              </ul>
            )}
          </li>
        ))}
      </ul>
    </section>
  )
}

function PhotoProvenance({ prov }: { prov: Record<string, unknown> }) {
  const { t } = useTranslation()
  const distance = typeof prov.distance_m === 'number' ? prov.distance_m : null
  const age = typeof prov.age_days === 'number' ? prov.age_days : null
  if (distance === null && age === null)
    return <p className="mt-1 text-xs text-navy-700">{t('evidence.photoNoMeta')}</p>
  return (
    <p className="mt-1 text-xs text-navy-700">
      {distance !== null && t('evidence.photoNear', { distance: formatDistance(distance) })}
      {distance !== null && age !== null && ', '}
      {age !== null && t('evidence.photoAge', { count: Math.round(age) })}
    </p>
  )
}

function Timeline({ issue }: { issue: IssueDetail }) {
  const { t } = useTranslation()
  return (
    <section aria-labelledby="timeline" data-tour="timeline">
      <h2 id="timeline" className="font-semibold">
        {t('issue.timelineTitle')}
      </h2>
      <ol className="mt-2 border-l-2 border-navy-100 pl-4">
        {issue.timeline.map((e, i) => (
          <li key={i} className="relative pb-3 text-sm">
            <span
              className="absolute top-1.5 -left-[1.4rem] h-2.5 w-2.5 rounded-full bg-navy-700"
              aria-hidden="true"
            />
            <p>
              {t(`issue.event.${e.type.replace('.', '_')}`, {
                defaultValue: e.type,
                ref: typeof e.data.ref === 'string' ? e.data.ref : '',
                from: e.from_status ? t(`issueStatus.${e.from_status}`) : '',
                to: e.to_status ? t(`issueStatus.${e.to_status}`) : '',
              })}
              {e.reason && <span className="text-navy-700"> · {e.reason}</span>}
            </p>
            <time dateTime={e.created_at} className="text-xs text-navy-700">
              {formatDate(e.created_at)}
            </time>
          </li>
        ))}
      </ol>
    </section>
  )
}

/** Paints what the map list already knows while the full history loads. */
function IssueSkeleton({ summary }: { summary?: IssueSummary }) {
  const { t } = useTranslation()
  return (
    <article className="mx-auto max-w-5xl px-4 py-8" aria-busy="true">
      <Link to="/" className="text-sm underline">
        ← {t('issue.back')}
      </Link>
      <header className="mt-3 flex flex-wrap items-start justify-between gap-4">
        <div>
          {summary ? (
            <>
              <p className="text-sm text-navy-700">{summary.ref}</p>
              <h1 className="mt-1 text-2xl font-semibold tracking-tight">{summary.title}</h1>
            </>
          ) : (
            <div className="h-8 w-72 animate-pulse rounded bg-navy-50" />
          )}
          <p className="mt-2 text-sm text-navy-700">{t('common.loading')}</p>
        </div>
        {summary && <StatusBadge status={summary.status} />}
      </header>
      <div className="mt-6 grid gap-6 md:grid-cols-[3fr_2fr]">
        <div className="space-y-3">
          {[0, 1, 2].map((n) => (
            <div key={n} className="h-24 animate-pulse rounded-xl bg-navy-50" />
          ))}
        </div>
        <div className="h-64 animate-pulse rounded-xl bg-navy-50" />
      </div>
    </article>
  )
}

function FollowButton({ issue }: { issue: IssueDetail }) {
  const { t } = useTranslation()
  const me = useMe()
  const follow = useFollow(issue.id)
  const count = t('follow.followers', { count: issue.followers })
  if (!me.data)
    return (
      <Link to="/login" className="text-sm text-navy-700 underline" title={count}>
        {t('follow.signIn')}
      </Link>
    )
  return (
    <span className="flex items-center gap-2 text-xs text-navy-700">
      <span>{count}</span>
      <button
        type="button"
        aria-pressed={issue.following}
        title={t('follow.hint')}
        onClick={() => follow.mutate(!issue.following)}
        className={`rounded-md border px-3 py-1.5 text-sm font-medium ${
          issue.following
            ? 'border-teal-600 bg-teal-50 text-teal-600'
            : 'border-navy-100 bg-white text-navy-900 hover:bg-navy-50'
        }`}
      >
        {issue.following ? `✓ ${t('follow.following')}` : t('follow.follow')}
      </button>
    </span>
  )
}

import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, useNavigate, useParams } from 'react-router'
import {
  useCategoryLabel,
  useCircle,
  useLeaveCircle,
  useRotateCode,
  type CircleDetail,
} from '../../api/hooks'
import { StatusBadge } from '../../components/StatusBadge'
import { formatDistance } from '../../lib/geo'
import { duration, SLA_ICON } from '../../lib/sla'

/** A circle's home: what is open nearby, and the fix-check walk. Members only. */
export function CirclePage() {
  const { t } = useTranslation()
  const id = Number(useParams().id)
  const circle = useCircle(id)
  if (circle.isPending) return <p className="mx-auto max-w-4xl px-4 py-10">{t('common.loading')}</p>
  if (circle.isError)
    return (
      <section className="mx-auto max-w-4xl px-4 py-10">
        <p className="text-navy-700">{t('circles.notFound')}</p>
        <Link to="/circles" className="mt-3 inline-block underline">
          {t('circles.back')}
        </Link>
      </section>
    )
  const c = circle.data
  return (
    <section className="mx-auto max-w-4xl px-4 py-8">
      <Link to="/circles" className="text-sm underline">
        ← {t('circles.back')}
      </Link>
      <header className="mt-3">
        <h1 className="text-2xl font-semibold">{c.name}</h1>
        <p className="mt-1 text-sm text-navy-700">
          {t(`circles.${c.role}`)} · {t('circles.members', { count: c.members })} ·{' '}
          {t('circles.radius', { m: c.radius_m })}
          {c.synthetic && (
            <span className="ml-2 rounded border border-dashed border-amber-600 px-1 text-xs text-amber-600">
              {t('circles.demoLabel')}
            </span>
          )}
        </p>
        {c.description && <p className="mt-2 text-navy-700">{c.description}</p>}
      </header>

      <dl className="mt-6 grid grid-cols-3 gap-3">
        <Tile label={t('circles.tilesOpen')} value={c.open_issues} />
        <Tile label={t('circles.tilesOverdue')} value={c.overdue} />
        <Tile label={t('circles.tilesChecks')} value={c.walk.filter((s) => s.challenge_open).length} />
      </dl>

      <Walk circle={c} />
      <TopOpen circle={c} />
      <Invite circle={c} />
    </section>
  )
}

function Tile({ label, value }: { label: string; value: number }) {
  return (
    <div className="flex flex-col-reverse rounded-xl border border-navy-100 bg-white p-3">
      <dt className="text-xs text-navy-700">{label}</dt>
      <dd className="text-2xl font-semibold">{value}</dd>
    </div>
  )
}

function Walk({ circle }: { circle: CircleDetail }) {
  const { t } = useTranslation()
  const label = useCategoryLabel()
  const [now] = useState(() => Date.now())
  const stops = circle.walk
  const maps =
    stops.length > 0
      ? `https://www.google.com/maps/dir/?api=1&travelmode=walking&origin=${circle.lat},${circle.lng}` +
        `&destination=${stops.at(-1)!.lat},${stops.at(-1)!.lng}` +
        (stops.length > 1
          ? `&waypoints=${stops
              .slice(0, -1)
              .map((s) => `${s.lat},${s.lng}`)
              .join('|')}`
          : '')
      : null
  return (
    <section className="mt-8" aria-labelledby="walk">
      <div className="flex flex-wrap items-end justify-between gap-2">
        <h2 id="walk" className="text-lg font-semibold">
          {t('circles.walkTitle')}
        </h2>
        {maps && (
          <a
            href={maps}
            target="_blank"
            rel="noreferrer"
            className="text-sm font-medium text-teal-600 underline"
          >
            {t('circles.walkMaps')} ↗
          </a>
        )}
      </div>
      <p className="mt-1 text-sm text-navy-700">{t('circles.walkIntro')}</p>
      {stops.length === 0 && <p className="mt-3 text-sm text-navy-700">{t('circles.walkEmpty')}</p>}
      <ol className="mt-3 space-y-2">
        {stops.map((s, n) => {
          const left = new Date(s.challenge_until).getTime() - now
          return (
            <li key={s.issue_id} className="flex gap-3 rounded-xl border border-navy-100 bg-white p-3">
              <span
                aria-hidden="true"
                className="flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-navy-900 text-sm font-semibold text-white"
              >
                {n + 1}
              </span>
              <div className="min-w-0 flex-1">
                <Link to={`/issues/${s.issue_id}`} className="font-medium hover:underline">
                  {s.title}
                </Link>
                <p className="text-xs text-navy-700">
                  {s.ref} · {label(s.category_slug)} ·{' '}
                  {n === 0
                    ? t('circles.fromStart', { distance: formatDistance(s.from_previous_m) })
                    : t('circles.fromPrevious', { distance: formatDistance(s.from_previous_m) })}
                </p>
                <p className="text-xs">
                  {s.challenge_open
                    ? t('circles.challengeLeft', { time: duration(left) })
                    : t('circles.challengeClosed')}
                </p>
                <div className="mt-2 flex flex-wrap gap-2 text-sm">
                  <Link
                    to={`/report?issue=${s.issue_id}&obs=looks_fixed`}
                    className="rounded-md border border-teal-600 px-3 py-1 text-teal-600"
                  >
                    ✓ {t('circles.looksFixed')}
                  </Link>
                  <Link
                    to={`/report?issue=${s.issue_id}&obs=still_present`}
                    className="rounded-md border border-amber-600 px-3 py-1 text-amber-600"
                  >
                    ✗ {t('circles.stillThere')}
                  </Link>
                </div>
              </div>
            </li>
          )
        })}
      </ol>
    </section>
  )
}

function TopOpen({ circle }: { circle: CircleDetail }) {
  const { t } = useTranslation()
  if (circle.top_open.length === 0) return null
  return (
    <section className="mt-8" aria-labelledby="top">
      <h2 id="top" className="text-lg font-semibold">
        {t('circles.topTitle')}
      </h2>
      <ul className="mt-3 divide-y divide-navy-100 rounded-xl border border-navy-100 bg-white">
        {circle.top_open.map(({ issue: i, sla_state }) => (
          <li key={i.id} className="flex items-start justify-between gap-3 p-3">
            <span className="min-w-0">
              <Link to={`/issues/${i.id}`} className="block truncate font-medium hover:underline">
                {i.title}
              </Link>
              <span className="text-xs text-navy-700">
                {i.ref} · {t('priority.value', { value: i.priority })}
                {sla_state === 'breached' && (
                  <span className="ml-1 text-amber-600">
                    · <span aria-hidden="true">{SLA_ICON.breached}</span> {t('board.breached')}
                  </span>
                )}
              </span>
            </span>
            <StatusBadge status={i.status} />
          </li>
        ))}
      </ul>
    </section>
  )
}

function Invite({ circle }: { circle: CircleDetail }) {
  const { t } = useTranslation()
  const rotate = useRotateCode(circle.id)
  const leave = useLeaveCircle()
  const navigate = useNavigate()
  const [copied, setCopied] = useState(false)
  const link = `${window.location.origin}/circles/join?code=${circle.invite_code}`
  return (
    <section className="mt-8 rounded-xl border border-navy-100 bg-white p-4" aria-labelledby="invite">
      <h2 id="invite" className="font-semibold">
        {t('circles.invite')}
      </h2>
      <p className="mt-1 text-sm text-navy-700">{t('circles.inviteHint')}</p>
      <p className="mt-3 font-mono text-xl tracking-widest">{circle.invite_code}</p>
      <div className="mt-3 flex flex-wrap gap-2 text-sm">
        <button
          type="button"
          onClick={() =>
            void navigator.clipboard?.writeText(link).then(() => {
              setCopied(true)
              window.setTimeout(() => setCopied(false), 2000)
            })
          }
          className="rounded-md bg-navy-900 px-3 py-1.5 font-medium text-white"
        >
          <span aria-live="polite">{copied ? t('circles.copied') : t('circles.copyLink')}</span>
        </button>
        {circle.role === 'organiser' && (
          <button
            type="button"
            disabled={rotate.isPending}
            onClick={() => rotate.mutate(undefined)}
            className="rounded-md border border-navy-100 px-3 py-1.5"
          >
            {t('circles.rotate')}
          </button>
        )}
        <button
          type="button"
          disabled={leave.isPending}
          onClick={() => leave.mutate(circle.id, { onSuccess: () => void navigate('/circles') })}
          className="ml-auto rounded-md border border-navy-100 px-3 py-1.5 text-amber-600"
        >
          {t('circles.leave')}
        </button>
      </div>
    </section>
  )
}

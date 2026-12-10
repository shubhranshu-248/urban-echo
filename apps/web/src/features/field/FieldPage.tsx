import { lazy, Suspense, useMemo, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, useNavigate } from 'react-router'
import { ApiError } from '../../api/client'
import { useBoard, useCategoryLabel, useIssue, useMe, useTransition, type BoardItem } from '../../api/hooks'
import { SlaChip } from '../../components/SlaChip'
import { StatusBadge } from '../../components/StatusBadge'
import { formatDistance } from '../../lib/geo'
import { haversine, urgency } from '../../lib/sla'
import { ResolutionForm } from '../issue/IssueLifecycle'

const IssueMap = lazy(() => import('../../components/IssueMap').then((m) => ({ default: m.IssueMap })))

type Point = { lat: number; lng: number }

/**
 * The field crew's phone view: today's jobs, nearest first once location is shared,
 * with directions, the residents' own photos as "before", and the fix form.
 */
export function FieldPage() {
  const { t } = useTranslation()
  const me = useMe().data
  const crew = me?.role === 'resolver'
  const [all, setAll] = useState(!crew)
  const board = useBoard(!all)
  const navigate = useNavigate()
  const [here, setHere] = useState<Point | null>(null)
  const [locating, setLocating] = useState(false)
  const [open, setOpen] = useState<number | null>(null)
  const [now] = useState(() => Date.now())

  const jobs = useMemo(() => {
    const list = (board.data?.items ?? []).filter((i) => i.sla.stage !== 'acknowledge')
    const dist = (i: BoardItem) => (here ? haversine(here, i.issue.point) : 0)
    return [...list].sort((a, b) => (here ? dist(a) - dist(b) : urgency(a.sla, now) - urgency(b.sla, now)))
  }, [board.data, here, now])

  function locate() {
    if (!navigator.geolocation) return
    setLocating(true)
    navigator.geolocation.getCurrentPosition(
      (p) => {
        setLocating(false)
        setHere({ lat: p.coords.latitude, lng: p.coords.longitude })
      },
      () => setLocating(false),
      { enableHighAccuracy: true, timeout: 10_000 },
    )
  }

  return (
    <section className="mx-auto max-w-2xl px-4 py-6">
      <h1 className="text-2xl font-semibold">{t('field.title')}</h1>
      <p className="mt-1 text-sm text-navy-700">{t('field.intro')}</p>
      <div className="mt-3 flex flex-wrap items-center gap-2 text-sm">
        <button
          type="button"
          onClick={locate}
          disabled={locating}
          className="rounded-md border border-navy-100 bg-white px-3 py-1.5 hover:bg-navy-50"
        >
          {locating ? t('field.locating') : t('field.useLocation')}
        </button>
        {crew && (
          <label className="flex items-center gap-2">
            <input type="checkbox" checked={all} onChange={(e) => setAll(e.target.checked)} />
            {t('field.allJobs')}
          </label>
        )}
        <span className="ml-auto text-navy-700">{t('board.shown', { count: jobs.length })}</span>
      </div>

      {jobs.length > 0 && (
        <Suspense fallback={<div className="mt-4 h-56 animate-pulse rounded-xl bg-navy-50" />}>
          <IssueMap
            issues={jobs.map((j) => j.issue)}
            onSelect={(id) => void navigate(`/issues/${id}`)}
            className="mt-4 h-56 w-full rounded-xl"
          />
        </Suspense>
      )}

      {board.isPending && <p className="mt-4">{t('common.loading')}</p>}
      {board.data && jobs.length === 0 && <p className="mt-6 text-navy-700">{t('field.empty')}</p>}
      <ul className="mt-4 space-y-3">
        {jobs.map((j) => (
          <Job
            key={j.issue.id}
            job={j}
            now={now}
            distance={here ? haversine(here, j.issue.point) : null}
            open={open === j.issue.id}
            onToggle={() => setOpen(open === j.issue.id ? null : j.issue.id)}
          />
        ))}
      </ul>
    </section>
  )
}

function Job({
  job,
  now,
  distance,
  open,
  onToggle,
}: {
  job: BoardItem
  now: number
  distance: number | null
  open: boolean
  onToggle: () => void
}) {
  const { t } = useTranslation()
  const catLabel = useCategoryLabel()
  const i = job.issue
  const directions = `https://www.google.com/maps/dir/?api=1&destination=${i.point.lat},${i.point.lng}`
  return (
    <li className="rounded-xl border border-navy-100 bg-white">
      <button type="button" onClick={onToggle} aria-expanded={open} className="w-full p-3 text-left">
        <span className="flex items-start justify-between gap-2">
          <span className="min-w-0">
            <span className="block font-medium">{i.title}</span>
            <span className="text-xs text-navy-700">
              {i.ref} · {catLabel(i.category_slug)}
              {distance !== null && ` · ${t('field.away', { distance: formatDistance(distance) })}`}
            </span>
          </span>
          <StatusBadge status={i.status} />
        </span>
        <span className="mt-2 block">
          <SlaChip sla={job.sla} now={now} />
        </span>
      </button>
      {open && <JobDetail job={job} directions={directions} onDone={onToggle} />}
    </li>
  )
}

function JobDetail({ job, directions, onDone }: { job: BoardItem; directions: string; onDone: () => void }) {
  const { t } = useTranslation()
  const issue = useIssue(job.issue.id)
  const start = useTransition(job.issue.id)
  const [sent, setSent] = useState(false)
  const d = issue.data
  const photos = d?.reports.flatMap((r) => r.photos) ?? []
  const canStart = d?.permissions.actions.some((a) => a.name === 'start_work')
  return (
    <div className="space-y-3 border-t border-navy-100 p-3">
      <div className="flex flex-wrap gap-2 text-sm">
        <a
          href={directions}
          target="_blank"
          rel="noreferrer"
          className="rounded-md bg-navy-900 px-3 py-1.5 font-medium text-white"
        >
          {t('field.directions')} ↗
        </a>
        <Link to={`/issues/${job.issue.id}`} className="rounded-md border border-navy-100 px-3 py-1.5">
          {t('field.open')}
        </Link>
        {canStart && (
          <button
            type="button"
            disabled={start.isPending}
            onClick={() => start.mutate({ action: 'start_work' })}
            className="rounded-md border border-teal-600 px-3 py-1.5 text-teal-600"
          >
            {t('actions.start_work')}
          </button>
        )}
      </div>
      {start.error && (
        <p className="text-sm text-amber-600">
          {start.error instanceof ApiError ? start.error.message : t('common.error')}
        </p>
      )}
      <div>
        <h3 className="text-sm font-semibold">{t('field.before')}</h3>
        {issue.isPending ? (
          <p className="text-sm">{t('common.loading')}</p>
        ) : photos.length ? (
          <div className="mt-1 flex gap-2 overflow-x-auto">
            {photos.map((p) => (
              <img key={p.id} src={p.url} alt="" className="h-20 w-20 shrink-0 rounded object-cover" />
            ))}
          </div>
        ) : (
          <p className="text-sm text-navy-700">{t('field.noPhotos')}</p>
        )}
        {d?.reports[0]?.description && (
          <p className="mt-1 text-sm italic text-navy-700">“{d.reports[0].description}”</p>
        )}
      </div>
      {sent ? (
        <p role="status" className="rounded-md bg-teal-50 p-2 text-sm text-teal-600">
          {t('field.sent')}
        </p>
      ) : (
        d?.permissions.can_submit_resolution && (
          <ResolutionForm
            issueId={job.issue.id}
            camera
            onDone={() => {
              setSent(true)
              window.setTimeout(onDone, 2500)
            }}
          />
        )
      )}
    </div>
  )
}

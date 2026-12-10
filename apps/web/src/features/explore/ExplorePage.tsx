import { lazy, Suspense, useDeferredValue, useEffect, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, useNavigate, useSearchParams } from 'react-router'
import {
  useCategories,
  useIssues,
  usePrefetchIssue,
  type IssueFilters,
  type IssueSummary,
} from '../../api/hooks'
import { EvidenceLevels, IssueChips, StatusBadge } from '../../components/StatusBadge'
import { relativeTime } from '../../lib/format'
import { Hero } from './Hero'

// MapLibre is large; load it only when a map is on screen.
const IssueMap = lazy(() => import('../../components/IssueMap').then((m) => ({ default: m.IssueMap })))

const LOOP = ['observe', 'connect', 'understand', 'verify'] as const
const STATUSES = ['open', 'resolved', 'all'] as const
const STATUS_LABEL = {
  open: 'explore.statusOpen',
  resolved: 'explore.statusResolved',
  all: 'explore.statusAll',
}

export function ExplorePage() {
  const { t } = useTranslation()
  const navigate = useNavigate()
  const [params, setParams] = useSearchParams()
  const categories = useCategories()
  const [q, setQ] = useState(params.get('q') ?? '')
  // Search filters the cached list as you type; the URL catches up without a reload.
  const liveQ = useDeferredValue(q.trim())

  const rawStatus = params.get('status') ?? 'open'
  const filters: IssueFilters = {
    status: (STATUSES as readonly string[]).includes(rawStatus)
      ? (rawStatus as IssueFilters['status'])
      : 'open',
    category: params.get('category') ?? undefined,
    q: liveQ || undefined,
    sort: params.get('sort') === 'recent' ? 'recent' : 'priority',
  }
  const issues = useIssues(filters)
  const prefetch = usePrefetchIssue()

  useEffect(() => {
    if ((params.get('q') ?? '') === liveQ) return
    const next = new URLSearchParams(params)
    if (liveQ) next.set('q', liveQ)
    else next.delete('q')
    setParams(next, { replace: true })
  }, [liveQ, params, setParams])

  function update(key: string, value: string | undefined) {
    const next = new URLSearchParams(params)
    if (value) next.set(key, value)
    else next.delete(key)
    setParams(next, { replace: true })
  }

  const items = issues.data?.items ?? []
  const catName = (id: number) => {
    const c = categories.data?.find((x) => x.id === id)
    return c ? t(`category.${c.slug}`, { defaultValue: c.name }) : ''
  }

  return (
    <>
      <Hero />
      <section className="mx-auto max-w-6xl px-4 py-8">
        <div className="flex flex-wrap items-end justify-between gap-4">
          <div>
            <h2 className="text-2xl font-semibold tracking-tight">{t('explore.title')}</h2>
            <p className="mt-2 max-w-2xl text-navy-700">{t('explore.intro')}</p>
          </div>
          <Link
            to="/report"
            className="rounded-md bg-navy-900 px-4 py-2 font-medium text-white hover:bg-navy-800"
          >
            {t('explore.reportCta')}
          </Link>
        </div>

        <form
          className="mt-6 flex flex-wrap items-end gap-3 rounded-xl border border-navy-100 bg-white p-4"
          aria-label={t('explore.filters')}
          onSubmit={(e) => {
            e.preventDefault()
            update('q', q.trim() || undefined)
          }}
        >
          <label className="flex min-w-48 flex-1 flex-col gap-1 text-sm font-medium">
            {t('explore.search')}
            <input
              type="search"
              value={q}
              onChange={(e) => setQ(e.target.value)}
              placeholder={t('explore.searchPlaceholder')}
              className="rounded-md border border-navy-100 px-3 py-2 font-normal"
            />
          </label>
          <label className="flex flex-col gap-1 text-sm font-medium">
            {t('explore.category')}
            <select
              value={filters.category ?? ''}
              onChange={(e) => update('category', e.target.value || undefined)}
              className="rounded-md border border-navy-100 bg-white px-3 py-2 font-normal"
            >
              <option value="">{t('explore.allCategories')}</option>
              {categories.data?.map((c) => (
                <option key={c.id} value={c.slug}>
                  {t(`category.${c.slug}`, { defaultValue: c.name })}
                </option>
              ))}
            </select>
          </label>
          <fieldset className="text-sm">
            <legend className="mb-1 font-medium">{t('explore.statusFilter')}</legend>
            <div className="flex overflow-hidden rounded-md border border-navy-100">
              {STATUSES.map((s) => (
                <label
                  key={s}
                  className={`cursor-pointer px-3 py-2 has-[:focus-visible]:outline-2 ${filters.status === s ? 'bg-navy-900 text-white' : 'bg-white'}`}
                >
                  <input
                    type="radio"
                    name="status"
                    value={s}
                    checked={filters.status === s}
                    onChange={() => update('status', s === 'open' ? undefined : s)}
                    className="sr-only"
                  />
                  {t(STATUS_LABEL[s])}
                </label>
              ))}
            </div>
          </fieldset>
          <label className="flex flex-col gap-1 text-sm font-medium">
            {t('explore.sort')}
            <select
              value={filters.sort}
              onChange={(e) => update('sort', e.target.value === 'recent' ? 'recent' : undefined)}
              className="rounded-md border border-navy-100 bg-white px-3 py-2 font-normal"
            >
              <option value="priority">{t('explore.sortPriority')}</option>
              <option value="recent">{t('explore.sortRecent')}</option>
            </select>
          </label>
        </form>

        <div data-tour="explore" className="mt-6 grid gap-6 lg:grid-cols-[3fr_2fr]">
          <div>
            <Suspense fallback={<div className="h-[60vh] rounded-xl border border-navy-100 bg-navy-50" />}>
              <IssueMap issues={items} onSelect={(id) => void navigate(`/issues/${id}`)} onHover={prefetch} />
            </Suspense>
            <p className="mt-2 text-xs text-navy-700">{t('explore.mapHint')}</p>
          </div>

          <div>
            <h2 className="text-lg font-semibold" aria-live="polite">
              {t('explore.listTitle')}{' '}
              {issues.data && (
                <span className="text-sm font-normal text-navy-700">
                  ({t('explore.count', { count: issues.data.total })})
                </span>
              )}
            </h2>
            {issues.isPending && <ListSkeleton label={t('common.loading')} />}
            {issues.isError && (
              <p className="mt-3 text-sm text-amber-600">
                {t('common.error')}{' '}
                <button type="button" className="underline" onClick={() => void issues.refetch()}>
                  {t('common.retry')}
                </button>
              </p>
            )}
            {issues.data && items.length === 0 && (
              <p className="mt-3 rounded-xl border border-dashed border-navy-100 bg-white p-6 text-center text-navy-700">
                {t('explore.empty')}
              </p>
            )}
            <ul className="mt-3 max-h-[60vh] space-y-2 overflow-y-auto pr-1">
              {items.map((i) => (
                <IssueCard
                  key={i.id}
                  issue={i}
                  category={catName(i.category_id)}
                  onIntent={() => prefetch(i.id)}
                />
              ))}
            </ul>
          </div>
        </div>

        <div className="mt-10 rounded-xl border border-navy-100 bg-white p-6">
          <h2 className="text-lg font-semibold">{t('explore.loopTitle')}</h2>
          <ol className="mt-3 grid gap-3 text-sm sm:grid-cols-2 lg:grid-cols-4">
            {LOOP.map((step, i) => (
              <li key={step} className="flex gap-3">
                <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-teal-50 text-xs font-semibold text-teal-600">
                  {i + 1}
                </span>
                <span>{t(`explore.loop.${step}`)}</span>
              </li>
            ))}
          </ol>
        </div>
      </section>
    </>
  )
}

function ListSkeleton({ label }: { label: string }) {
  return (
    <ul className="mt-3 space-y-2" aria-busy="true" aria-label={label}>
      {[0, 1, 2, 3, 4].map((n) => (
        <li key={n} className="h-20 animate-pulse rounded-xl border border-navy-100 bg-navy-50" />
      ))}
    </ul>
  )
}

function IssueCard({
  issue,
  category,
  onIntent,
}: {
  issue: IssueSummary
  category: string
  onIntent: () => void
}) {
  const { t } = useTranslation()
  return (
    <li className="rounded-xl border border-navy-100 bg-white p-3 transition-colors hover:border-navy-700">
      <Link to={`/issues/${issue.id}`} className="block" onMouseEnter={onIntent} onFocus={onIntent}>
        <div className="flex flex-wrap items-center justify-between gap-2">
          <span className="font-medium">{issue.title}</span>
          <StatusBadge status={issue.status} />
        </div>
        <p className="mt-1 text-xs text-navy-700">
          <span className="font-medium text-navy-900">{t('priority.value', { value: issue.priority })}</span>{' '}
          · {issue.ref} · {category} · {t('explore.reports', { count: issue.report_count })} ·{' '}
          {t('explore.updated', { when: relativeTime(issue.last_observed_at) })}
        </p>
        <div className="mt-2 flex flex-wrap gap-1.5">
          <IssueChips synthetic={issue.synthetic} recurrences={issue.recurrence_count} />
          <EvidenceLevels levels={issue.evidence_levels} />
        </div>
      </Link>
    </li>
  )
}

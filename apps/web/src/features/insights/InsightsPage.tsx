import { lazy, Suspense } from 'react'
import { useTranslation } from 'react-i18next'
import { useCategories, usePulse, type Pulse } from '../../api/hooks'
import { ActivityFeed } from '../../components/ActivityFeed'
import { WeeklyColumns } from '../../components/charts/WeeklyColumns'

const HotspotMap = lazy(() => import('../../components/HotspotMap').then((m) => ({ default: m.HotspotMap })))

/** Neighbourhood Pulse (U11): how the city is doing, from public data only. */
export function InsightsPage() {
  const { t } = useTranslation()
  const pulse = usePulse()
  const categories = useCategories()
  const catName = (slug: string) => {
    const c = categories.data?.find((x) => x.slug === slug)
    return t(`category.${slug}`, { defaultValue: c?.name ?? slug.replaceAll('-', ' ') })
  }

  return (
    <section className="mx-auto max-w-6xl px-4 py-8">
      <h1 className="text-3xl font-semibold tracking-tight">{t('pulse.title')}</h1>
      <p className="mt-2 max-w-3xl text-navy-700">{t('pulse.intro')}</p>

      {pulse.isPending && <TilesSkeleton />}
      {pulse.isError && <p className="mt-6 text-amber-600">{t('common.error')}</p>}
      {pulse.data && (
        <>
          {pulse.data.synthetic_share > 0 && (
            <p role="note" className="mt-4 rounded-md bg-amber-50 px-3 py-2 text-sm text-amber-600">
              {t('pulse.synthetic', { percent: Math.round(pulse.data.synthetic_share * 100) })}
            </p>
          )}
          <Tiles p={pulse.data} />

          <div className="mt-8 grid gap-6 lg:grid-cols-2">
            <Card title={t('pulse.trendTitle')} note={t('pulse.trendNote')}>
              <WeeklyColumns
                title={t('pulse.reportedPerWeek')}
                unit={(n) => t('pulse.reportsN', { count: n })}
                color="var(--color-navy-700)"
                points={pulse.data.weekly.map((w) => ({ label: shortDate(w.week_start), value: w.reported }))}
              />
              <div className="mt-4">
                <WeeklyColumns
                  title={t('pulse.verifiedPerWeek')}
                  unit={(n) => t('pulse.fixesN', { count: n })}
                  points={pulse.data.weekly.map((w) => ({
                    label: shortDate(w.week_start),
                    value: w.verified,
                  }))}
                />
              </div>
            </Card>

            <Card title={t('pulse.categoriesTitle')} note={t('pulse.categoriesNote')}>
              <CategoryBars rows={pulse.data.categories} name={catName} />
            </Card>

            <Card
              tour="hotspots"
              title={t('pulse.hotspotsTitle')}
              note={t('pulse.hotspotsNote', { min: pulse.data.hotspot_min_issues })}
            >
              <Suspense fallback={<div className="h-80 animate-pulse rounded-xl bg-navy-50" />}>
                <HotspotMap hotspots={pulse.data.hotspots} />
              </Suspense>
              <ol className="mt-3 space-y-1 text-sm">
                {pulse.data.hotspots.slice(0, 5).map((h, i) => (
                  <li key={`${h.lat},${h.lng}`} className="flex justify-between gap-2">
                    <span>
                      {i + 1}. {t('pulse.hotspotRow', { category: catName(h.top_category).toLowerCase() })}
                    </span>
                    <span className="font-medium">{t('pulse.issuesN', { count: h.issues })}</span>
                  </li>
                ))}
              </ol>
            </Card>

            <Card title={t('pulse.feedTitle')} note={t('pulse.feedNote')}>
              <ActivityFeed limit={10} />
            </Card>
          </div>
          <p className="mt-6 text-xs text-navy-700">
            {t('pulse.generated', { when: new Date(pulse.data.generated_at).toLocaleString('en-IN') })}
          </p>
        </>
      )}
    </section>
  )
}

function shortDate(iso: string) {
  return new Date(iso + 'T00:00:00Z').toLocaleDateString('en-IN', {
    day: 'numeric',
    month: 'short',
    timeZone: 'UTC',
  })
}

function Card({
  title,
  note,
  tour,
  children,
}: {
  title: string
  note?: string
  tour?: string
  children: React.ReactNode
}) {
  return (
    <section data-tour={tour} className="rounded-xl border border-navy-100 bg-white p-5">
      <h2 className="font-semibold">{title}</h2>
      {note && <p className="mt-1 text-xs text-navy-700">{note}</p>}
      <div className="mt-4">{children}</div>
    </section>
  )
}

export function Tiles({ p, compact = false }: { p: Pulse; compact?: boolean }) {
  const { t } = useTranslation()
  const durability = p.durability.rate === null ? '—' : `${Math.round(p.durability.rate * 100)}%`
  const tiles = [
    {
      label: t('pulse.tileOpen'),
      value: p.counts.open.toLocaleString('en-IN'),
      sub: t('pulse.tileOpenSub', { count: p.counts.new_30d }),
    },
    {
      label: t('pulse.tileConnected'),
      value: p.counts.reports_connected.toLocaleString('en-IN'),
      sub: t('pulse.tileConnectedSub', { reports: p.counts.reports_total, issues: p.counts.issues_total }),
    },
    {
      label: t('pulse.tileFixTime'),
      value:
        p.median_days_to_verified_fix === null
          ? '—'
          : t('pulse.days', { count: Math.round(p.median_days_to_verified_fix) }),
      sub: t('pulse.tileFixTimeSub', { count: p.counts.verified_30d }),
    },
    {
      label: t('pulse.tileDurability'),
      value: durability,
      sub: t('pulse.tileDurabilitySub', { held: p.durability.held, verified: p.durability.verified }),
    },
  ]
  return (
    <dl data-tour="pulse-tiles" className={`grid grid-cols-2 gap-3 lg:grid-cols-4 ${compact ? '' : 'mt-6'}`}>
      {tiles.map((tile) => (
        <div key={tile.label} className="rounded-xl border border-navy-100 bg-white p-4">
          <dt className="text-xs font-medium uppercase tracking-wide text-navy-700">{tile.label}</dt>
          <dd className="mt-1 text-3xl font-semibold tabular-nums">{tile.value}</dd>
          <dd className="mt-1 text-xs text-navy-700">{tile.sub}</dd>
        </div>
      ))}
    </dl>
  )
}

function TilesSkeleton() {
  return (
    <div className="mt-6 grid grid-cols-2 gap-3 lg:grid-cols-4" aria-busy="true">
      {[0, 1, 2, 3].map((n) => (
        <div key={n} className="h-28 animate-pulse rounded-xl bg-white" />
      ))}
    </div>
  )
}

function CategoryBars({ rows, name }: { rows: Pulse['categories']; name: (slug: string) => string }) {
  const { t } = useTranslation()
  const max = Math.max(1, ...rows.map((r) => r.open))
  return (
    <table className="w-full text-sm">
      <thead className="sr-only">
        <tr>
          <th>{t('pulse.colCategory')}</th>
          <th>{t('pulse.colOpen')}</th>
          <th>{t('pulse.colOpenCount')}</th>
          <th>{t('pulse.colAge')}</th>
        </tr>
      </thead>
      <tbody>
        {rows.map((r) => (
          <tr key={r.slug} className="align-middle">
            <th scope="row" className="w-36 py-1.5 pr-3 text-left font-normal">
              {name(r.slug)}
            </th>
            <td className="py-1.5">
              <div
                className="h-3 rounded-r bg-navy-700"
                style={{ width: `${(r.open / max) * 100}%`, minWidth: 4 }}
                title={t('pulse.issuesN', { count: r.open })}
              />
            </td>
            <td className="w-10 py-1.5 pl-2 text-right font-medium tabular-nums">{r.open}</td>
            <td className="w-36 py-1.5 pl-3 text-right text-xs text-navy-700">
              {r.median_age_days === null
                ? ''
                : t('pulse.medianAge', { count: Math.round(r.median_age_days) })}
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  )
}

import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { useCategoryLabel, useScorecard, type CategoryScore } from '../../api/hooks'

/** Scorecards per service, open data downloads and the embeddable pulse widget. */
export function TransparencyPage() {
  const { t } = useTranslation()
  const card = useScorecard()
  return (
    <section className="mx-auto max-w-6xl px-4 py-8">
      <h1 className="text-3xl font-semibold tracking-tight">{t('transparency.title')}</h1>
      <p className="mt-2 max-w-3xl text-navy-700">{t('transparency.intro')}</p>

      <h2 className="mt-8 text-xl font-semibold">{t('transparency.scoreTitle')}</h2>
      {card.data && (
        <>
          <p className="mt-1 text-sm text-navy-700">
            {t('transparency.scoreNote', { days: card.data.window_days })}
          </p>
          {card.data.synthetic_share > 0 && (
            <p role="note" className="mt-3 rounded-md bg-amber-50 px-3 py-2 text-sm text-amber-600">
              {t('pulse.synthetic', { percent: Math.round(card.data.synthetic_share * 100) })}
            </p>
          )}
          <Scores rows={card.data.categories} heldDays={card.data.durability_after_days} />
        </>
      )}
      {card.isPending && <div className="mt-4 h-64 animate-pulse rounded-xl bg-navy-50" />}
      {card.isError && <p className="mt-4 text-amber-600">{t('common.error')}</p>}

      <div className="mt-10 grid gap-6 lg:grid-cols-2">
        <OpenData />
        <Embed />
      </div>
    </section>
  )
}

/** A thin share meter with the numbers written beside it, so colour is never the message. */
function Meter({ x, n }: { x: number; n: number }) {
  const { t } = useTranslation()
  if (!n) return <span className="text-navy-700">{t('transparency.none')}</span>
  const pct = Math.round((x / n) * 100)
  return (
    <span className="block min-w-28">
      <span className="flex items-baseline justify-between gap-2">
        <span className="font-semibold">{pct}%</span>
        <span className="text-xs text-navy-700">{t('transparency.ofN', { x, n })}</span>
      </span>
      <span className="mt-1 block h-1.5 rounded-full bg-navy-100" aria-hidden="true">
        <span className="block h-1.5 rounded-full bg-navy-700" style={{ width: `${pct}%` }} />
      </span>
    </span>
  )
}

function Scores({ rows, heldDays }: { rows: CategoryScore[]; heldDays: number }) {
  const { t } = useTranslation()
  const label = useCategoryLabel()
  return (
    <div className="mt-4 overflow-x-auto rounded-xl border border-navy-100 bg-white">
      <table className="w-full min-w-[720px] text-left text-sm">
        <thead className="bg-navy-50 text-xs text-navy-700">
          <tr>
            <th scope="col" className="px-4 py-2 font-medium">
              {t('transparency.service')}
            </th>
            <th scope="col" className="px-4 py-2 font-medium">
              {t('transparency.open')}
            </th>
            <th scope="col" className="px-4 py-2 font-medium">
              {t('transparency.ackOnTime')}
            </th>
            <th scope="col" className="px-4 py-2 font-medium">
              {t('transparency.fixTime')}
            </th>
            <th scope="col" className="px-4 py-2 font-medium">
              {t('transparency.held')}
              <span className="block font-normal">{t('transparency.heldSub', { days: heldDays })}</span>
            </th>
          </tr>
        </thead>
        <tbody className="divide-y divide-navy-100">
          {rows.map((r) => (
            <tr key={r.slug}>
              <th scope="row" className="px-4 py-3 font-medium">
                {label(r.slug)}
              </th>
              <td className="px-4 py-3">
                <span className="font-semibold">{r.open}</span>
                {r.median_open_age_days !== null && (
                  <span className="block text-xs text-navy-700">
                    {t('transparency.openSub', { days: Math.round(r.median_open_age_days) })}
                  </span>
                )}
                {r.recurring_open > 0 && (
                  <span className="block text-xs text-amber-600">
                    {t('transparency.recurring', { count: r.recurring_open })}
                  </span>
                )}
              </td>
              <td className="px-4 py-3">
                <Meter x={r.acknowledged_on_time} n={r.acknowledged} />
                <span className="text-xs text-navy-700">
                  {t('transparency.ackTarget', { hours: r.targets.ack_hours })}
                </span>
              </td>
              <td className="px-4 py-3">
                <span className="font-semibold">
                  {r.median_days_to_verified_fix === null
                    ? t('transparency.none')
                    : t('transparency.days', { n: Math.round(r.median_days_to_verified_fix) })}
                </span>
                <span className="block text-xs text-navy-700">
                  {t('transparency.fixTarget', { days: r.targets.fix_days })}
                </span>
              </td>
              <td className="px-4 py-3">
                <Meter x={r.durability_held} n={r.durability_tested} />
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

function OpenData() {
  const { t } = useTranslation()
  const btn = 'rounded-md border border-navy-100 bg-white px-3 py-2 text-sm font-medium hover:bg-navy-50'
  return (
    <div className="rounded-xl border border-navy-100 bg-white p-5">
      <h2 className="text-xl font-semibold">{t('transparency.dataTitle')}</h2>
      <p className="mt-2 text-sm text-navy-700">{t('transparency.dataIntro')}</p>
      <div className="mt-4 flex flex-wrap gap-2">
        <a href="/api/v1/open-data/issues.csv" className={btn} download>
          ⤓ {t('transparency.csv')}
        </a>
        <a href="/api/v1/open-data/issues.geojson" className={btn} download>
          ⤓ {t('transparency.geojson')}
        </a>
      </div>
    </div>
  )
}

function Embed() {
  const { t } = useTranslation()
  const [copied, setCopied] = useState(false)
  const code = `<iframe src="${window.location.origin}/embed" title="Urban Echo neighbourhood pulse" width="320" height="200" style="border:0" loading="lazy"></iframe>`
  return (
    <div className="rounded-xl border border-navy-100 bg-white p-5">
      <h2 className="text-xl font-semibold">{t('transparency.embedTitle')}</h2>
      <p className="mt-2 text-sm text-navy-700">{t('transparency.embedIntro')}</p>
      <div className="mt-4 flex flex-wrap items-start gap-4">
        <iframe
          src="/embed"
          title={t('transparency.preview')}
          width={320}
          height={200}
          className="rounded-lg border border-navy-100"
          loading="lazy"
        />
        <div className="min-w-0 flex-1">
          <textarea
            readOnly
            value={code}
            aria-label={t('transparency.embedLabel')}
            rows={4}
            className="w-full rounded-md border border-navy-100 bg-navy-50 p-2 font-mono text-xs"
            onFocus={(e) => e.currentTarget.select()}
          />
          <button
            type="button"
            onClick={() =>
              void navigator.clipboard?.writeText(code).then(() => {
                setCopied(true)
                window.setTimeout(() => setCopied(false), 2000)
              })
            }
            className="mt-2 rounded-md bg-navy-900 px-3 py-1.5 text-sm font-medium text-white"
          >
            <span aria-live="polite">{copied ? t('transparency.copied') : t('transparency.copy')}</span>
          </button>
        </div>
      </div>
    </div>
  )
}

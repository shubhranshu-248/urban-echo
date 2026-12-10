import { useTranslation } from 'react-i18next'
import { Link } from 'react-router'
import { usePulse } from '../../api/hooks'
import { useTour } from '../tour/context'

/**
 * The first screen tells the story in one glance: the problem, what Urban Echo does
 * differently, and live numbers that prove it. Numbers come from the cached Pulse call.
 */
export function Hero() {
  const { t } = useTranslation()
  const pulse = usePulse()
  const tour = useTour()
  const p = pulse.data
  const stats = p
    ? [
        { value: p.counts.reports_total, label: t('hero.statReports') },
        { value: p.counts.reports_connected, label: t('hero.statConnected') },
        { value: p.counts.open, label: t('hero.statOpen') },
        {
          value: p.durability.rate === null ? '—' : `${Math.round(p.durability.rate * 100)}%`,
          label: t('hero.statHeld'),
        },
      ]
    : null

  return (
    <section className="relative overflow-hidden bg-navy-800 text-white">
      <div
        aria-hidden="true"
        className="absolute inset-0 opacity-20 [background:radial-gradient(circle_at_20%_20%,#0f766e_0,transparent_45%),radial-gradient(circle_at_85%_70%,#b45309_0,transparent_40%)]"
      />
      <div className="relative mx-auto grid max-w-6xl gap-8 px-4 py-10 lg:grid-cols-[3fr_2fr] lg:items-center">
        <div>
          <p className="text-sm font-medium uppercase tracking-widest text-teal-50/80">{t('hero.kicker')}</p>
          <h1 className="mt-2 text-3xl font-semibold tracking-tight sm:text-4xl">{t('hero.title')}</h1>
          <p className="mt-3 max-w-2xl text-navy-100">{t('hero.body')}</p>
          <div className="mt-6 flex flex-wrap gap-3">
            <Link
              to="/report"
              className="rounded-md bg-teal-600 px-4 py-2 font-medium shadow transition hover:-translate-y-0.5 hover:bg-teal-600/90"
            >
              {t('hero.ctaReport')}
            </Link>
            <Link
              to="/insights"
              className="rounded-md border border-white/30 px-4 py-2 font-medium transition hover:bg-white/10"
            >
              {t('hero.ctaPulse')}
            </Link>
            <button
              type="button"
              onClick={tour.start}
              className="rounded-md px-4 py-2 font-medium text-teal-50 underline-offset-4 hover:underline"
            >
              ▶ {t('tour.start')}
            </button>
          </div>
        </div>
        <dl data-tour="hero-stats" className="grid grid-cols-2 gap-3" aria-busy={pulse.isPending}>
          {(stats ?? [0, 1, 2, 3].map(() => null)).map((s, i) =>
            s ? (
              <div key={s.label} className="rounded-xl bg-white/10 p-4 backdrop-blur">
                <dd className="text-3xl font-semibold tabular-nums">
                  {typeof s.value === 'number' ? s.value.toLocaleString('en-IN') : s.value}
                </dd>
                <dt className="mt-1 text-xs text-navy-100">{s.label}</dt>
              </div>
            ) : (
              <div key={i} className="h-24 animate-pulse rounded-xl bg-white/10" />
            ),
          )}
        </dl>
      </div>
    </section>
  )
}

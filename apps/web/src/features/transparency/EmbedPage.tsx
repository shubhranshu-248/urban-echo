import { useTranslation } from 'react-i18next'
import { useSearchParams } from 'react-router'
import { usePulse } from '../../api/hooks'

/**
 * A small, self-contained summary other sites can put in an iframe. Public aggregates
 * only; links open the full site in a new tab.
 */
export function EmbedPage() {
  const { t } = useTranslation()
  const area = useSearchParams()[0].get('area') ?? undefined
  const pulse = usePulse(area)
  const p = pulse.data
  const held =
    p && p.durability.verified ? Math.round((p.durability.held / p.durability.verified) * 100) : null
  return (
    <div className="flex h-screen flex-col justify-between bg-white p-4 font-sans text-navy-900">
      <div className="flex items-center gap-2">
        <img src="/favicon.svg" alt="" className="h-6 w-6" />
        <span className="text-sm font-semibold">{p?.area?.name ?? t('embed.title')}</span>
        {p && p.synthetic_share > 0 && (
          <span className="ml-auto rounded border border-dashed border-amber-600 px-1 text-[10px] text-amber-600">
            {t('embed.demo')}
          </span>
        )}
      </div>
      {p ? (
        <dl className="grid grid-cols-3 gap-2 text-center">
          <div className="flex flex-col-reverse">
            <dt className="text-[11px] text-navy-700">{t('embed.open')}</dt>
            <dd className="text-2xl font-semibold">{p.counts.open}</dd>
          </div>
          <div className="flex flex-col-reverse">
            <dt className="text-[11px] text-navy-700">{t('embed.verified')}</dt>
            <dd className="text-2xl font-semibold">{p.counts.verified_30d}</dd>
          </div>
          <div className="flex flex-col-reverse">
            <dt className="text-[11px] text-navy-700">{t('embed.held')}</dt>
            <dd className="text-2xl font-semibold">{held === null ? '–' : `${held}%`}</dd>
          </div>
        </dl>
      ) : (
        <div className="h-12 animate-pulse rounded bg-navy-50" />
      )}
      <a href="/" target="_blank" rel="noopener" className="text-xs font-medium text-teal-600 underline">
        {t('embed.more')} ↗
      </a>
    </div>
  )
}

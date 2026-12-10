import { useTranslation } from 'react-i18next'
import type { PriorityPart } from '../api/hooks'
import { formatDistance } from '../lib/geo'

type Place = { kind: string; name: string; metres: number }

/** Priority with every component, its weight and its contribution (U7 B and C). */
export function PriorityBreakdown({
  value,
  parts,
  hints,
}: {
  value: number
  parts: PriorityPart[]
  hints: string[]
}) {
  const { t } = useTranslation()
  return (
    <div>
      <div className="flex items-baseline justify-between">
        <span className="text-sm font-medium">{t('priority.title')}</span>
        <span className="text-sm tabular-nums">{value} / 100</span>
      </div>
      <p className="mt-1 text-xs text-navy-700">{t('priority.hint')}</p>
      {/* One bar split into the components' contributions. */}
      <div
        className="mt-2 flex h-2.5 overflow-hidden rounded-full bg-navy-100"
        role="meter"
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={value}
        aria-label={t('priority.title')}
      >
        {parts.map((p, i) => (
          <div
            key={p.key}
            className={i % 2 ? 'bg-navy-700' : 'bg-navy-900'}
            style={{ width: `${p.points}%` }}
            title={t(`priority.part.${p.key}`)}
          />
        ))}
      </div>
      <ul className="mt-2 space-y-1.5 text-xs">
        {parts.map((p) => (
          <li key={p.key}>
            <div className="flex justify-between gap-2">
              <span>
                {t(`priority.part.${p.key}`)}{' '}
                <span className="text-navy-700">
                  ({p.value} {t('priority.weight', { weight: Math.round(p.weight * 100) })})
                </span>
              </span>
              <span className="tabular-nums">+{p.points}</span>
            </div>
            <Detail part={p} />
          </li>
        ))}
      </ul>
      {hints.length > 0 && (
        <div className="mt-3 rounded-md bg-teal-50 p-2 text-xs text-teal-600">
          <p className="font-medium">{t('priority.hintsTitle')}</p>
          <ul className="mt-1 list-disc pl-4">
            {hints.map((h) => (
              <li key={h}>{t(`priority.hints.${h}`)}</li>
            ))}
          </ul>
        </div>
      )}
    </div>
  )
}

function Detail({ part }: { part: PriorityPart }) {
  const { t } = useTranslation()
  const d = part.detail as Record<string, unknown>
  let text: string | null = null
  if (part.key === 'support')
    text = t('priority.detail.support', { reporters: d.reporters, active: d.active_in_area })
  else if (part.key === 'recurrence' && Number(d.times) > 0)
    text = t('priority.detail.recurrence', { count: Number(d.times) })
  else if (part.key === 'age') text = t('priority.detail.age', { count: Number(d.days) })
  else if (part.key === 'context') {
    const places = (d.places as Place[] | undefined) ?? []
    text = places.length
      ? places
          .map((p) => t('priority.detail.place', { name: p.name, distance: formatDistance(p.metres) }))
          .join(' · ')
      : t('priority.detail.noPlaces')
  }
  return text ? <p className="text-navy-700">{text}</p> : null
}

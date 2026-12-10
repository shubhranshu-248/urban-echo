import type { TFunction } from 'i18next'
import { useTranslation } from 'react-i18next'

type Part = { key: string; points: number }

/** A score with its breakdown visible, so priority is explainable (report 8, 9.3). */
export function ScoreBar({
  label,
  value,
  parts,
  hint,
}: {
  label: string
  value: number
  parts: Part[]
  hint: string
}) {
  const { t } = useTranslation()
  return (
    <div>
      <div className="flex items-baseline justify-between">
        <span className="text-sm font-medium">{label}</span>
        <span className="text-sm tabular-nums">{value} / 100</span>
      </div>
      <div
        className="mt-1 h-2 overflow-hidden rounded-full bg-navy-100"
        role="meter"
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={value}
        aria-label={label}
      >
        <div className="h-full bg-navy-700" style={{ width: `${value}%` }} />
      </div>
      <p className="mt-1 text-xs text-navy-700">{hint}</p>
      <ul className="mt-1 space-y-0.5 text-xs text-navy-700">
        {parts.map((p) => (
          <li key={p.key} className="flex justify-between">
            <span>{partLabel(t, p.key)}</span>
            <span className="tabular-nums">+{p.points}</span>
          </li>
        ))}
      </ul>
    </div>
  )
}

function partLabel(t: TFunction, key: string): string {
  if (key.startsWith('hazard:')) return t('score.hazard', { flag: key.slice(7).replaceAll('_', ' ') })
  return t(`score.${key}`)
}

import type { TFunction } from 'i18next'
import { useTranslation } from 'react-i18next'
import type { MatchReason } from '../api/hooks'
import { formatDistance } from '../lib/geo'

const BAND_TONE: Record<string, string> = {
  strong: 'bg-teal-50 text-teal-600 border-teal-600/30',
  possible: 'bg-amber-50 text-amber-600 border-amber-600/30',
  weak: 'bg-white text-navy-700 border-navy-100',
}

/** Why a candidate was suggested (U5): every chip is a signal the score used. */
export function MatchReasons({
  band,
  score,
  reasons,
}: {
  band: string
  score: number
  reasons: MatchReason[]
}) {
  const { t } = useTranslation()
  return (
    <div className="flex flex-wrap items-center gap-1.5 text-xs">
      <span
        className={`rounded-full border px-2 py-0.5 font-medium ${BAND_TONE[band] ?? BAND_TONE.weak}`}
        title={t('match.score', { score })}
      >
        {t(`match.band.${band}`)}
      </span>
      {reasons.map((r) => (
        <span key={r.key} className="rounded bg-navy-50 px-1.5 py-0.5 text-navy-700">
          {reasonText(t, r)}
        </span>
      ))}
    </div>
  )
}

function reasonText(t: TFunction, r: MatchReason): string {
  switch (r.key) {
    case 'distance':
      return t('match.reason.distance', { distance: formatDistance(r.metres ?? 0) })
    case 'shared_words':
      return t('match.reason.shared_words', { words: (r.words ?? []).join(', ') })
    case 'last_seen':
      return r.days ? t('match.reason.last_seen', { count: r.days }) : t('match.reason.last_seen_today')
    default:
      return t(`match.reason.${r.key}`)
  }
}

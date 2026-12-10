import { useTranslation } from 'react-i18next'

const TONE: Record<string, string> = {
  submitted: 'bg-amber-50 text-amber-600 border-amber-600/30',
  under_review: 'bg-amber-50 text-amber-600 border-amber-600/30',
  confirmed: 'bg-navy-50 text-navy-800 border-navy-100',
  acknowledged: 'bg-navy-50 text-navy-800 border-navy-100',
  assigned: 'bg-navy-50 text-navy-800 border-navy-100',
  in_progress: 'bg-navy-50 text-navy-800 border-navy-100',
  resolution_submitted: 'bg-amber-50 text-amber-600 border-amber-600/30',
  verified_resolved: 'bg-teal-50 text-teal-600 border-teal-600/30',
  watching: 'bg-teal-50 text-teal-600 border-teal-600/30',
  closed: 'bg-teal-50 text-teal-600 border-teal-600/30',
  rejected: 'bg-white text-navy-700 border-navy-100',
}

// A text symbol as well as colour, so status never relies on colour alone (report 11, 17).
const SYMBOL: Record<string, string> = {
  submitted: '○',
  under_review: '◔',
  confirmed: '●',
  acknowledged: '●',
  assigned: '●',
  in_progress: '◑',
  resolution_submitted: '◕',
  verified_resolved: '✓',
  watching: '✓',
  closed: '✓',
  rejected: '×',
}

export function StatusBadge({ status }: { status: string }) {
  const { t } = useTranslation()
  return (
    <span
      className={`inline-flex items-center gap-1 rounded-full border px-2 py-0.5 text-xs font-medium ${TONE[status] ?? ''}`}
    >
      <span aria-hidden="true">{SYMBOL[status] ?? '•'}</span>
      {t(`issueStatus.${status}`)}
    </span>
  )
}

export function EvidenceLevels({ levels }: { levels: string[] }) {
  const { t } = useTranslation()
  const reviewed = levels.includes('moderator_reviewed')
  return (
    <ul className="flex flex-wrap gap-1.5" aria-label={t('issue.evidenceLevels')}>
      {!reviewed && (
        <li className="rounded border border-dashed border-amber-600/50 px-1.5 py-0.5 text-xs text-amber-600">
          {t('evidence.unreviewed')}
        </li>
      )}
      {levels.map((l) => (
        <li key={l} className="rounded border border-navy-100 bg-white px-1.5 py-0.5 text-xs text-navy-700">
          ✓ {t(`evidence.${l}`)}
        </li>
      ))}
    </ul>
  )
}

/** Labels that must travel with an issue wherever it is listed. */
export function IssueChips({ synthetic, recurrences }: { synthetic: boolean; recurrences: number }) {
  const { t } = useTranslation()
  return (
    <>
      {recurrences > 0 && (
        <span className="rounded border border-amber-600/40 bg-amber-50 px-1.5 py-0.5 text-xs text-amber-600">
          ↻ {t('chips.recurrence', { count: recurrences })}
        </span>
      )}
      {synthetic && (
        <span className="rounded border border-dashed border-navy-700/40 px-1.5 py-0.5 text-xs text-navy-700">
          {t('chips.synthetic')}
        </span>
      )}
    </>
  )
}

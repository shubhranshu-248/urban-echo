import { useTranslation } from 'react-i18next'
import type { BoardItem } from '../api/hooks'
import { duration, SLA_ICON, SLA_STYLE } from '../lib/sla'

/** Timer state with an icon and words, never colour alone. */
export function SlaChip({ sla, now }: { sla: BoardItem['sla']; now: number }) {
  const { t } = useTranslation()
  const left = sla.due_at ? new Date(sla.due_at).getTime() - now : null
  const text =
    left === null
      ? t('board.waiting')
      : left < 0
        ? t('board.overdueBy', { time: duration(left) })
        : t('board.dueIn', { time: duration(left) })
  return (
    <span
      title={t('board.target', { time: duration(sla.target_hours * 3_600_000) })}
      className={`inline-flex items-center gap-1 rounded-full border px-2 py-0.5 text-xs font-medium ${SLA_STYLE[sla.state]}`}
    >
      <span aria-hidden="true">{SLA_ICON[sla.state]}</span>
      <span>
        {t(`board.stage.${sla.stage}`)}: {text}
      </span>
    </span>
  )
}

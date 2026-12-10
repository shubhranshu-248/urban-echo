import type { TFunction } from 'i18next'
import type { PriorityPart } from '../api/hooks'
import { formatDistance } from './geo'

type Place = { name: string; metres: number }

/** Plain-language reason behind one priority part, or null when there is nothing to say. */
export function priorityDetailText(part: PriorityPart, t: TFunction): string | null {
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
  return text
}

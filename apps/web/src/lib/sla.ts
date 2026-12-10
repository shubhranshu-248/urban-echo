import type { BoardItem } from '../api/hooks'

type Sla = BoardItem['sla']

/** "3 d", "5 h", "40 min": compact durations for timers. */
export function duration(ms: number): string {
  const m = Math.abs(ms) / 60_000
  if (m < 60) return `${Math.max(1, Math.round(m))} min`
  const h = m / 60
  if (h < 48) return `${Math.round(h)} h`
  return `${Math.round(h / 24)} d`
}

/** Most urgent first: overdue by the most, then due soonest; paused last. */
export function urgency(s: Sla, now = Date.now()): number {
  if (!s.due_at) return Number.POSITIVE_INFINITY
  return new Date(s.due_at).getTime() - now
}

export function haversine(a: { lat: number; lng: number }, b: { lat: number; lng: number }): number {
  const R = 6_371_000
  const rad = (d: number) => (d * Math.PI) / 180
  const dLat = rad(b.lat - a.lat)
  const dLng = rad(b.lng - a.lng)
  const h = Math.sin(dLat / 2) ** 2 + Math.cos(rad(a.lat)) * Math.cos(rad(b.lat)) * Math.sin(dLng / 2) ** 2
  return 2 * R * Math.asin(Math.sqrt(h))
}

export const SLA_STYLE: Record<Sla['state'], string> = {
  breached: 'border-amber-600 bg-amber-50 text-amber-600',
  due_soon: 'border-amber-600/40 bg-white text-amber-600',
  on_track: 'border-teal-600/40 bg-teal-50 text-teal-600',
  paused: 'border-navy-100 bg-navy-50 text-navy-700',
}

export const SLA_ICON: Record<Sla['state'], string> = {
  breached: '!',
  due_soon: '◔',
  on_track: '✓',
  paused: '‖',
}

import type { IssueSummary } from '../../api/hooks'

export type TourStep = {
  id: string
  /** data-tour value of the element to spotlight; none = a centred card */
  target?: string
  /** where the step happens; null = skip this step (data it needs is missing) */
  route: (ctx: TourContext) => string | null
}

export type TourContext = { busy?: IssueSummary; fixed?: IssueSummary }

const OPEN = new Set(['submitted', 'under_review', 'confirmed', 'acknowledged', 'assigned', 'in_progress'])

/** The two issues the tour shows: the most-reported open one and a verified fix. */
export function pickShowcase(items: IssueSummary[]): TourContext {
  const byReports = [...items].sort((a, b) => b.report_count - a.report_count || b.priority - a.priority)
  return {
    busy: byReports.find((i) => OPEN.has(i.status)),
    fixed: byReports.find((i) => i.status === 'watching' || i.status === 'closed'),
  }
}

export const STEPS: TourStep[] = [
  { id: 'welcome', route: () => '/' },
  { id: 'numbers', target: 'hero-stats', route: () => '/' },
  { id: 'map', target: 'explore', route: () => '/' },
  { id: 'reports', target: 'reports', route: (c) => (c.busy ? `/issues/${c.busy.id}` : null) },
  { id: 'priority', target: 'scores', route: (c) => (c.busy ? `/issues/${c.busy.id}` : null) },
  { id: 'history', target: 'timeline', route: (c) => (c.busy ? `/issues/${c.busy.id}` : null) },
  { id: 'fix', target: 'resolution', route: (c) => (c.fixed ? `/issues/${c.fixed.id}` : null) },
  { id: 'pulse', target: 'pulse-tiles', route: () => '/insights' },
  { id: 'privacy', target: 'hotspots', route: () => '/insights' },
  { id: 'finish', route: () => '/insights' },
]

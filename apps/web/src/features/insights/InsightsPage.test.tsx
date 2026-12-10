import { screen } from '@testing-library/react'
import { afterEach, expect, it, vi } from 'vitest'
import { CATEGORY, mockApi, renderAt } from '../../test/utils'
import { InsightsPage } from './InsightsPage'

vi.mock('../../components/HotspotMap', () => ({ HotspotMap: () => <div data-testid="map" /> }))
afterEach(() => vi.restoreAllMocks())

const PULSE = {
  generated_at: '2026-12-10T10:00:00Z',
  area: null,
  counts: {
    open: 12,
    new_30d: 4,
    verified_30d: 3,
    recurring_open: 1,
    issues_total: 20,
    reports_total: 31,
    reports_connected: 11,
  },
  median_days_to_verified_fix: 9.4,
  durability: { verified: 4, held: 3, rate: 0.75 },
  weekly: Array.from({ length: 12 }, (_, i) => ({
    week_start: `2026-09-${String(i + 1).padStart(2, '0')}`,
    reported: i,
    verified: i % 3,
  })),
  categories: [{ slug: 'streetlight', open: 5, median_age_days: 12 }],
  hotspots: [{ lat: 21.14, lng: 79.08, issues: 4, top_category: 'streetlight' }],
  hotspot_min_issues: 3,
  synthetic_share: 0.5,
}

it('shows headline numbers, the demo-data note and an accessible category table', async () => {
  mockApi({ '/categories': [CATEGORY], '/pulse': PULSE, '/activity': [] })
  renderAt('/insights', [{ path: '/insights', element: <InsightsPage /> }])

  expect(await screen.findByText('Duplicates avoided')).toBeInTheDocument()
  expect(screen.getByText('31 reports joined into 20 issues')).toBeInTheDocument()
  expect(screen.getByText('9 days')).toBeInTheDocument()
  expect(screen.getByText('75%')).toBeInTheDocument()
  expect(screen.getByRole('note')).toHaveTextContent('50% of the reports')
  expect(screen.getByRole('rowheader', { name: 'Broken streetlight' })).toBeInTheDocument()
  expect(screen.getByRole('img', { name: 'Reports per week' })).toBeInTheDocument()
})

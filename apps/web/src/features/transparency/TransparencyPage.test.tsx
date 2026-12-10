import { screen, within } from '@testing-library/react'
import { afterEach, expect, it, vi } from 'vitest'
import { CATEGORY, mockApi, renderAt } from '../../test/utils'
import { TransparencyPage } from './TransparencyPage'

afterEach(() => vi.restoreAllMocks())

it('shows each service against its targets with numbers, not colour alone', async () => {
  mockApi({
    '/categories': [CATEGORY],
    '/transparency/scorecard': {
      generated_at: '2026-12-10T10:00:00Z',
      window_days: 90,
      durability_after_days: 30,
      synthetic_share: 1,
      simulated_targets: true,
      categories: [
        {
          slug: 'streetlight',
          name: 'Broken streetlight',
          targets: { ack_hours: 48, fix_days: 7 },
          open: 17,
          median_open_age_days: 33.8,
          recurring_open: 2,
          acknowledged: 11,
          acknowledged_on_time: 7,
          median_ack_hours: 32.3,
          fixes_verified: 4,
          median_days_to_verified_fix: 9.4,
          durability_tested: 0,
          durability_held: 0,
        },
      ],
    },
  })
  renderAt('/transparency', [{ path: '/transparency', element: <TransparencyPage /> }])

  const row = (await screen.findByRole('rowheader', { name: 'Broken streetlight' })).closest('tr')!
  const cells = within(row)
  expect(cells.getByText('64%')).toBeInTheDocument()
  expect(cells.getByText('7 of 11')).toBeInTheDocument()
  expect(cells.getByText('9 d')).toBeInTheDocument()
  expect(cells.getByText('2 recurring')).toBeInTheDocument()
  expect(cells.getByText('–')).toBeInTheDocument() // no fixes old enough to judge yet
  expect(screen.getByRole('link', { name: /Download CSV/ })).toHaveAttribute(
    'href',
    '/api/v1/open-data/issues.csv',
  )
})

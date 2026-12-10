import { screen, within } from '@testing-library/react'
import { afterEach, expect, it, vi } from 'vitest'
import { CATEGORY, issue, mockApi, renderAt } from '../../test/utils'
import { CirclePage } from './CirclePage'

afterEach(() => vi.restoreAllMocks())

const soon = new Date(Date.now() + 5 * 3_600_000).toISOString()

it('lays out the fix-check walk with ways to say what you saw', async () => {
  mockApi({
    '/categories': [CATEGORY],
    '/circles/3': {
      id: 3,
      name: 'Gandhi Ward RWA',
      description: '',
      lat: 21.146,
      lng: 79.088,
      radius_m: 600,
      role: 'member',
      members: 12,
      invite_code: 'ABCD2345',
      synthetic: false,
      open_issues: 9,
      overdue: 4,
      top_open: [{ issue: issue(), sla_state: 'breached' }],
      walk: [
        {
          issue_id: 7,
          ref: 'UE-00007',
          title: 'Streetlight fixed?',
          category_slug: 'streetlight',
          lat: 21.147,
          lng: 79.089,
          challenge_until: soon,
          challenge_open: true,
          from_previous_m: 140,
        },
      ],
    },
  })
  renderAt('/circles/3', [{ path: '/circles/:id', element: <CirclePage /> }])

  expect(await screen.findByRole('heading', { name: 'Gandhi Ward RWA' })).toBeInTheDocument()
  expect(screen.getByText('12 members', { exact: false })).toBeInTheDocument()
  const stop = screen.getByText('Streetlight fixed?').closest('li')!
  expect(within(stop).getByText(/140 m from the centre/)).toBeInTheDocument()
  expect(within(stop).getByText('5 h left to challenge')).toBeInTheDocument()
  expect(within(stop).getByRole('link', { name: /Looks fixed/ })).toHaveAttribute(
    'href',
    '/report?issue=7&obs=looks_fixed',
  )
  expect(screen.getByRole('link', { name: /Open the walk in Maps/ }).getAttribute('href')).toContain(
    'destination=21.147,79.089',
  )
  // Members see a count, never a list of who else is in the circle.
  expect(screen.queryByText(/organiser:/i)).toBeNull()
})

import { screen } from '@testing-library/react'
import { afterEach, expect, it, vi } from 'vitest'
import { CATEGORY, issue, mockApi, renderAt } from '../../test/utils'
import { IssuePage } from './IssuePage'

afterEach(() => vi.restoreAllMocks())

const detail = issue({
  area_name: 'Echo Nagar (demo), Nagpur',
  hazard_flags: ['dark_crossing'],
  severity_parts: [
    { key: 'category_base', points: 30 },
    { key: 'hazard:dark_crossing', points: 20 },
  ],
  confidence_parts: [{ key: 'reported_claim', points: 15 }],
  reports: [
    {
      id: 1,
      observation_type: 'new',
      description: 'Light out for a week near the school gate.',
      moderation_state: 'unreviewed',
      created_at: '2026-12-01T10:00:00Z',
      is_mine: true,
      photos: [
        {
          id: 'abc',
          url: '/api/v1/media/abc',
          width: 800,
          height: 600,
          provenance: { distance_m: 12, age_days: 0 },
        },
      ],
    },
  ],
  timeline: [
    {
      type: 'issue.created',
      actor_role: 'resident',
      from_status: null,
      to_status: 'submitted',
      reason: null,
      data: {},
      created_at: '2026-12-01T10:00:00Z',
    },
  ],
})

it('explains scores, shows reports with labels and the timeline', async () => {
  mockApi({ '/categories': [CATEGORY], '/issues/7': detail })
  renderAt('/issues/7', [{ path: '/issues/:id', element: <IssuePage /> }])

  expect(await screen.findByRole('heading', { level: 1 })).toHaveTextContent('Broken streetlight')
  expect(screen.getByRole('meter', { name: 'Severity' })).toHaveAttribute('aria-valuenow', '50')
  expect(screen.getByRole('meter', { name: 'Evidence confidence' })).toBeInTheDocument()
  expect(screen.getByText('Hazard: dark crossing')).toBeInTheDocument()
  expect(screen.getByText('⚠ Dark pedestrian crossing')).toBeInTheDocument()
  expect(screen.getByText('Your report')).toBeInTheDocument()
  expect(screen.getByText(/Photo taken 12 m from the pin/)).toBeInTheDocument()
  expect(screen.getByText('Issue created from a report')).toBeInTheDocument()
  expect(screen.getByRole('link', { name: 'I see this too' })).toHaveAttribute('href', '/report?issue=7')
})

it('shows a not-found message for hidden issues', async () => {
  mockApi({
    '/categories': [CATEGORY],
    '/issues/9': new Response(JSON.stringify({ detail: 'Issue not found.' }), { status: 404 }),
  })
  renderAt('/issues/9', [{ path: '/issues/:id', element: <IssuePage /> }])
  expect(await screen.findByText(/does not exist or is not public/)).toBeInTheDocument()
})

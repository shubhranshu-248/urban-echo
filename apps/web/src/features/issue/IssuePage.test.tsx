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
  recurrence_count: 1,
  synthetic: true,
  priority_parts: [
    { key: 'severity', value: 50, weight: 0.3, points: 15, detail: {} },
    { key: 'support', value: 30, weight: 0.2, points: 6, detail: { reporters: 1, active_in_area: 4 } },
    {
      key: 'context',
      value: 35,
      weight: 0.15,
      points: 5.3,
      detail: { places: [{ kind: 'school', name: 'Echo Nagar Primary School (demo)', metres: 40 }] },
    },
    { key: 'recurrence', value: 40, weight: 0.15, points: 6, detail: { times: 1 } },
    { key: 'confidence', value: 45, weight: 0.1, points: 4.5, detail: {} },
    { key: 'age', value: 5, weight: 0.1, points: 0.5, detail: { days: 3 } },
  ],
  priority_hints: ['neighbours_confirm'],
  watch_until: null,
  resolution: null,
  notes: [
    {
      id: 1,
      kind: 'worse_at_night',
      text: null,
      since: null,
      moderation_state: 'unreviewed',
      is_mine: false,
      created_at: '2026-12-01T10:00:00Z',
    },
  ],
  permissions: {
    actions: [],
    can_submit_resolution: false,
    can_decide_resolution: false,
    can_edit_title: false,
  },
  links: [
    {
      type: 'recurrence',
      direction: 'from',
      issue_id: 3,
      ref: 'UE-00003',
      title: 'Old streetlight',
      status: 'closed',
      reason: null,
      created_at: '2026-12-01T10:00:00Z',
    },
  ],
  reports: [
    {
      id: 1,
      observation_type: 'new',
      description: 'Light out for a week near the school gate.',
      moderation_state: 'unreviewed',
      created_at: '2026-12-01T10:00:00Z',
      is_mine: true,
      synthetic: false,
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
  expect(screen.getByRole('meter', { name: 'Priority' })).toBeInTheDocument()
  expect(screen.getByText('Echo Nagar Primary School (demo), 40 m')).toBeInTheDocument()
  expect(screen.getByText('More neighbours confirming it is still there')).toBeInTheDocument()
  expect(screen.getByText('Came back after')).toBeInTheDocument()
  expect(screen.getByRole('link', { name: 'UE-00003: Old streetlight' })).toHaveAttribute('href', '/issues/3')
  expect(screen.getByText('↻ Came back ×1')).toBeInTheDocument()
  expect(screen.getByText('Synthetic demo data')).toBeInTheDocument()
  expect(screen.getByText('Worse at night')).toBeInTheDocument()
  expect(screen.queryByText('Staff actions')).toBeNull()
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

it('shows staff actions and a claimed fix with resident verification buttons', async () => {
  mockApi({
    '/categories': [CATEGORY],
    '/me': { id: 'u1', email: 'm@x.org', display_name: 'Mod', role: 'moderator' },
    '/issues/7': {
      ...detail,
      status: 'resolution_submitted',
      resolution: {
        id: 3,
        note: 'Bulb replaced on the pole.',
        submitted_at: '2026-12-09T10:00:00Z',
        challenge_until: '2099-01-01T10:00:00Z',
        outcome: 'pending',
        decided_at: null,
        decision_reason: null,
        confirmations: 1,
        submitted_by_me: false,
        photos: [],
      },
      permissions: {
        actions: [{ name: 'reject', reason_required: true }],
        can_submit_resolution: false,
        can_decide_resolution: true,
        can_edit_title: true,
      },
    },
  })
  renderAt('/issues/7', [{ path: '/issues/:id', element: <IssuePage /> }])

  expect(await screen.findByText('Staff actions')).toBeInTheDocument()
  expect(screen.getByRole('button', { name: 'Reject issue' })).toBeDisabled() // needs a reason
  expect(screen.getByRole('heading', { name: 'Verify the fix' })).toBeInTheDocument()
  expect(screen.getByText('Bulb replaced on the pole.')).toBeInTheDocument()
  expect(screen.getByText('Waiting for verification')).toBeInTheDocument()
  expect(screen.getByText('1 resident says it looks fixed')).toBeInTheDocument()
  expect(screen.getByRole('link', { name: 'It looks fixed' })).toHaveAttribute(
    'href',
    '/report?issue=7&obs=looks_fixed',
  )
})

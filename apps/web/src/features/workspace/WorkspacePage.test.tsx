import { fireEvent, screen, waitFor } from '@testing-library/react'
import { afterEach, expect, it, vi } from 'vitest'
import { mockApi, renderAt } from '../../test/utils'
import { WorkspacePage } from './WorkspacePage'

afterEach(() => vi.restoreAllMocks())

const item = (id: number, extra: Record<string, unknown> = {}) => ({
  report_id: id,
  issue_id: 10 + id,
  issue_ref: `UE-000${10 + id}`,
  issue_title: `Issue ${id}`,
  issue_status: 'submitted',
  priority: 50,
  observation_type: 'new',
  description: `Report ${id} text`,
  moderation_state: 'unreviewed',
  pii_flags: [],
  synthetic: false,
  appeal_reason: null,
  created_at: '2026-12-09T10:00:00Z',
  photos: [],
  ...extra,
})

it('moderates with keyboard shortcuts and reason codes', async () => {
  const fetch = mockApi({
    '/me': { id: 'u1', email: 'm@x.org', display_name: 'Mod', role: 'moderator' },
    '/moderation/queue': {
      reports: [item(1, { moderation_state: 'held', pii_flags: ['phone_number'] }), item(2)],
      notes: [],
      reject_reasons: ['spam', 'duplicate'],
      hold_reasons: ['personal_information'],
    },
    '/moderation/reports/': new Response(null, { status: 204 }),
  })
  renderAt('/workspace', [{ path: '/workspace', element: <WorkspacePage /> }])

  expect(await screen.findByText('Report 1 text')).toBeInTheDocument()
  expect(screen.getByText('Possible personal info: phone_number')).toBeInTheDocument()
  fireEvent.keyDown(window, { key: 'j' })
  fireEvent.keyDown(window, { key: 'a' })
  await waitFor(() =>
    expect(fetch.mock.calls.some((c) => String(c[0]).endsWith('/moderation/reports/2'))).toBe(true),
  )
  fireEvent.keyDown(window, { key: 'k' })
  fireEvent.keyDown(window, { key: 'r' })
  fireEvent.change(await screen.findByLabelText('Choose a reason'), { target: { value: 'spam' } })
  await waitFor(() => {
    const call = fetch.mock.calls.find((c) => String(c[0]).endsWith('/moderation/reports/1'))
    expect(JSON.parse(String((call![1] as RequestInit).body))).toEqual({ action: 'reject', reason: 'spam' })
  })
})

it('shows only the tabs a role may use', async () => {
  mockApi({
    '/me': { id: 'u2', email: 'p@x.org', display_name: 'Partner', role: 'partner' },
    '/partner/board': {
      items: [],
      counts: { on_track: 0, due_soon: 0, breached: 0, paused: 0 },
      performance: {
        days: 30,
        acknowledged: 0,
        acknowledged_on_time: 0,
        median_ack_hours: null,
        fixes_submitted: 0,
        fixes_on_time: 0,
      },
      simulated_targets: true,
    },
  })
  renderAt('/workspace', [{ path: '/workspace', element: <WorkspacePage /> }])
  expect(await screen.findByRole('tab', { name: 'Work board (simulated)' })).toBeInTheDocument()
  expect(screen.queryByRole('tab', { name: 'Moderation' })).toBeNull()
  expect(screen.queryByRole('tab', { name: 'Users' })).toBeNull()
})

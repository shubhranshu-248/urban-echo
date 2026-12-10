import { fireEvent, screen, waitFor, within } from '@testing-library/react'
import { afterEach, expect, it, vi } from 'vitest'
import { CATEGORY, issue, mockApi, renderAt } from '../../test/utils'
import { WorkBoard } from './WorkBoard'

afterEach(() => vi.restoreAllMocks())

const hours = (h: number) => new Date(Date.now() + h * 3_600_000).toISOString()

const BOARD = {
  items: [
    {
      issue: issue({ id: 1, ref: 'UE-00001', title: 'Late one', status: 'confirmed' }),
      assignee: null,
      sla: {
        stage: 'acknowledge',
        started_at: hours(-50),
        due_at: hours(-26),
        state: 'breached',
        target_hours: 24,
      },
    },
    {
      issue: issue({ id: 2, ref: 'UE-00002', title: 'Fresh one', status: 'in_progress', priority: 90 }),
      assignee: { id: 'c1', name: 'Crew A' },
      sla: { stage: 'fix', started_at: hours(-1), due_at: hours(70), state: 'on_track', target_hours: 72 },
    },
  ],
  counts: { breached: 1, due_soon: 0, on_track: 1, paused: 0 },
  performance: {
    days: 30,
    acknowledged: 4,
    acknowledged_on_time: 3,
    median_ack_hours: 20.5,
    fixes_submitted: 2,
    fixes_on_time: 1,
  },
  simulated_targets: true,
}

it('puts overdue work first, explains the timer and filters by state', async () => {
  mockApi({
    '/me': { id: 'p', email: 'p@x.org', display_name: 'Ward', role: 'partner', is_demo: false },
    '/categories': [CATEGORY],
    '/partner/board': BOARD,
  })
  renderAt('/', [{ path: '/', element: <WorkBoard /> }])

  const rows = await screen.findAllByRole('listitem')
  expect(within(rows[0]).getByText('Late one')).toBeInTheDocument()
  expect(within(rows[0]).getByText(/Acknowledge: overdue by 26 h/)).toBeInTheDocument()
  expect(within(rows[1]).getByText('Crew A', { exact: false })).toBeInTheDocument()
  expect(screen.getByText(/3 of 4 acknowledged on time \(median 20.5 h\)/)).toBeInTheDocument()

  fireEvent.click(screen.getByRole('button', { name: /On track/ }))
  expect(screen.queryByText('Late one')).toBeNull()
  expect(screen.getByText('Fresh one')).toBeInTheDocument()
})

it('applies a bulk step and reports what was refused', async () => {
  const fetch = mockApi({
    '/me': { id: 'p', email: 'p@x.org', display_name: 'Ward', role: 'partner', is_demo: false },
    '/categories': [CATEGORY],
    '/partner/crew': [],
    '/partner/bulk': {
      done: 1,
      results: [
        { issue_id: 1, ok: true, error: null },
        { issue_id: 2, ok: false, error: 'That step is not possible now.' },
      ],
    },
    '/partner/board': BOARD,
  })
  renderAt('/', [{ path: '/', element: <WorkBoard /> }])

  fireEvent.click(await screen.findByLabelText('Select all shown'))
  expect(screen.getByText('2 selected')).toBeInTheDocument()
  fireEvent.click(screen.getByRole('button', { name: 'Apply' }))
  await waitFor(() => expect(screen.getByText('1 of 2 done.')).toBeInTheDocument())
  expect(screen.getByText('UE-00002: That step is not possible now.')).toBeInTheDocument()
  const call = fetch.mock.calls.find((c) => String(c[0]).includes('/partner/bulk'))
  expect(JSON.parse(String((call![1] as RequestInit).body))).toMatchObject({
    issue_ids: [1, 2],
    action: 'acknowledge',
  })
})

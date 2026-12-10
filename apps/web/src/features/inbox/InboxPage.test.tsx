import { screen } from '@testing-library/react'
import { afterEach, expect, it, vi } from 'vitest'
import { mockApi, renderAt } from '../../test/utils'
import { InboxPage } from './InboxPage'

afterEach(() => vi.restoreAllMocks())

const note = (id: number, kind: string, read: boolean, data: Record<string, unknown> = {}) => ({
  id,
  kind,
  issue_id: 7,
  ref: 'UE-0007',
  title: 'Broken streetlight near the school',
  data,
  created_at: '2026-12-10T10:00:00Z',
  read,
})

it('explains each update in plain words and offers mark-all only when something is unread', async () => {
  mockApi({
    '/me/inbox': {
      items: [
        note(1, 'fix_submitted', false, { repeats: 2 }),
        note(2, 'new_in_zone', true, { zone: 'Home' }),
      ],
      unread: 1,
    },
  })
  renderAt('/inbox', [{ path: '/inbox', element: <InboxPage /> }])

  expect(await screen.findByText(/A fix was submitted/)).toBeInTheDocument()
  expect(screen.getByText('New issue near Home')).toBeInTheDocument()
  expect(screen.getByText(/2 updates/)).toBeInTheDocument()
  expect(screen.getByRole('button', { name: 'Mark all as read' })).toBeInTheDocument()
})

it('points to watching a place when the inbox is empty', async () => {
  mockApi({ '/me/inbox': { items: [], unread: 0 } })
  renderAt('/inbox', [{ path: '/inbox', element: <InboxPage /> }])

  expect(await screen.findByRole('link', { name: 'Watch a place' })).toHaveAttribute('href', '/places')
  expect(screen.queryByRole('button', { name: 'Mark all as read' })).not.toBeInTheDocument()
})

import { fireEvent, screen } from '@testing-library/react'
import { afterEach, expect, it, vi } from 'vitest'
import { mockApi, renderAt } from '../../test/utils'
import { Integrations } from './Integrations'

afterEach(() => vi.restoreAllMocks())

it('hides the secret until asked and shows signed, simulated deliveries', async () => {
  mockApi({
    '/platform/info': {
      events: ['issue.created', 'issue.status_changed'],
      max_endpoints: 3,
      simulated: true,
    },
    '/webhooks/4/deliveries': [
      {
        id: 1,
        event: 'issue.status_changed',
        payload: { type: 'issue.status_changed', data: { to: 'confirmed' } },
        signature: 't=1,v1=abc',
        status: 'simulated',
        created_at: '2026-12-10T10:00:00Z',
      },
    ],
    '/webhooks': [
      {
        id: 4,
        url: 'https://ward.example/hooks',
        events: ['issue.status_changed'],
        secret: 'whsec_topsecret',
        active: true,
        created_at: '2026-12-10T09:00:00Z',
        deliveries: 1,
      },
    ],
  })
  renderAt('/', [{ path: '/', element: <Integrations /> }])

  expect(await screen.findByText('https://ward.example/hooks')).toBeInTheDocument()
  expect(screen.queryByText('whsec_topsecret')).toBeNull()
  fireEvent.click(screen.getByRole('button', { name: 'Show' }))
  expect(screen.getByText('whsec_topsecret')).toBeInTheDocument()
  fireEvent.click(screen.getByRole('button', { name: 'Delivery log' }))
  expect(await screen.findByText('t=1,v1=abc')).toBeInTheDocument()
  expect(screen.getByText('simulated')).toBeInTheDocument()
})

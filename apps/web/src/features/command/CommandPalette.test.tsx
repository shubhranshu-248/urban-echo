import { fireEvent, screen } from '@testing-library/react'
import { afterEach, expect, it, vi } from 'vitest'
import { CATEGORY, issue, mockApi, renderAt } from '../../test/utils'
import { pickShowcase } from '../tour/steps'
import { CommandPalette } from './CommandPalette'

afterEach(() => vi.restoreAllMocks())

it('opens with Ctrl+K and finds issues by reference from the cached list', async () => {
  mockApi({
    '/categories': [CATEGORY],
    '/issues?': { items: [issue()], total: 1 },
    '/me': new Response('{}', { status: 401 }),
  })
  renderAt('/', [{ path: '/', element: <CommandPalette /> }])
  fireEvent.keyDown(window, { key: 'k', ctrlKey: true })
  const box = await screen.findByRole('combobox')
  fireEvent.change(box, { target: { value: 'UE-00007' } })
  expect(await screen.findByRole('option', { name: /Broken streetlight in Echo Nagar/ })).toBeInTheDocument()
  fireEvent.keyDown(box, { key: 'Escape' })
  expect(screen.queryByRole('combobox')).not.toBeInTheDocument()
})

it('the tour showcases the busiest open issue and a verified fix', () => {
  const items = [
    issue({ id: 1, report_count: 2 }),
    issue({ id: 2, report_count: 9, status: 'closed' }),
    issue({ id: 3, report_count: 5, status: 'confirmed' }),
  ] as Parameters<typeof pickShowcase>[0]
  const ctx = pickShowcase(items)
  expect(ctx.busy?.id).toBe(3)
  expect(ctx.fixed?.id).toBe(2)
})

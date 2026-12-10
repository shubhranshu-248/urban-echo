import { screen } from '@testing-library/react'
import { afterEach, expect, it, vi } from 'vitest'
import { CATEGORY, issue, mockApi, renderAt } from '../../test/utils'
import { ExplorePage } from './ExplorePage'

// MapLibre needs WebGL; the list is the accessible equivalent and is what we test.
vi.mock('../../components/IssueMap', () => ({ IssueMap: () => <div data-testid="map" /> }))

afterEach(() => vi.restoreAllMocks())

it('lists open issues with status and evidence labels', async () => {
  const fetch = mockApi({ '/categories': [CATEGORY], '/issues?': { items: [issue()], total: 1 } })
  renderAt('/', [{ path: '/', element: <ExplorePage /> }])

  const link = await screen.findByRole('link', { name: /Broken streetlight in Echo Nagar/ })
  expect(link).toHaveAttribute('href', '/issues/7')
  expect(screen.getByText('Submitted')).toBeInTheDocument()
  expect(screen.getByText('Unreviewed')).toBeInTheDocument()
  expect(screen.getByText('(1 issue)')).toBeInTheDocument()
  // One fetch of every issue, as the cacheable public view; filters run in the browser.
  const issuesCall = fetch.mock.calls.map((c) => String(c[0])).find((u) => u.includes('/issues?'))
  expect(issuesCall).toContain('status=all')
  expect(issuesCall).toContain('public=1')
  expect(screen.getByText('Priority 42')).toBeInTheDocument()
})

it('filters the cached list by URL filters and shows an empty state', async () => {
  const fetch = mockApi({
    '/categories': [CATEGORY],
    '/issues?': {
      items: [issue(), issue({ id: 8, ref: 'UE-00008', title: 'Fixed light', status: 'closed' })],
      total: 2,
    },
  })
  renderAt('/?status=resolved', [{ path: '/', element: <ExplorePage /> }])
  expect(await screen.findByRole('link', { name: /Fixed light/ })).toBeInTheDocument()
  expect(screen.queryByRole('link', { name: /Broken streetlight in Echo Nagar/ })).not.toBeInTheDocument()
  expect(fetch.mock.calls.filter((c) => String(c[0]).includes('/issues?'))).toHaveLength(1)
})

it('shows an empty state when nothing matches the category', async () => {
  mockApi({ '/categories': [CATEGORY], '/issues?': { items: [issue()], total: 1 } })
  renderAt('/?category=potholes', [{ path: '/', element: <ExplorePage /> }])
  expect(await screen.findByText(/No issues match/)).toBeInTheDocument()
})

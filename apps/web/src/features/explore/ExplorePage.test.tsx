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
  const issuesCall = fetch.mock.calls.map((c) => String(c[0])).find((u) => u.includes('/issues?'))
  expect(issuesCall).toContain('status=open')
  expect(issuesCall).toContain('sort=priority')
  expect(screen.getByText('Priority 42')).toBeInTheDocument()
})

it('passes filters from the URL to the API and shows an empty state', async () => {
  const fetch = mockApi({ '/categories': [CATEGORY], '/issues?': { items: [], total: 0 } })
  renderAt('/?category=streetlight&status=all', [{ path: '/', element: <ExplorePage /> }])

  expect(await screen.findByText(/No issues match/)).toBeInTheDocument()
  const url = fetch.mock.calls.map((c) => String(c[0])).find((u) => u.includes('/issues?'))
  expect(url).toContain('status=all')
  expect(url).toContain('category=streetlight')
})

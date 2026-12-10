import { fireEvent, screen, waitFor } from '@testing-library/react'
import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { saveDraft, newDraft } from '../../lib/draft'
import { CATEGORY, candidate, mockApi, renderAt } from '../../test/utils'
import { ReportPage } from './ReportPage'

vi.mock('../../components/PinPicker', () => ({ PinPicker: () => <div data-testid="pin" /> }))

beforeEach(() => localStorage.clear())
afterEach(() => vi.restoreAllMocks())

const route = [{ path: '/report', element: <ReportPage /> }]

function restoreDraftAtPin() {
  saveDraft({ ...newDraft(), categoryId: 1, point: { lat: 21.146, lng: 79.088 } })
}

it('offers nearby issues first and links the report with the match reason', async () => {
  restoreDraftAtPin()
  const fetch = mockApi({
    '/categories': [CATEGORY],
    '/issues/nearby': [candidate()],
    '/reports': {
      report_id: 3,
      issue_id: 7,
      issue_ref: 'UE-00007',
      created_issue: false,
      held_for_review: false,
      pii_flags: [],
    },
  })
  renderAt('/report', route)

  expect(await screen.findByText(/restored your unsent draft/)).toBeInTheDocument()
  fireEvent.click(await screen.findByRole('button', { name: 'Next' }))
  expect(await screen.findByText('18 m away')).toBeInTheDocument()
  expect(screen.getByText('Strong match')).toBeInTheDocument()
  expect(screen.getByText('Mentions “pothole”')).toBeInTheDocument()
  fireEvent.click(screen.getByRole('button', { name: 'Yes, this one' }))

  expect(screen.getByText(/Adding to UE-00007/)).toBeInTheDocument()
  fireEvent.click(screen.getByLabelText('Got worse'))
  fireEvent.change(screen.getByLabelText('Describe what you see'), {
    target: { value: 'Still dark, now two poles out.' },
  })
  fireEvent.click(screen.getByRole('button', { name: 'Submit report' }))

  expect(await screen.findByText('Your report was added to UE-00007.')).toBeInTheDocument()
  const call = fetch.mock.calls.find((c) => String(c[0]).endsWith('/reports'))!
  const body = JSON.parse(String((call[1] as RequestInit).body)) as Record<string, unknown>
  expect(body).toMatchObject({
    issue_id: 7,
    observation_type: 'got_worse',
    match_reason: { distance_m: 18, rank: 0 },
  })
  expect(localStorage.getItem('ue.report-draft.v1')).toBeNull()
})

it('creates a new issue when nothing nearby matches', async () => {
  restoreDraftAtPin()
  const fetch = mockApi({
    '/categories': [CATEGORY],
    '/issues/nearby': [],
    '/reports': {
      report_id: 4,
      issue_id: 8,
      issue_ref: 'UE-00008',
      created_issue: true,
      held_for_review: true,
      pii_flags: ['phone_number'],
    },
  })
  renderAt('/report', route)

  fireEvent.click(await screen.findByRole('button', { name: 'Next' }))
  expect(await screen.findByText(/No similar open issues/)).toBeInTheDocument()
  fireEvent.click(screen.getByRole('button', { name: 'Next' }))
  fireEvent.click(screen.getByLabelText('Dark pedestrian crossing'))
  fireEvent.change(screen.getByLabelText('Describe what you see'), {
    target: { value: 'Call me on 9876543210 about it' },
  })
  fireEvent.click(screen.getByRole('button', { name: 'Submit report' }))

  expect(await screen.findByText(/You started UE-00008/)).toBeInTheDocument()
  expect(screen.getByText(/held for review/)).toBeInTheDocument()
  await waitFor(() => expect(fetch).toHaveBeenCalled())
  const call = fetch.mock.calls.find((c) => String(c[0]).endsWith('/reports'))!
  const body = JSON.parse(String((call[1] as RequestInit).body)) as Record<string, unknown>
  expect(body).toMatchObject({ issue_id: null, observation_type: 'new', hazard_flags: ['dark_crossing'] })
})

it('nudges towards a strong text match found after the description is typed', async () => {
  restoreDraftAtPin()
  vi.spyOn(globalThis, 'fetch').mockImplementation((input: RequestInfo | URL) => {
    const url = String(input)
    if (url.includes('/categories')) return Promise.resolve(new Response(JSON.stringify([CATEGORY])))
    if (url.includes('/issues/nearby'))
      return Promise.resolve(new Response(JSON.stringify(url.includes('q=') ? [candidate()] : [])))
    return Promise.reject(new Error(url))
  })
  renderAt('/report', route)

  fireEvent.click(await screen.findByRole('button', { name: 'Next' }))
  expect(await screen.findByText(/No similar open issues/)).toBeInTheDocument()
  fireEvent.click(screen.getByRole('button', { name: 'Next' }))
  fireEvent.change(screen.getByLabelText('Describe what you see'), {
    target: { value: 'Deep pothole by the school gate again' },
  })
  expect(
    await screen.findByText('This sounds like an existing issue', {}, { timeout: 3000 }),
  ).toBeInTheDocument()
  fireEvent.click(screen.getByRole('button', { name: 'Add my report to it' }))
  expect(screen.getByText(/Adding to UE-00007/)).toBeInTheDocument()
  expect(screen.queryByText('This sounds like an existing issue')).toBeNull()
})

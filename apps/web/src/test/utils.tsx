import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render } from '@testing-library/react'
import type { ReactNode } from 'react'
import { createMemoryRouter, RouterProvider } from 'react-router'
import { vi } from 'vitest'

/** Route fetch calls by URL substring; unknown URLs fail the test loudly. */
export function mockApi(routes: Record<string, unknown>) {
  return vi.spyOn(globalThis, 'fetch').mockImplementation((input: RequestInfo | URL) => {
    const url = typeof input === 'string' ? input : input instanceof URL ? input.href : input.url
    const key = Object.keys(routes)
      .sort((a, b) => b.length - a.length)
      .find((k) => url.includes(k))
    if (key === undefined) return Promise.reject(new Error(`unmocked ${url}`))
    const value = routes[key]
    if (value instanceof Response) return Promise.resolve(value.clone())
    return Promise.resolve(new Response(JSON.stringify(value)))
  })
}

export function renderAt(path: string, routes: { path: string; element: ReactNode }[]) {
  const router = createMemoryRouter(routes, { initialEntries: [path] })
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(
    <QueryClientProvider client={qc}>
      <RouterProvider router={router} />
    </QueryClientProvider>,
  )
}

export const CATEGORY = {
  id: 1,
  slug: 'streetlight',
  name: 'Broken streetlight',
  description: '',
  parent_id: null,
  match_radius_m: 40,
  recurrence_window_days: 180,
  watch_days: 30,
  base_severity: 30,
  privacy_sensitive: false,
  hazard_flags: [{ key: 'dark_crossing', label: 'Dark pedestrian crossing', weight: 20 }],
  is_active: true,
  sort_order: 1,
}

export function issue(overrides: Record<string, unknown> = {}) {
  return {
    id: 7,
    ref: 'UE-00007',
    title: 'Broken streetlight in Echo Nagar (demo)',
    category_id: 1,
    category_slug: 'streetlight',
    status: 'submitted',
    visibility: 'public',
    point: { lat: 21.146, lng: 79.088 },
    approximate_location: false,
    report_count: 2,
    severity: 50,
    confidence: 45,
    priority: 42,
    recurrence_count: 0,
    synthetic: false,
    evidence_levels: ['reported'],
    created_at: '2026-12-01T10:00:00Z',
    updated_at: '2026-12-02T10:00:00Z',
    last_observed_at: '2026-12-02T10:00:00Z',
    ...overrides,
  }
}

export function candidate(overrides: Record<string, unknown> = {}) {
  return {
    ...issue(),
    distance_m: 18,
    same_category: true,
    match_score: 92,
    match_band: 'strong',
    match_reasons: [
      { key: 'distance', metres: 18 },
      { key: 'same_category' },
      { key: 'shared_words', words: ['pothole'] },
      { key: 'last_seen', days: 2 },
    ],
    ...overrides,
  }
}

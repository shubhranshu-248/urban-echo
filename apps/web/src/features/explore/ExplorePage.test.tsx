import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen } from '@testing-library/react'
import { afterEach, expect, it, vi } from 'vitest'
import { ExplorePage } from './ExplorePage'

afterEach(() => vi.restoreAllMocks())

it('lists categories from the API', async () => {
  vi.spyOn(globalThis, 'fetch').mockResolvedValue(
    new Response(
      JSON.stringify([{ id: 1, slug: 'streetlight', name: 'Broken streetlight', description: '' }]),
    ),
  )
  render(
    <QueryClientProvider client={new QueryClient()}>
      <ExplorePage />
    </QueryClientProvider>,
  )
  expect(await screen.findByText('Broken streetlight')).toBeInTheDocument()
  expect(screen.getByRole('heading', { level: 1 })).toHaveTextContent('neighbourhood')
})

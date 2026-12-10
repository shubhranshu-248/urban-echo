import { createSyncStoragePersister } from '@tanstack/query-sync-storage-persister'
import { QueryClient } from '@tanstack/react-query'
import { PersistQueryClientProvider } from '@tanstack/react-query-persist-client'
import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { RouterProvider } from 'react-router'
import { preloadPages, router } from './app/router'
import './i18n'
import './index.css'

const DAY = 24 * 60 * 60_000

const queryClient = new QueryClient({
  defaultOptions: {
    queries: { refetchOnWindowFocus: false, staleTime: 20_000, gcTime: DAY },
  },
})

// Public data (the map, issue pages, categories) is kept between visits, so a return
// visit paints at once from storage while fresh data loads behind it. Personal data
// is never written to storage.
const persister = createSyncStoragePersister({ storage: window.localStorage, key: 'ue_cache' })

const idle = window.requestIdleCallback ?? ((cb: () => void) => window.setTimeout(cb, 1500))
idle(() => preloadPages())

// Installable and usable offline with the last data seen. Production only, so local
// development never serves stale code.
if (import.meta.env.PROD && 'serviceWorker' in navigator)
  idle(() => void navigator.serviceWorker.register('/sw.js').catch(() => undefined))

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <PersistQueryClientProvider
      client={queryClient}
      persistOptions={{
        persister,
        maxAge: DAY,
        buster: __APP_VERSION__,
        dehydrateOptions: {
          shouldDehydrateQuery: (q) => q.state.status === 'success' && q.meta?.persist === true,
        },
      }}
    >
      <RouterProvider router={router} />
    </PersistQueryClientProvider>
  </StrictMode>,
)

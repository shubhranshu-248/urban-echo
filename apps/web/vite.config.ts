/// <reference types="vitest/config" />
import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { defineConfig, type Plugin } from 'vite'

// In development the API runs on :8000 and is proxied under /api, so the browser sees
// one origin, exactly like production (where Vercel rewrites /api to the API project).
const version = process.env.VERCEL_GIT_COMMIT_SHA?.slice(0, 7) ?? `dev-${Date.now()}`

// Lists every built file so the service worker can make the whole app available offline,
// including pages and the map that the first visit never opened.
function assetManifest(): Plugin {
  return {
    name: 'ue-asset-manifest',
    apply: 'build',
    generateBundle(_, bundle) {
      const files = Object.keys(bundle)
        .filter((f) => f.startsWith('assets/') && !f.endsWith('.map'))
        .map((f) => `/${f}`)
      this.emitFile({
        type: 'asset',
        fileName: 'asset-manifest.json',
        source: JSON.stringify({ version, files }),
      })
    },
  }
}

export default defineConfig({
  plugins: [react(), tailwindcss(), assetManifest()],
  define: { __APP_VERSION__: JSON.stringify(version) },
  server: {
    proxy: { '/api': { target: 'http://localhost:8000', changeOrigin: false } },
  },
  test: {
    environment: 'jsdom',
    setupFiles: ['./src/test-setup.ts'],
  },
})

/**
 * MapLibre v6 loads its parsing worker from a separate file next to its own module.
 * Bundlers move the module but not the worker, so tiles never render. Point it at the
 * worker file that Vite emits as an asset.
 */
import { setWorkerUrl } from 'maplibre-gl'
import workerUrl from 'maplibre-gl/dist/maplibre-gl-worker.mjs?url'

setWorkerUrl(workerUrl)

export * from 'maplibre-gl'

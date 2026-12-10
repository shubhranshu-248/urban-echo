import { useTranslation } from 'react-i18next'
import type { FeatureCollection } from 'geojson'
import { LngLatBounds, Map as MLMap, NavigationControl, type GeoJSONSource } from '../lib/maplibre'
import 'maplibre-gl/dist/maplibre-gl.css'
import { useEffect, useRef } from 'react'
import type { Pulse } from '../api/hooks'
import { MAP_STYLE, NAGPUR_CENTER } from '../lib/geo'

type Hotspot = Pulse['hotspots'][number]

/**
 * Grid cells with several open issues, drawn as circles whose area follows the count.
 * Cells below the privacy minimum never reach the browser. The ranked list beside the
 * map is the accessible equivalent, so the map is labelled as a duplicate (not hidden, since its controls take focus).
 */
export function HotspotMap({ hotspots }: { hotspots: Hotspot[] }) {
  const { t } = useTranslation()
  const ref = useRef<HTMLDivElement>(null)
  const mapRef = useRef<MLMap | null>(null)
  const latest = useRef(hotspots)

  useEffect(() => {
    if (!ref.current) return
    const map = new MLMap({ container: ref.current, style: MAP_STYLE, center: NAGPUR_CENTER, zoom: 13 })
    map.addControl(new NavigationControl({ showCompass: false }), 'top-right')
    map.on('load', () => {
      map.addSource('hotspots', { type: 'geojson', data: toGeoJSON([]) })
      map.addLayer({
        id: 'hotspots',
        type: 'circle',
        source: 'hotspots',
        paint: {
          'circle-color': '#b45309',
          'circle-opacity': 0.55,
          'circle-stroke-color': '#ffffff',
          'circle-stroke-width': 2,
          // area ∝ count: radius grows with the square root
          'circle-radius': ['*', 7, ['sqrt', ['get', 'issues']]],
        },
      })
      map.addLayer({
        id: 'hotspot-count',
        type: 'symbol',
        source: 'hotspots',
        layout: { 'text-field': ['to-string', ['get', 'issues']], 'text-size': 12 },
        paint: { 'text-color': '#121e36' },
      })
      mapRef.current = map
      show(map, latest.current)
    })
    return () => {
      mapRef.current = null
      map.remove()
    }
  }, [])

  useEffect(() => {
    latest.current = hotspots
    if (mapRef.current) show(mapRef.current, hotspots)
  }, [hotspots])

  return (
    <div
      ref={ref}
      className="h-80 w-full rounded-xl border border-navy-100"
      role="region"
      aria-label={t('app.mapLabel')}
    />
  )
}

function show(map: MLMap, spots: Hotspot[]) {
  ;(map.getSource('hotspots') as GeoJSONSource | undefined)?.setData(toGeoJSON(spots))
  if (spots.length === 0) return
  const bounds = new LngLatBounds()
  for (const h of spots) bounds.extend([h.lng, h.lat])
  map.fitBounds(bounds, { padding: 40, maxZoom: 15, duration: 0 })
}

function toGeoJSON(spots: Hotspot[]): FeatureCollection {
  return {
    type: 'FeatureCollection',
    features: spots.map((h) => ({
      type: 'Feature',
      geometry: { type: 'Point', coordinates: [h.lng, h.lat] },
      properties: { issues: h.issues, category: h.top_category },
    })),
  }
}

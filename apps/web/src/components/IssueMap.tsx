import { useTranslation } from 'react-i18next'
import type { FeatureCollection, Point as GeoPoint } from 'geojson'
import { Map as MLMap, NavigationControl, type GeoJSONSource } from '../lib/maplibre'
import 'maplibre-gl/dist/maplibre-gl.css'
import { useEffect, useRef } from 'react'
import type { IssueSummary } from '../api/hooks'
import { MAP_STYLE, NAGPUR_CENTER } from '../lib/geo'

const OPEN = [
  'submitted',
  'under_review',
  'confirmed',
  'acknowledged',
  'assigned',
  'in_progress',
  'resolution_submitted',
]

/**
 * One marker per canonical issue (report 11), clustered at low zoom. The map is a visual
 * aid: every issue is also in the accessible list next to it, so the map is labelled as a duplicate (not hidden, since its controls take focus).
 */
export function IssueMap({
  issues,
  onSelect,
  onHover,
  className = 'h-[60vh] w-full',
}: {
  issues: IssueSummary[]
  onSelect: (id: number) => void
  /** Called when the pointer rests on an issue, e.g. to prefetch its page. */
  onHover?: (id: number) => void
  className?: string
}) {
  const { t } = useTranslation()
  const ref = useRef<HTMLDivElement>(null)
  const mapRef = useRef<MLMap | null>(null)
  const selectRef = useRef(onSelect)
  const hoverRef = useRef(onHover)
  useEffect(() => {
    selectRef.current = onSelect
    hoverRef.current = onHover
  })

  useEffect(() => {
    if (!ref.current) return
    const map = new MLMap({ container: ref.current, style: MAP_STYLE, center: NAGPUR_CENTER, zoom: 13 })
    map.addControl(new NavigationControl({ showCompass: false }), 'top-right')
    map.on('load', () => {
      map.addSource('issues', { type: 'geojson', data: toGeoJSON([]), cluster: true, clusterRadius: 40 })
      map.addLayer({
        id: 'clusters',
        type: 'circle',
        source: 'issues',
        filter: ['has', 'point_count'],
        paint: {
          'circle-color': '#1a2a49',
          'circle-radius': ['step', ['get', 'point_count'], 14, 10, 18, 50, 24],
          'circle-opacity': 0.85,
        },
      })
      map.addLayer({
        id: 'cluster-count',
        type: 'symbol',
        source: 'issues',
        filter: ['has', 'point_count'],
        layout: { 'text-field': ['get', 'point_count_abbreviated'], 'text-size': 12 },
        paint: { 'text-color': '#ffffff' },
      })
      map.addLayer({
        id: 'issue-points',
        type: 'circle',
        source: 'issues',
        filter: ['!', ['has', 'point_count']],
        paint: {
          'circle-radius': ['interpolate', ['linear'], ['get', 'severity'], 0, 6, 100, 11],
          'circle-color': ['case', ['get', 'open'], '#b45309', '#0f766e'],
          // Shape cue beyond colour: open issues get a thick ring, resolved a thin one.
          'circle-stroke-width': ['case', ['get', 'open'], 3, 1],
          'circle-stroke-color': '#ffffff',
        },
      })
      map.on('click', 'issue-points', (e) => {
        const id = e.features?.[0]?.properties?.id as number | undefined
        if (id !== undefined) selectRef.current(Number(id))
      })
      map.on('mouseenter', 'issue-points', (e) => {
        const id = e.features?.[0]?.properties?.id as number | undefined
        if (id !== undefined) hoverRef.current?.(Number(id))
      })
      map.on('click', 'clusters', (e) => {
        const f = e.features?.[0]
        if (!f) return
        const src = map.getSource('issues') as GeoJSONSource
        void src
          .getClusterExpansionZoom(f.properties.cluster_id as number)
          .then((zoom) =>
            map.easeTo({ center: (f.geometry as GeoPoint).coordinates as [number, number], zoom }),
          )
      })
      for (const layer of ['issue-points', 'clusters']) {
        map.on('mouseenter', layer, () => (map.getCanvas().style.cursor = 'pointer'))
        map.on('mouseleave', layer, () => (map.getCanvas().style.cursor = ''))
      }
      mapRef.current = map
    })
    return () => {
      mapRef.current = null
      map.remove()
    }
  }, [])

  useEffect(() => {
    const apply = () =>
      (mapRef.current?.getSource('issues') as GeoJSONSource | undefined)?.setData(toGeoJSON(issues))
    if (mapRef.current) apply()
    else {
      const id = window.setInterval(() => {
        if (mapRef.current) {
          apply()
          window.clearInterval(id)
        }
      }, 200)
      return () => window.clearInterval(id)
    }
  }, [issues])

  return (
    <div
      ref={ref}
      className={`${className} rounded-xl border border-navy-100`}
      role="region"
      aria-label={t('app.mapLabel')}
    />
  )
}

function toGeoJSON(issues: IssueSummary[]): FeatureCollection {
  return {
    type: 'FeatureCollection',
    features: issues.map((i) => ({
      type: 'Feature',
      geometry: { type: 'Point', coordinates: [i.point.lng, i.point.lat] },
      properties: { id: i.id, severity: i.severity, open: OPEN.includes(i.status) },
    })),
  }
}

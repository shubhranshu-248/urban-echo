import { Map as MLMap, Marker, NavigationControl } from '../lib/maplibre'
import 'maplibre-gl/dist/maplibre-gl.css'
import { useEffect, useRef, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { MAP_STYLE, NAGPUR_CENTER } from '../lib/geo'

type Point = { lat: number; lng: number }

/**
 * Tap the map to drop a pin, drag to adjust, or use device location (with permission).
 * GPS is often inaccurate on low-end phones, so the pin is always adjustable (report 11).
 */
export function PinPicker({
  value,
  onChange,
  radiusM,
}: {
  value: Point | null
  onChange: (p: Point) => void
  /** When set, a shaded circle of this radius is drawn around the pin (watch zones). */
  radiusM?: number
}) {
  const { t } = useTranslation()
  const ref = useRef<HTMLDivElement>(null)
  const mapRef = useRef<MLMap | null>(null)
  const markerRef = useRef<Marker | null>(null)
  const changeRef = useRef(onChange)
  useEffect(() => {
    changeRef.current = onChange
  })
  const [locating, setLocating] = useState(false)
  const [geoError, setGeoError] = useState<string | null>(null)

  useEffect(() => {
    if (!ref.current) return
    const map = new MLMap({
      container: ref.current,
      style: MAP_STYLE,
      center: value ? [value.lng, value.lat] : NAGPUR_CENTER,
      zoom: value ? 17 : 14,
    })
    map.addControl(new NavigationControl({ showCompass: false }), 'top-right')
    map.on('click', (e) => changeRef.current({ lat: round(e.lngLat.lat), lng: round(e.lngLat.lng) }))
    mapRef.current = map
    return () => map.remove()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  useEffect(() => {
    const map = mapRef.current
    if (!map) return
    if (!value) {
      markerRef.current?.remove()
      markerRef.current = null
      return
    }
    if (!markerRef.current) {
      markerRef.current = new Marker({ color: '#b45309', draggable: true })
        .setLngLat([value.lng, value.lat])
        .addTo(map)
      markerRef.current.on('dragend', () => {
        const p = markerRef.current!.getLngLat()
        changeRef.current({ lat: round(p.lat), lng: round(p.lng) })
      })
    } else markerRef.current.setLngLat([value.lng, value.lat])
  }, [value])

  useEffect(() => {
    const map = mapRef.current
    if (!map || !radiusM) return
    const data = value ? circle(value, radiusM) : EMPTY
    const draw = () => {
      const src = map.getSource('zone') as { setData?: (d: unknown) => void } | undefined
      if (src?.setData) return src.setData(data)
      map.addSource('zone', { type: 'geojson', data })
      map.addLayer({
        id: 'zone-fill',
        type: 'fill',
        source: 'zone',
        paint: { 'fill-color': '#0d9488', 'fill-opacity': 0.12 },
      })
      map.addLayer({
        id: 'zone-line',
        type: 'line',
        source: 'zone',
        paint: { 'line-color': '#0d9488', 'line-width': 2 },
      })
    }
    if (map.isStyleLoaded()) draw()
    else map.once('load', draw)
  }, [value, radiusM])

  function locate() {
    if (!navigator.geolocation) return setGeoError(t('report.geoUnavailable'))
    setLocating(true)
    setGeoError(null)
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        setLocating(false)
        const p = { lat: round(pos.coords.latitude), lng: round(pos.coords.longitude) }
        changeRef.current(p)
        mapRef.current?.flyTo({ center: [p.lng, p.lat], zoom: 17 })
      },
      () => {
        setLocating(false)
        setGeoError(t('report.geoDenied'))
      },
      { enableHighAccuracy: true, timeout: 10_000 },
    )
  }

  return (
    <div>
      <div
        ref={ref}
        className="h-72 w-full rounded-xl border border-navy-100 sm:h-96"
        aria-label={t('report.mapLabel')}
        role="application"
      />
      <div className="mt-2 flex flex-wrap items-center gap-3 text-sm">
        <button
          type="button"
          onClick={locate}
          disabled={locating}
          className="rounded-md border border-navy-100 bg-white px-3 py-1.5 hover:bg-navy-50"
        >
          {locating ? t('report.locating') : t('report.useMyLocation')}
        </button>
        <span className="text-navy-700" aria-live="polite">
          {value
            ? t('report.pinAt', { lat: value.lat.toFixed(5), lng: value.lng.toFixed(5) })
            : t('report.tapMap')}
        </span>
        {geoError && <span className="text-amber-600">{geoError}</span>}
      </div>
    </div>
  )
}

const round = (n: number) => Math.round(n * 1e6) / 1e6

const EMPTY = { type: 'FeatureCollection' as const, features: [] }

/** A 64-point polygon approximating a circle; accurate enough at city scale. */
function circle(c: Point, radiusM: number) {
  const dLat = radiusM / 111_320
  const dLng = radiusM / (111_320 * Math.cos((c.lat * Math.PI) / 180))
  const ring = Array.from({ length: 65 }, (_, i) => {
    const a = (i / 64) * 2 * Math.PI
    return [c.lng + dLng * Math.cos(a), c.lat + dLat * Math.sin(a)]
  })
  return {
    type: 'Feature' as const,
    properties: {},
    geometry: { type: 'Polygon' as const, coordinates: [ring] },
  }
}

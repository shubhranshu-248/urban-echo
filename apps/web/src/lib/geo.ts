/** Map defaults for the Nagpur demo. Style URL is configurable (report 11: keep provider swappable). */
export const NAGPUR_CENTER: [number, number] = [79.0882, 21.1458]
export const MAP_STYLE: string =
  (import.meta.env.VITE_MAP_STYLE as string | undefined) ?? 'https://tiles.openfreemap.org/styles/liberty'

export function formatDistance(m: number): string {
  return m < 1000 ? `${Math.round(m)} m` : `${(m / 1000).toFixed(1)} km`
}

/** Service area for the demo (matches the API's UE_SERVICE_BBOX). Checked again server-side. */
export const SERVICE_BBOX = { minLng: 78.9, minLat: 20.95, maxLng: 79.25, maxLat: 21.3 }

export function inServiceArea(p: { lat: number; lng: number }): boolean {
  const b = SERVICE_BBOX
  return p.lng >= b.minLng && p.lng <= b.maxLng && p.lat >= b.minLat && p.lat <= b.maxLat
}

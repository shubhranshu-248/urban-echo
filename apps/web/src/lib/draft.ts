/** Report drafts survive reloads and dropped connections (report 17). Stored only on this device. */

const KEY = 'ue.report-draft.v1'

export type ReportDraft = {
  categoryId: number | null
  point: { lat: number; lng: number } | null
  description: string
  hazardFlags: string[]
  /** Existing issue the reporter chose to add to, if any. */
  linked: { id: number; ref: string; title: string; reason: Record<string, unknown> } | null
  observationType: 'new' | 'still_present' | 'looks_fixed' | 'got_worse'
  /** The reporter picked an issue of another category; the report adopts its category. */
  categoryChanged: boolean
  /** Already uploaded photos (ids are only usable by this user). */
  photos: { id: string; url: string }[]
  idempotencyKey: string
  savedAt: string
}

export function newDraft(): ReportDraft {
  return {
    categoryId: null,
    point: null,
    description: '',
    hazardFlags: [],
    linked: null,
    observationType: 'new',
    categoryChanged: false,
    photos: [],
    idempotencyKey: crypto.randomUUID(),
    savedAt: new Date().toISOString(),
  }
}

export function loadDraft(storage: Storage = localStorage): ReportDraft | null {
  try {
    const raw = storage.getItem(KEY)
    if (!raw) return null
    const d = JSON.parse(raw) as Partial<ReportDraft>
    if (typeof d.idempotencyKey !== 'string') return null
    return { ...newDraft(), ...d } as ReportDraft
  } catch {
    return null
  }
}

export function saveDraft(d: ReportDraft, storage: Storage = localStorage): void {
  storage.setItem(KEY, JSON.stringify({ ...d, savedAt: new Date().toISOString() }))
}

export function clearDraft(storage: Storage = localStorage): void {
  storage.removeItem(KEY)
}

export function isEmpty(d: ReportDraft): boolean {
  return d.categoryId === null && d.point === null && d.description.trim() === ''
}

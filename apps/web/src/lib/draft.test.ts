import { beforeEach, expect, it } from 'vitest'
import { clearDraft, isEmpty, loadDraft, newDraft, saveDraft } from './draft'
import { inServiceArea } from './geo'

beforeEach(() => localStorage.clear())

it('round-trips a draft and keeps its idempotency key', () => {
  const d = { ...newDraft(), description: 'Pothole by the bus stop' }
  saveDraft(d)
  const back = loadDraft()
  expect(back?.description).toBe('Pothole by the bus stop')
  expect(back?.idempotencyKey).toBe(d.idempotencyKey)
  clearDraft()
  expect(loadDraft()).toBeNull()
})

it('ignores corrupt drafts and fills fields added later', () => {
  localStorage.setItem('ue.report-draft.v1', '{not json')
  expect(loadDraft()).toBeNull()
  localStorage.setItem('ue.report-draft.v1', JSON.stringify({ idempotencyKey: 'k', description: 'x' }))
  expect(loadDraft()?.photos).toEqual([])
})

it('knows an empty draft and the service area', () => {
  expect(isEmpty(newDraft())).toBe(true)
  expect(inServiceArea({ lat: 21.146, lng: 79.088 })).toBe(true)
  expect(inServiceArea({ lat: 19.07, lng: 72.87 })).toBe(false)
})

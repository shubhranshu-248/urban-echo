import { createContext, useContext } from 'react'

export type TourApi = { start: () => void; active: boolean }
export const TourCtx = createContext<TourApi>({ start: () => {}, active: false })
export const useTour = () => useContext(TourCtx)

export const STEP_KEY = 'ue_tour_step'
export const SEEN_KEY = 'ue_tour_seen'

export function tourSeen() {
  return localStorage.getItem(SEEN_KEY) === '1'
}

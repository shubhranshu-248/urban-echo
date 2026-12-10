import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { useLocation } from 'react-router'
import { tourSeen, useTour } from './context'

/** A small, dismissible invitation on the first visit to the home page. Never blocks. */
export function TourPrompt() {
  const { t } = useTranslation()
  const tour = useTour()
  const location = useLocation()
  const [hidden, setHidden] = useState(tourSeen)
  if (hidden || tour.active || location.pathname !== '/') return null
  const dismiss = () => {
    localStorage.setItem('ue_tour_seen', '1')
    setHidden(true)
  }
  return (
    <div
      role="region"
      aria-label={t('tour.start')}
      className="fixed right-4 bottom-20 left-4 z-30 mx-auto max-w-sm rounded-xl border border-navy-100 bg-white p-4 shadow-xl sm:right-6 sm:bottom-6 sm:left-auto"
    >
      <p className="text-sm">{t('tour.prompt')}</p>
      <div className="mt-3 flex justify-end gap-2">
        <button type="button" onClick={dismiss} className="px-2 text-sm text-navy-700 underline">
          {t('tour.dismiss')}
        </button>
        <button
          type="button"
          onClick={() => {
            setHidden(true)
            tour.start()
          }}
          className="rounded-md bg-teal-600 px-3 py-1.5 text-sm font-medium text-white"
        >
          {t('tour.start')}
        </button>
      </div>
    </div>
  )
}

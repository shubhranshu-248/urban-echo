import { useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, useLocation, useNavigate } from 'react-router'
import { useAllIssues } from '../../api/hooks'
import { SEEN_KEY, STEP_KEY, TourCtx } from './context'
import { pickShowcase, STEPS } from './steps'

function stored(): number | null {
  const raw = sessionStorage.getItem(STEP_KEY)
  return raw === null ? null : Number(raw)
}

/**
 * A guided walk through the real app on real (labelled demo) data. It only navigates
 * and points; it never creates, changes or submits anything.
 */
export function TourProvider({ children }: { children: React.ReactNode }) {
  const [step, setStep] = useState<number | null>(stored)
  const all = useAllIssues()
  const ctx = useMemo(() => pickShowcase(all.data?.items ?? []), [all.data])
  const steps = useMemo(() => STEPS.filter((s) => s.route(ctx) !== null), [ctx])

  const go = useCallback((n: number | null) => {
    setStep(n)
    if (n === null) {
      sessionStorage.removeItem(STEP_KEY)
      localStorage.setItem(SEEN_KEY, '1')
    } else sessionStorage.setItem(STEP_KEY, String(n))
  }, [])
  const api = useMemo(() => ({ start: () => go(0), active: step !== null }), [go, step])
  const current = step !== null ? steps[Math.min(step, steps.length - 1)] : null

  return (
    <TourCtx.Provider value={api}>
      {children}
      {current && step !== null && (
        <TourOverlay
          key={current.id}
          index={Math.min(step, steps.length - 1)}
          total={steps.length}
          id={current.id}
          target={current.target}
          route={current.route(ctx)!}
          onBack={() => go(Math.max(0, step - 1))}
          onNext={() => go(step + 1 >= steps.length ? null : step + 1)}
          onClose={() => go(null)}
        />
      )}
    </TourCtx.Provider>
  )
}

function TourOverlay({
  index,
  total,
  id,
  target,
  route,
  onBack,
  onNext,
  onClose,
}: {
  index: number
  total: number
  id: string
  target?: string
  route: string
  onBack: () => void
  onNext: () => void
  onClose: () => void
}) {
  const { t } = useTranslation()
  const navigate = useNavigate()
  const location = useLocation()
  const [rect, setRect] = useState<DOMRect | null>(null)
  const card = useRef<HTMLDivElement>(null)
  const last = index === total - 1

  useEffect(() => {
    if (location.pathname !== route) void navigate(route)
  }, [location.pathname, navigate, route])

  // Find the target once the page has rendered it, bring it into view, then track it.
  useLayoutEffect(() => {
    if (!target) return
    let el: Element | null = null
    let tries = 0
    const reduce = window.matchMedia('(prefers-reduced-motion: reduce)').matches
    const measure = () => el && setRect(el.getBoundingClientRect())
    const find = window.setInterval(() => {
      el = document.querySelector(`[data-tour="${target}"]`)
      if (el || ++tries > 60) {
        window.clearInterval(find)
        if (!el) return
        const tall = el.getBoundingClientRect().height > window.innerHeight * 0.6
        el.scrollIntoView({ block: tall ? 'start' : 'center', behavior: reduce ? 'auto' : 'smooth' })
        window.setTimeout(measure, reduce ? 0 : 450)
      }
    }, 100)
    window.addEventListener('resize', measure)
    window.addEventListener('scroll', measure, true)
    return () => {
      window.clearInterval(find)
      window.removeEventListener('resize', measure)
      window.removeEventListener('scroll', measure, true)
    }
  }, [target, location.pathname])

  useEffect(() => card.current?.focus(), [id])

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose()
      else if (e.key === 'ArrowRight') onNext()
      else if (e.key === 'ArrowLeft' && index > 0) onBack()
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [index, onBack, onClose, onNext])

  const pad = 8
  const showSpot = Boolean(target && rect)
  const CARD_H = 250
  let cardStyle: React.CSSProperties = {}
  if (showSpot && rect && window.innerWidth >= 640) {
    const left = Math.max(16, Math.min(rect.left, window.innerWidth - 400))
    if (window.innerHeight - rect.bottom >= CARD_H + 24)
      cardStyle = { position: 'fixed', left, top: rect.bottom + pad + 12 }
    else if (rect.top >= CARD_H + 24)
      cardStyle = { position: 'fixed', left, top: rect.top - pad - 12 - CARD_H }
    // The target fills the screen: float the card in a corner over it.
    else cardStyle = { position: 'fixed', right: 24, bottom: 24 }
  }

  return (
    <div className="fixed inset-0 z-50" aria-live="polite">
      {/* Blocks clicks on the page while the tour is open; the tour never changes data. */}
      <div className="absolute inset-0" onClick={onClose} aria-hidden="true" />
      {showSpot && rect ? (
        <div
          aria-hidden="true"
          className="pointer-events-none fixed rounded-xl ring-2 ring-teal-600 transition-all duration-300 motion-reduce:transition-none"
          style={{
            left: rect.left - pad,
            top: rect.top - pad,
            width: rect.width + pad * 2,
            height: rect.height + pad * 2,
            boxShadow: '0 0 0 9999px rgba(18, 30, 54, 0.62)',
          }}
        />
      ) : (
        <div aria-hidden="true" className="pointer-events-none fixed inset-0 bg-navy-900/60" />
      )}
      <div
        ref={card}
        tabIndex={-1}
        role="dialog"
        aria-modal="true"
        aria-labelledby="tour-title"
        style={cardStyle}
        className={`${
          Object.keys(cardStyle).length
            ? 'max-h-[250px] w-96 overflow-y-auto'
            : 'fixed inset-x-4 bottom-24 mx-auto max-w-md sm:top-1/3 sm:bottom-auto'
        } rounded-xl bg-white p-5 shadow-2xl outline-none`}
      >
        <p className="text-xs font-medium uppercase tracking-wide text-teal-600">
          {t('tour.progress', { n: index + 1, total })}
        </p>
        <h2 id="tour-title" className="mt-1 text-lg font-semibold">
          {t(`tour.steps.${id}.title`)}
        </h2>
        <p className="mt-2 text-sm text-navy-700">{t(`tour.steps.${id}.body`)}</p>
        <div className="mt-3 h-1 overflow-hidden rounded bg-navy-50" aria-hidden="true">
          <div
            className="h-full bg-teal-600 transition-all"
            style={{ width: `${((index + 1) / total) * 100}%` }}
          />
        </div>
        <div className="mt-4 flex items-center justify-between gap-2">
          <button type="button" onClick={onClose} className="text-sm text-navy-700 underline">
            {last ? t('tour.close') : t('tour.skip')}
          </button>
          <div className="flex gap-2">
            {index > 0 && (
              <button
                type="button"
                onClick={onBack}
                className="rounded-md border border-navy-100 px-3 py-1.5 text-sm hover:bg-navy-50"
              >
                {t('tour.back')}
              </button>
            )}
            {last ? (
              <Link
                to="/register"
                onClick={onClose}
                className="rounded-md bg-teal-600 px-3 py-1.5 text-sm font-medium text-white"
              >
                {t('tour.join')}
              </Link>
            ) : (
              <button
                type="button"
                onClick={onNext}
                className="rounded-md bg-navy-900 px-3 py-1.5 text-sm font-medium text-white hover:bg-navy-800"
              >
                {t('tour.next')}
              </button>
            )}
          </div>
        </div>
      </div>
    </div>
  )
}

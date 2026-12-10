import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { useNavigate } from 'react-router'
import { useAllIssues, useCategories, useDemoLogin, useMe, type DemoRole } from '../../api/hooks'
import { useTour } from '../tour/context'

type Item = {
  id: string
  group: string
  label: string
  hint?: string
  to?: string
  tour?: true
  demo?: DemoRole
}

const DEMO_HOME: Record<DemoRole, string> = {
  moderator: '/workspace?tab=moderation',
  partner: '/workspace?tab=fieldwork',
  resolver: '/field',
}

/**
 * Ctrl/Cmd+K (or "/") opens a palette over the cached issue list, pages and
 * categories, so any issue is two keystrokes away without a network request.
 */
export function CommandPalette() {
  const { t } = useTranslation()
  const navigate = useNavigate()
  const [open, setOpen] = useState(false)
  const [q, setQ] = useState('')
  const [active, setActive] = useState(0)
  const input = useRef<HTMLInputElement>(null)
  const returnFocus = useRef<HTMLElement | null>(null)
  const issues = useAllIssues()
  const categories = useCategories()
  const me = useMe().data
  const tour = useTour()
  const demoLogin = useDemoLogin()

  const close = useCallback(() => {
    setOpen(false)
    setQ('')
    setActive(0)
    returnFocus.current?.focus()
  }, [])

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const typing = e.target instanceof HTMLElement && /^(INPUT|TEXTAREA|SELECT)$/.test(e.target.tagName)
      if ((e.key === 'k' && (e.metaKey || e.ctrlKey)) || (e.key === '/' && !typing && !open)) {
        e.preventDefault()
        returnFocus.current = document.activeElement as HTMLElement | null
        setOpen((o) => !o)
      }
    }
    const onOpen = () => {
      returnFocus.current = document.activeElement as HTMLElement | null
      setOpen(true)
    }
    window.addEventListener('keydown', onKey)
    window.addEventListener('ue:palette', onOpen)
    return () => {
      window.removeEventListener('keydown', onKey)
      window.removeEventListener('ue:palette', onOpen)
    }
  }, [open])

  useEffect(() => {
    if (open) input.current?.focus()
  }, [open])

  const items = useMemo<Item[]>(() => {
    const go = (to: string) => ({ to })
    const pages: Item[] = [
      { id: 'p-explore', group: t('palette.pages'), label: t('nav.explore'), ...go('/') },
      { id: 'p-insights', group: t('palette.pages'), label: t('nav.insights'), ...go('/insights') },
      {
        id: 'p-transparency',
        group: t('palette.pages'),
        label: t('transparency.title'),
        ...go('/transparency'),
      },
      { id: 'p-developers', group: t('palette.pages'), label: t('dev.title'), ...go('/developers') },
      { id: 'p-report', group: t('palette.pages'), label: t('nav.report'), ...go('/report') },
      ...(me
        ? [{ id: 'p-activity', group: t('palette.pages'), label: t('nav.activity'), ...go('/activity') }]
        : []),
      ...(me && me.role !== 'resident'
        ? [{ id: 'p-workspace', group: t('palette.pages'), label: t('nav.workspace'), ...go('/workspace') }]
        : []),
      ...(me ? [{ id: 'p-inbox', group: t('palette.pages'), label: t('nav.inbox'), ...go('/inbox') }] : []),
      ...(me
        ? [{ id: 'p-places', group: t('palette.pages'), label: t('nav.places'), ...go('/places') }]
        : []),
      ...(me
        ? [{ id: 'p-circles', group: t('palette.pages'), label: t('circles.title'), ...go('/circles') }]
        : []),
      ...(me && ['partner', 'resolver', 'admin'].includes(me.role)
        ? [{ id: 'p-field', group: t('palette.pages'), label: t('nav.field'), ...go('/field') }]
        : []),
      ...(!me || me.is_demo
        ? (['moderator', 'partner', 'resolver'] as const).map((role) => ({
            id: `d-${role}`,
            group: t('palette.pages'),
            label: t('palette.tryRole', { role: t(`demo.${role}`) }),
            hint: t(`demo.${role}Hint`),
            demo: role,
          }))
        : []),
      {
        id: 'p-tour',
        group: t('palette.pages'),
        label: t('tour.start'),
        tour: true,
      },
    ]
    const cats: Item[] = (categories.data ?? []).map((c) => ({
      id: `c-${c.slug}`,
      group: t('palette.categories'),
      label: t(`category.${c.slug}`, { defaultValue: c.name }),
      hint: t('palette.showOnMap'),
      ...go(`/?category=${c.slug}`),
    }))
    const needle = q.trim().toLowerCase()
    const issueItems: Item[] = (issues.data?.items ?? [])
      .filter(
        (i) => needle && (i.ref.toLowerCase().includes(needle) || i.title.toLowerCase().includes(needle)),
      )
      .slice(0, 8)
      .map((i) => ({
        id: `i-${i.id}`,
        group: t('palette.issues'),
        label: i.title,
        hint: `${i.ref} · ${t(`issueStatus.${i.status}`)}`,
        ...go(`/issues/${i.id}`),
      }))
    const match = (it: Item) => !needle || it.label.toLowerCase().includes(needle)
    return [...issueItems, ...pages.filter(match), ...cats.filter(match)]
  }, [categories.data, issues.data, me, q, t])

  const run = (it: Item) => {
    close()
    if (it.tour) tour.start()
    else if (it.demo) {
      const role = it.demo
      demoLogin.mutate(role, { onSuccess: () => void navigate(DEMO_HOME[role]) })
    } else if (it.to) void navigate(it.to)
  }

  if (!open) return null
  const current = items[Math.min(active, items.length - 1)]

  return (
    <div
      className="fixed inset-0 z-50 flex items-start justify-center bg-navy-900/50 p-4 pt-[12vh]"
      onClick={close}
    >
      <div
        role="dialog"
        aria-modal="true"
        aria-label={t('palette.title')}
        className="w-full max-w-xl overflow-hidden rounded-xl bg-white shadow-2xl"
        onClick={(e) => e.stopPropagation()}
      >
        <input
          ref={input}
          role="combobox"
          aria-expanded="true"
          aria-controls="palette-list"
          aria-activedescendant={current ? `palette-${current.id}` : undefined}
          value={q}
          onChange={(e) => {
            setQ(e.target.value)
            setActive(0)
          }}
          onKeyDown={(e) => {
            if (e.key === 'Escape') close()
            else if (e.key === 'ArrowDown') {
              e.preventDefault()
              setActive((a) => Math.min(a + 1, items.length - 1))
            } else if (e.key === 'ArrowUp') {
              e.preventDefault()
              setActive((a) => Math.max(a - 1, 0))
            } else if (e.key === 'Enter' && current) run(current)
          }}
          placeholder={t('palette.placeholder')}
          className="w-full border-b border-navy-100 px-4 py-3 text-base outline-none"
        />
        <ul id="palette-list" role="listbox" className="max-h-[50vh] overflow-y-auto py-1">
          {items.length === 0 && <li className="px-4 py-3 text-sm text-navy-700">{t('palette.empty')}</li>}
          {items.map((it, i) => (
            <li
              key={it.id}
              id={`palette-${it.id}`}
              role="option"
              aria-selected={i === active}
              onMouseEnter={() => setActive(i)}
              onClick={() => run(it)}
              className={`flex cursor-pointer items-center justify-between gap-3 px-4 py-2 text-sm ${
                i === active ? 'bg-navy-50' : ''
              }`}
            >
              <span className="min-w-0">
                <span className="block truncate font-medium">{it.label}</span>
                {it.hint && <span className="text-xs text-navy-700">{it.hint}</span>}
              </span>
              <span className="shrink-0 text-xs text-navy-700">{it.group}</span>
            </li>
          ))}
        </ul>
        <p className="border-t border-navy-100 px-4 py-2 text-xs text-navy-700">{t('palette.keys')}</p>
      </div>
    </div>
  )
}

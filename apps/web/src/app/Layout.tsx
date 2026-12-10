import { useSyncExternalStore } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, NavLink, Outlet, useNavigate } from 'react-router'
import { useHealth, useLogout, useMe, useUnread } from '../api/hooks'
import { CommandPalette } from '../features/command/CommandPalette'
import { TourPrompt } from '../features/tour/TourPrompt'
import { TourProvider } from '../features/tour/Tour'

const linkClass = ({ isActive }: { isActive: boolean }) =>
  `rounded-md px-3 py-2 text-sm font-medium ${
    isActive ? 'bg-navy-700 text-white' : 'text-navy-100 hover:bg-navy-700/60 hover:text-white'
  }`

export function Layout() {
  const { t } = useTranslation()
  const me = useMe()
  const logout = useLogout()
  const navigate = useNavigate()
  const isStaff = me.data && me.data.role !== 'resident'
  const isCrew = me.data?.role === 'resolver'

  return (
    <TourProvider>
      <div className="flex min-h-screen flex-col">
        <a href="#main" className="sr-only focus:not-sr-only focus:absolute focus:p-2">
          {t('app.skipToContent')}
        </a>
        <header className="bg-navy-800 text-white print:hidden">
          <div className="mx-auto flex max-w-6xl flex-wrap items-center gap-4 px-4 py-3">
            <Link to="/" className="flex items-center gap-2">
              <img src="/favicon.svg" alt="" className="h-8 w-8" />
              <span>
                <span className="block font-semibold leading-tight">{t('app.name')}</span>
                <span className="block text-xs text-navy-100">{t('app.tagline')}</span>
              </span>
            </Link>
            <nav aria-label={t('nav.menu')} className="hidden flex-1 flex-wrap gap-1 sm:flex">
              <NavLink to="/" end className={linkClass}>
                {t('nav.explore')}
              </NavLink>
              <NavLink to="/report" className={linkClass}>
                {t('nav.report')}
              </NavLink>
              <NavLink to="/insights" className={linkClass}>
                {t('nav.insights')}
              </NavLink>
              {me.data && (
                <NavLink to="/activity" className={linkClass}>
                  {t('nav.activity')}
                </NavLink>
              )}
              {me.data && (
                <NavLink to="/places" className={linkClass}>
                  {t('nav.places')}
                </NavLink>
              )}
              {me.data && !isStaff && (
                <NavLink to="/circles" className={linkClass}>
                  {t('nav.circles')}
                </NavLink>
              )}
              {isStaff && (
                <NavLink to="/workspace" className={linkClass}>
                  {t('nav.workspace')}
                </NavLink>
              )}
              {isCrew && (
                <NavLink to="/field" className={linkClass}>
                  {t('nav.field')}
                </NavLink>
              )}
            </nav>
            <span className="flex-1 sm:hidden" />
            <button
              type="button"
              onClick={() => window.dispatchEvent(new Event('ue:palette'))}
              className="flex items-center gap-2 rounded-md border border-navy-100/40 px-2.5 py-1.5 text-sm text-navy-100 hover:bg-navy-700"
            >
              <span aria-hidden="true">⌕</span>
              <span className="hidden md:inline">{t('palette.button')}</span>
              <kbd className="hidden rounded bg-navy-700 px-1.5 text-[10px] md:inline">
                {t('palette.shortcut')}
              </kbd>
            </button>
            {me.data?.is_demo && (
              <span
                title={t('demo.badgeHint')}
                className="rounded-full border border-amber-600 bg-amber-50 px-2 py-0.5 text-xs font-medium text-amber-600"
              >
                {t('nav.demoBadge')} · {t(`demo.${me.data.role}`)}
              </span>
            )}
            {me.data && <InboxBell />}
            {me.data ? (
              <button
                type="button"
                className="rounded-md border border-navy-100/40 px-3 py-1.5 text-sm hover:bg-navy-700"
                onClick={() => logout.mutate(undefined, { onSuccess: () => void navigate('/') })}
              >
                {t('nav.signOut')}
              </button>
            ) : (
              <Link
                to="/login"
                className="rounded-md bg-teal-600 px-3 py-1.5 text-sm font-medium hover:bg-teal-600/90"
              >
                {t('nav.signIn')}
              </Link>
            )}
          </div>
        </header>
        <div
          role="note"
          className="border-b border-amber-600/30 bg-amber-50 px-4 py-2 text-center text-xs text-amber-600"
        >
          {t('app.prototypeBanner')}
        </div>
        <OfflineNote />
        <main id="main" className="flex-1">
          <Outlet />
        </main>
        <footer className="border-t border-navy-100 px-4 pt-4 pb-20 text-center text-xs text-navy-700 sm:pb-4 print:hidden">
          <span className="flex flex-wrap items-center justify-center gap-x-4 gap-y-1">
            <ApiStatus />
            <Link to="/transparency" className="underline">
              {t('nav.transparency')}
            </Link>
            <Link to="/developers" className="underline">
              {t('nav.developers')}
            </Link>
          </span>
        </footer>
        <TabBar signedIn={Boolean(me.data)} staff={Boolean(isStaff)} crew={isCrew} />
        <CommandPalette />
        <TourPrompt />
      </div>
    </TourProvider>
  )
}

const tabClass = ({ isActive }: { isActive: boolean }) =>
  `flex flex-1 flex-col items-center gap-0.5 py-2 text-[11px] font-medium ${
    isActive ? 'text-teal-600' : 'text-navy-700'
  }`

/** On phones the main destinations sit under the thumb, like an installed app. */
function TabBar({ signedIn, staff, crew }: { signedIn: boolean; staff: boolean; crew: boolean }) {
  const { t } = useTranslation()
  return (
    <nav
      aria-label={t('nav.menu')}
      className="fixed inset-x-0 bottom-0 z-20 flex border-t print:hidden border-navy-100 bg-white/95 pb-[env(safe-area-inset-bottom)] backdrop-blur sm:hidden"
    >
      <NavLink to="/" end className={tabClass}>
        <span aria-hidden="true" className="text-lg leading-none">
          ◎
        </span>
        {t('nav.explore')}
      </NavLink>
      <NavLink to="/insights" className={tabClass}>
        <span aria-hidden="true" className="text-lg leading-none">
          ▥
        </span>
        {t('nav.insights')}
      </NavLink>
      <NavLink to="/report" className={tabClass}>
        <span
          aria-hidden="true"
          className="-mt-5 flex h-11 w-11 items-center justify-center rounded-full bg-teal-600 text-2xl leading-none text-white shadow-lg"
        >
          +
        </span>
        {t('nav.report')}
      </NavLink>
      {signedIn ? (
        <NavLink to="/activity" className={tabClass}>
          <span aria-hidden="true" className="text-lg leading-none">
            ☰
          </span>
          {t('nav.activity')}
        </NavLink>
      ) : (
        <NavLink to="/login" className={tabClass}>
          <span aria-hidden="true" className="text-lg leading-none">
            →
          </span>
          {t('nav.signIn')}
        </NavLink>
      )}
      {staff && (
        <NavLink to={crew ? '/field' : '/workspace'} className={tabClass}>
          <span aria-hidden="true" className="text-lg leading-none">
            ▣
          </span>
          {crew ? t('nav.field') : t('nav.workspace')}
        </NavLink>
      )}
    </nav>
  )
}

/** Unread count polls once a minute and on focus; the badge is announced with the link. */
function InboxBell() {
  const { t } = useTranslation()
  const unread = useUnread(true).data ?? 0
  return (
    <NavLink
      to="/inbox"
      aria-label={unread ? t('nav.inboxUnread', { count: unread }) : t('nav.inbox')}
      className="relative rounded-md border border-navy-100/40 px-2.5 py-1.5 text-sm text-navy-100 hover:bg-navy-700"
    >
      <span aria-hidden="true">🔔</span>
      {unread > 0 && (
        <span
          aria-hidden="true"
          className="absolute -top-1.5 -right-1.5 min-w-5 rounded-full bg-amber-600 px-1 text-center text-[11px] font-semibold leading-5 text-white"
        >
          {unread > 99 ? '99+' : unread}
        </span>
      )}
    </NavLink>
  )
}

const subscribeOnline = (cb: () => void) => {
  window.addEventListener('online', cb)
  window.addEventListener('offline', cb)
  return () => {
    window.removeEventListener('online', cb)
    window.removeEventListener('offline', cb)
  }
}

/** Offline, the app keeps showing the last data it saw; say so plainly. */
function OfflineNote() {
  const { t } = useTranslation()
  const online = useSyncExternalStore(
    subscribeOnline,
    () => navigator.onLine,
    () => true,
  )
  if (online) return null
  return (
    <div role="status" className="bg-navy-900 px-4 py-2 text-center text-xs text-white">
      {t('app.offline')}
    </div>
  )
}

function ApiStatus() {
  const { t } = useTranslation()
  const health = useHealth()
  if (health.isPending) return <span>{t('common.loading')}</span>
  const ok = health.data?.status === 'ok'
  return (
    <span className="inline-flex items-center gap-2">
      <span aria-hidden="true" className={`h-2 w-2 rounded-full ${ok ? 'bg-teal-600' : 'bg-amber-600'}`} />
      {ok ? `${t('status.apiOk')} · v${health.data?.version}` : t('status.apiDown')}
    </span>
  )
}

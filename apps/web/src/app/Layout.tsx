import { useTranslation } from 'react-i18next'
import { Link, NavLink, Outlet, useNavigate } from 'react-router'
import { useHealth, useLogout, useMe } from '../api/hooks'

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

  return (
    <div className="flex min-h-screen flex-col">
      <a href="#main" className="sr-only focus:not-sr-only focus:absolute focus:p-2">
        {t('app.skipToContent')}
      </a>
      <header className="bg-navy-800 text-white">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center gap-4 px-4 py-3">
          <Link to="/" className="flex items-center gap-2">
            <img src="/favicon.svg" alt="" className="h-8 w-8" />
            <span>
              <span className="block font-semibold leading-tight">{t('app.name')}</span>
              <span className="block text-xs text-navy-100">{t('app.tagline')}</span>
            </span>
          </Link>
          <nav aria-label={t('nav.menu')} className="flex flex-1 flex-wrap gap-1">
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
            {isStaff && (
              <NavLink to="/workspace" className={linkClass}>
                {t('nav.workspace')}
              </NavLink>
            )}
          </nav>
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
      <main id="main" className="flex-1">
        <Outlet />
      </main>
      <footer className="border-t border-navy-100 px-4 py-4 text-center text-xs text-navy-700">
        <ApiStatus />
      </footer>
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

import { useTranslation } from 'react-i18next'
import { Navigate, Outlet, useLocation } from 'react-router'
import { useMe, type Me } from '../api/hooks'

/**
 * UI convenience only: hides pages a user cannot use. The API enforces every
 * permission itself (report 5: hiding a button is not security).
 */
export function RequireAuth({ roles }: { roles?: Me['role'][] }) {
  const { t } = useTranslation()
  const me = useMe()
  const location = useLocation()
  if (me.isPending) return <p className="p-6">{t('common.loading')}</p>
  if (!me.data) return <Navigate to="/login" replace state={{ from: location.pathname }} />
  if (roles && !roles.includes(me.data.role)) return <Navigate to="/" replace />
  return <Outlet />
}

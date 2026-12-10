import { useTranslation } from 'react-i18next'
import { useNavigate } from 'react-router'
import { ApiError } from '../../api/client'
import { useDemoLogin, type DemoRole } from '../../api/hooks'

const ROLES: { role: DemoRole; icon: string; to: string }[] = [
  { role: 'moderator', icon: '⚖', to: '/workspace?tab=moderation' },
  { role: 'partner', icon: '🏛', to: '/workspace?tab=fieldwork' },
  { role: 'resolver', icon: '🦺', to: '/field' },
]

/** One click into the staff side, for judges and curious residents alike. */
export function DemoRoles() {
  const { t } = useTranslation()
  const demo = useDemoLogin()
  const navigate = useNavigate()
  return (
    <section
      className="rounded-xl border border-dashed border-navy-100 bg-white p-4"
      aria-labelledby="demo-roles"
    >
      <h2 id="demo-roles" className="font-semibold">
        {t('demo.title')}
      </h2>
      <p className="mt-1 text-xs text-navy-700">{t('demo.intro')}</p>
      <div className="mt-3 grid gap-2 sm:grid-cols-3">
        {ROLES.map(({ role, icon, to }) => (
          <button
            key={role}
            type="button"
            disabled={demo.isPending}
            onClick={() => demo.mutate(role, { onSuccess: () => void navigate(to) })}
            className="rounded-lg border border-navy-100 p-3 text-left hover:border-navy-700 disabled:opacity-50"
          >
            <span aria-hidden="true" className="text-xl">
              {icon}
            </span>
            <span className="block font-medium">{t(`demo.${role}`)}</span>
            <span className="block text-xs text-navy-700">{t(`demo.${role}Hint`)}</span>
          </button>
        ))}
      </div>
      {demo.isPending && <p className="mt-2 text-sm">{t('demo.working')}</p>}
      {demo.error && (
        <p role="alert" className="mt-2 text-sm text-amber-600">
          {demo.error instanceof ApiError ? demo.error.message : t('common.error')}
        </p>
      )}
    </section>
  )
}

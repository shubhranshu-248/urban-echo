import { useTranslation } from 'react-i18next'
import { useMe } from '../../api/hooks'

export function ActivityPage() {
  const { t } = useTranslation()
  const me = useMe().data
  if (!me) return null
  return (
    <section className="mx-auto max-w-3xl px-4 py-10">
      <h1 className="text-2xl font-semibold">{t('activity.title')}</h1>
      <p className="mt-2 text-navy-700">
        {t('activity.signedInAs', { name: me.display_name, role: t(`roles.${me.role}`) })}
      </p>
      <p className="mt-6 rounded-xl border border-dashed border-navy-100 bg-white p-6 text-navy-700">
        {t('activity.empty')}
      </p>
    </section>
  )
}

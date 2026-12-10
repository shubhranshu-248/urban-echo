import { useTranslation } from 'react-i18next'
import { Link } from 'react-router'

export function ComingSoonPage({ titleKey }: { titleKey: string }) {
  const { t } = useTranslation()
  return (
    <section className="mx-auto max-w-3xl px-4 py-10">
      <h1 className="text-2xl font-semibold">{t(titleKey)}</h1>
      <p className="mt-3 text-navy-700">{t('common.comingSoon')}</p>
    </section>
  )
}

export function NotFoundPage() {
  const { t } = useTranslation()
  return (
    <section className="mx-auto max-w-3xl px-4 py-10">
      <h1 className="text-2xl font-semibold">{t('common.notFound')}</h1>
      <Link className="mt-4 inline-block text-teal-600 underline" to="/">
        {t('common.backHome')}
      </Link>
    </section>
  )
}

import { useTranslation } from 'react-i18next'
import { useCategories } from '../../api/hooks'

const LOOP = ['observe', 'connect', 'understand', 'verify'] as const

export function ExplorePage() {
  const { t } = useTranslation()
  const categories = useCategories()

  return (
    <section className="mx-auto max-w-6xl px-4 py-10">
      <h1 className="text-3xl font-semibold tracking-tight">{t('explore.title')}</h1>
      <p className="mt-3 max-w-2xl text-navy-700">{t('explore.intro')}</p>

      <div className="mt-8 grid gap-6 md:grid-cols-2">
        <div className="rounded-xl border border-navy-100 bg-white p-6">
          <h2 className="text-lg font-semibold">{t('explore.loopTitle')}</h2>
          <ol className="mt-3 space-y-2 text-sm">
            {LOOP.map((step, i) => (
              <li key={step} className="flex gap-3">
                <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-teal-50 text-xs font-semibold text-teal-600">
                  {i + 1}
                </span>
                <span>{t(`explore.loop.${step}`)}</span>
              </li>
            ))}
          </ol>
        </div>
        <div className="rounded-xl border border-navy-100 bg-white p-6">
          <h2 className="text-lg font-semibold">{t('explore.categoriesTitle')}</h2>
          {categories.isPending && <p className="mt-3 text-sm">{t('common.loading')}</p>}
          {categories.isError && <p className="mt-3 text-sm text-amber-600">{t('common.error')}</p>}
          <ul className="mt-3 space-y-2 text-sm">
            {categories.data?.map((c) => (
              <li key={c.id}>
                <span className="font-medium">{t(`category.${c.slug}`, { defaultValue: c.name })}</span>
                {c.description && <span className="text-navy-700"> · {c.description}</span>}
              </li>
            ))}
          </ul>
        </div>
      </div>

      <p className="mt-8 rounded-xl border border-dashed border-navy-100 p-6 text-center text-navy-700">
        {t('explore.comingSoon')}
      </p>
    </section>
  )
}

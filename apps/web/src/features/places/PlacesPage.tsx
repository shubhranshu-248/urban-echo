import { lazy, Suspense, useState, type FormEvent } from 'react'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router'
import { ApiError } from '../../api/client'
import { useAddZone, useCategories, useDeleteZone, useFollowing, useZones } from '../../api/hooks'
import { StatusBadge } from '../../components/StatusBadge'
import { relativeTime } from '../../lib/format'

const PinPicker = lazy(() => import('../../components/PinPicker').then((m) => ({ default: m.PinPicker })))

const MAX_ZONES = 5

/** The resident's own corner of the app: issues they follow and places they watch. */
export function PlacesPage() {
  const { t } = useTranslation()
  return (
    <section className="mx-auto max-w-4xl px-4 py-10">
      <h1 className="text-2xl font-semibold">{t('places.title')}</h1>
      <p className="mt-1 max-w-2xl text-sm text-navy-700">{t('places.intro')}</p>
      <Link to="/circles" className="mt-2 inline-block text-sm font-medium text-teal-600 underline">
        {t('circles.title')} →
      </Link>
      <div className="mt-8 grid gap-8 lg:grid-cols-2">
        <Zones />
        <Following />
      </div>
    </section>
  )
}

function Following() {
  const { t } = useTranslation()
  const following = useFollowing()
  return (
    <div>
      <h2 className="text-lg font-semibold">{t('places.following')}</h2>
      {following.isPending && <p className="mt-3 text-sm">{t('common.loading')}</p>}
      {following.data?.items.length === 0 && (
        <p className="mt-3 text-sm text-navy-700">{t('places.followingEmpty')}</p>
      )}
      <ul className="mt-3 space-y-2">
        {following.data?.items.map((i) => (
          <li key={i.id}>
            <Link
              to={`/issues/${i.id}`}
              className="flex items-start justify-between gap-3 rounded-xl border border-navy-100 bg-white p-3 hover:border-navy-700"
            >
              <span className="min-w-0">
                <span className="block truncate font-medium">{i.title}</span>
                <span className="text-xs text-navy-700">
                  {i.ref} · {relativeTime(i.last_observed_at)}
                </span>
              </span>
              <StatusBadge status={i.status} />
            </Link>
          </li>
        ))}
      </ul>
    </div>
  )
}

function Zones() {
  const { t } = useTranslation()
  const zones = useZones()
  const categories = useCategories()
  const remove = useDeleteZone()
  const catName = (id: number) => {
    const c = categories.data?.find((x) => x.id === id)
    return c ? t(`category.${c.slug}`, { defaultValue: c.name }) : ''
  }
  const full = (zones.data?.length ?? 0) >= MAX_ZONES
  return (
    <div>
      <h2 className="text-lg font-semibold">{t('places.zones')}</h2>
      {zones.isPending && <p className="mt-3 text-sm">{t('common.loading')}</p>}
      {zones.data?.length === 0 && <p className="mt-3 text-sm text-navy-700">{t('places.zonesEmpty')}</p>}
      <ul className="mt-3 space-y-2">
        {zones.data?.map((z) => (
          <li key={z.id} className="rounded-xl border border-navy-100 bg-white p-3">
            <div className="flex items-start justify-between gap-3">
              <div className="min-w-0">
                <p className="font-medium">{z.name}</p>
                <p className="text-xs text-navy-700">
                  {t('places.radius', { m: z.radius_m })} ·{' '}
                  {z.category_ids.length
                    ? z.category_ids.map(catName).filter(Boolean).join(', ')
                    : t('places.allCategories')}
                </p>
                <p className="mt-1 text-sm">{t('places.openIssues', { count: z.open_issues })}</p>
              </div>
              <button
                type="button"
                onClick={() => remove.mutate(z.id)}
                className="shrink-0 rounded-md border border-navy-100 px-2.5 py-1 text-xs hover:bg-navy-50"
              >
                {t('places.remove')}
              </button>
            </div>
          </li>
        ))}
      </ul>
      {full ? <p className="mt-4 text-sm text-navy-700">{t('places.limit')}</p> : <AddZone />}
    </div>
  )
}

function AddZone() {
  const { t } = useTranslation()
  const add = useAddZone()
  const categories = useCategories()
  const [name, setName] = useState('')
  const [point, setPoint] = useState<{ lat: number; lng: number } | null>(null)
  const [radius, setRadius] = useState(500)
  const [cats, setCats] = useState<number[]>([])

  function submit(e: FormEvent) {
    e.preventDefault()
    if (!point || !name.trim()) return
    add.mutate(
      { name: name.trim(), lat: point.lat, lng: point.lng, radius_m: radius, category_ids: cats },
      {
        onSuccess: () => {
          setName('')
          setPoint(null)
          setCats([])
        },
      },
    )
  }

  const error = add.error instanceof ApiError ? add.error.message : add.error ? t('common.error') : null

  return (
    <form onSubmit={submit} className="mt-6 space-y-4 rounded-xl border border-navy-100 bg-white p-4">
      <h3 className="font-semibold">{t('places.addTitle')}</h3>
      <label className="block text-sm">
        <span className="font-medium">{t('places.name')}</span>
        <input
          value={name}
          onChange={(e) => setName(e.target.value)}
          maxLength={60}
          required
          placeholder={t('places.namePlaceholder')}
          className="mt-1 block w-full rounded-md border border-navy-100 px-3 py-2"
        />
      </label>
      <Suspense fallback={<div className="h-72 animate-pulse rounded-xl bg-navy-50" />}>
        <PinPicker value={point} onChange={setPoint} radiusM={radius} />
      </Suspense>
      <label className="block text-sm">
        <span className="font-medium">{t('places.radiusLabel', { m: radius })}</span>
        <input
          type="range"
          min={100}
          max={2000}
          step={50}
          value={radius}
          onChange={(e) => setRadius(Number(e.target.value))}
          className="mt-1 block w-full accent-teal-600"
        />
      </label>
      <fieldset className="text-sm">
        <legend className="font-medium">{t('places.categoriesLabel')}</legend>
        <div className="mt-2 flex flex-wrap gap-1.5">
          {categories.data?.map((c) => {
            const on = cats.includes(c.id)
            return (
              <button
                key={c.id}
                type="button"
                aria-pressed={on}
                onClick={() => setCats(on ? cats.filter((x) => x !== c.id) : [...cats, c.id])}
                className={`rounded-full border px-3 py-1 text-xs ${
                  on ? 'border-teal-600 bg-teal-600 text-white' : 'border-navy-100 hover:bg-navy-50'
                }`}
              >
                {t(`category.${c.slug}`, { defaultValue: c.name })}
              </button>
            )
          })}
        </div>
      </fieldset>
      {!point && <p className="text-sm text-navy-700">{t('places.pinNeeded')}</p>}
      {error && (
        <p role="alert" className="text-sm text-amber-600">
          {error}
        </p>
      )}
      <button
        type="submit"
        disabled={!point || !name.trim() || add.isPending}
        className="rounded-md bg-teal-600 px-4 py-2 text-sm font-medium text-white disabled:opacity-50"
      >
        {t('places.save')}
      </button>
    </form>
  )
}

import { lazy, Suspense, useEffect, useRef, useState, type FormEvent } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, useNavigate, useSearchParams } from 'react-router'
import { ApiError } from '../../api/client'
import { useCircles, useCreateCircle, useJoinCircle } from '../../api/hooks'

const PinPicker = lazy(() => import('../../components/PinPicker').then((m) => ({ default: m.PinPicker })))

const errorText = (e: unknown, fallback: string) => (e instanceof ApiError ? e.message : e ? fallback : null)

export function CirclesPage() {
  const { t } = useTranslation()
  const circles = useCircles()
  const join = useJoinCircle()
  const navigate = useNavigate()
  const demo = circles.data?.demo
  const inDemo = circles.data?.items.some((c) => c.synthetic)
  return (
    <section className="mx-auto max-w-4xl px-4 py-10">
      <h1 className="text-2xl font-semibold">{t('circles.title')}</h1>
      <p className="mt-1 max-w-2xl text-sm text-navy-700">{t('circles.intro')}</p>

      <h2 className="mt-8 text-lg font-semibold">{t('circles.mine')}</h2>
      {circles.isPending && <p className="mt-3 text-sm">{t('common.loading')}</p>}
      {circles.data?.items.length === 0 && <p className="mt-3 text-sm text-navy-700">{t('circles.none')}</p>}
      <ul className="mt-3 grid gap-3 sm:grid-cols-2">
        {circles.data?.items.map((c) => (
          <li key={c.id}>
            <Link
              to={`/circles/${c.id}`}
              className="block rounded-xl border border-navy-100 bg-white p-4 hover:border-navy-700"
            >
              <span className="block font-medium">{c.name}</span>
              <span className="text-xs text-navy-700">
                {t(`circles.${c.role}`)} · {t('circles.members', { count: c.members })} ·{' '}
                {t('circles.open', { count: c.open_issues })}
              </span>
            </Link>
          </li>
        ))}
      </ul>
      {demo && !inDemo && (
        <div className="mt-4 rounded-xl border border-dashed border-amber-600/50 bg-amber-50 p-4 text-sm">
          <p>{t('circles.demoHint', { name: demo.name })}</p>
          <button
            type="button"
            disabled={join.isPending}
            onClick={() =>
              join.mutate(demo.invite_code, { onSuccess: (c) => void navigate(`/circles/${c.id}`) })
            }
            className="mt-2 rounded-md bg-navy-900 px-3 py-1.5 font-medium text-white disabled:opacity-50"
          >
            {t('circles.demoJoin')}
          </button>
        </div>
      )}

      <div className="mt-8 grid gap-6 lg:grid-cols-2">
        <JoinForm />
        <CreateForm />
      </div>
    </section>
  )
}

function JoinForm() {
  const { t } = useTranslation()
  const join = useJoinCircle()
  const navigate = useNavigate()
  const [code, setCode] = useState('')
  return (
    <form
      onSubmit={(e) => {
        e.preventDefault()
        join.mutate(code, { onSuccess: (c) => void navigate(`/circles/${c.id}`) })
      }}
      className="h-fit space-y-3 rounded-xl border border-navy-100 bg-white p-4"
    >
      <h2 className="font-semibold">{t('circles.joinTitle')}</h2>
      <label className="block text-sm">
        <span className="font-medium">{t('circles.code')}</span>
        <input
          value={code}
          onChange={(e) => setCode(e.target.value.toUpperCase())}
          maxLength={16}
          autoCapitalize="characters"
          className="mt-1 block w-full rounded-md border border-navy-100 px-3 py-2 font-mono tracking-widest"
        />
      </label>
      {join.error && (
        <p role="alert" className="text-sm text-amber-600">
          {errorText(join.error, t('common.error'))}
        </p>
      )}
      <button
        type="submit"
        disabled={code.trim().length < 4 || join.isPending}
        className="rounded-md bg-teal-600 px-4 py-2 text-sm font-medium text-white disabled:opacity-50"
      >
        {t('circles.join')}
      </button>
    </form>
  )
}

function CreateForm() {
  const { t } = useTranslation()
  const create = useCreateCircle()
  const navigate = useNavigate()
  const [name, setName] = useState('')
  const [description, setDescription] = useState('')
  const [point, setPoint] = useState<{ lat: number; lng: number } | null>(null)
  const [radius, setRadius] = useState(600)
  function submit(e: FormEvent) {
    e.preventDefault()
    if (!point) return
    create.mutate(
      {
        name: name.trim(),
        description: description.trim(),
        lat: point.lat,
        lng: point.lng,
        radius_m: radius,
      },
      { onSuccess: (c) => void navigate(`/circles/${c.id}`) },
    )
  }
  return (
    <form onSubmit={submit} className="space-y-3 rounded-xl border border-navy-100 bg-white p-4">
      <h2 className="font-semibold">{t('circles.createTitle')}</h2>
      <label className="block text-sm">
        <span className="font-medium">{t('circles.name')}</span>
        <input
          value={name}
          onChange={(e) => setName(e.target.value)}
          minLength={3}
          maxLength={80}
          required
          placeholder={t('circles.namePlaceholder')}
          className="mt-1 block w-full rounded-md border border-navy-100 px-3 py-2"
        />
      </label>
      <label className="block text-sm">
        <span className="font-medium">{t('circles.description')}</span>
        <input
          value={description}
          onChange={(e) => setDescription(e.target.value)}
          maxLength={300}
          className="mt-1 block w-full rounded-md border border-navy-100 px-3 py-2"
        />
      </label>
      <Suspense fallback={<div className="h-72 animate-pulse rounded-xl bg-navy-50" />}>
        <PinPicker value={point} onChange={setPoint} radiusM={radius} />
      </Suspense>
      <label className="block text-sm">
        <span className="font-medium">{t('circles.radius', { m: radius })}</span>
        <input
          type="range"
          min={200}
          max={2000}
          step={50}
          value={radius}
          onChange={(e) => setRadius(Number(e.target.value))}
          className="mt-1 block w-full accent-teal-600"
        />
      </label>
      {!point && <p className="text-sm text-navy-700">{t('circles.pinNeeded')}</p>}
      {create.error && (
        <p role="alert" className="text-sm text-amber-600">
          {errorText(create.error, t('common.error'))}
        </p>
      )}
      <button
        type="submit"
        disabled={!point || name.trim().length < 3 || create.isPending}
        className="rounded-md bg-teal-600 px-4 py-2 text-sm font-medium text-white disabled:opacity-50"
      >
        {t('circles.create')}
      </button>
    </form>
  )
}

/** Invite links land here: one tap to join, never a silent join. */
export function JoinCirclePage() {
  const { t } = useTranslation()
  const code = useSearchParams()[0].get('code') ?? ''
  const join = useJoinCircle()
  const navigate = useNavigate()
  const button = useRef<HTMLButtonElement>(null)
  useEffect(() => button.current?.focus(), [])
  return (
    <section className="mx-auto max-w-md px-4 py-10">
      <h1 className="text-2xl font-semibold">{t('circles.joinPageTitle')}</h1>
      <p className="mt-2 text-navy-700">{t('circles.joinPageIntro', { code })}</p>
      {join.error && (
        <p role="alert" className="mt-3 text-sm text-amber-600">
          {errorText(join.error, t('common.error'))}
        </p>
      )}
      <button
        ref={button}
        type="button"
        disabled={!code || join.isPending}
        onClick={() =>
          join.mutate(code, { onSuccess: (c) => void navigate(`/circles/${c.id}`, { replace: true }) })
        }
        className="mt-4 rounded-md bg-teal-600 px-4 py-2 font-medium text-white disabled:opacity-50"
      >
        {t('circles.join')}
      </button>
    </section>
  )
}

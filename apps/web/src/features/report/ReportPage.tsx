import { lazy, Suspense, useEffect, useRef, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, useSearchParams } from 'react-router'
import { ApiError, api } from '../../api/client'
import {
  uploadEvidence,
  useCategories,
  useCreateReport,
  useNearby,
  type IssueDetail,
  type NearbyIssue,
  type ReportCreatedOut,
} from '../../api/hooks'
import { MatchReasons } from '../../components/MatchReasons'
import { StatusBadge } from '../../components/StatusBadge'
import { clearDraft, isEmpty, loadDraft, newDraft, saveDraft, type ReportDraft } from '../../lib/draft'
import { inServiceArea } from '../../lib/geo'
import { compressImage, readPhotoMeta } from '../../lib/image'
import { relativeTime } from '../../lib/format'

const PinPicker = lazy(() => import('../../components/PinPicker').then((m) => ({ default: m.PinPicker })))

type Step = 1 | 2 | 3
const FOLLOW_UPS = ['still_present', 'got_worse', 'looks_fixed'] as const

/**
 * Match-first reporting (report 7, 11): place the pin and pick a category, see nearby open
 * issues, and add to one of them before creating a new issue. Drafts autosave locally.
 */
export function ReportPage() {
  const { t } = useTranslation()
  const [params] = useSearchParams()
  const presetIssue = Number(params.get('issue')) || null
  const presetObs = (FOLLOW_UPS as readonly string[]).includes(params.get('obs') ?? '')
    ? (params.get('obs') as (typeof FOLLOW_UPS)[number])
    : 'still_present'

  const [restored] = useState(() => (presetIssue ? null : loadDraft()))
  const [draft, setDraft] = useState<ReportDraft>(() =>
    restored && !isEmpty(restored) ? restored : newDraft(),
  )
  const [step, setStep] = useState<Step>(1)
  const [showRestored, setShowRestored] = useState(Boolean(restored && !isEmpty(restored)))
  const [done, setDone] = useState<ReportCreatedOut | null>(null)

  const update = (patch: Partial<ReportDraft>) => setDraft((d) => ({ ...d, ...patch }))

  useEffect(() => {
    if (!done && !isEmpty(draft)) saveDraft(draft)
  }, [draft, done])

  // "I see this too" from an issue page: link straight to it.
  useEffect(() => {
    if (!presetIssue) return
    void api<IssueDetail>(`/issues/${presetIssue}`).then((i) => {
      setDraft({
        ...newDraft(),
        categoryId: i.category_id,
        point: i.point,
        linked: { id: i.id, ref: i.ref, title: i.title, reason: { source: 'issue_page' } },
        observationType: presetObs,
      })
      setStep(3)
    })
  }, [presetIssue, presetObs])

  if (done)
    return (
      <Done
        out={done}
        onAgain={() => {
          setDraft(newDraft())
          setDone(null)
          setStep(1)
        }}
      />
    )

  return (
    <section className="mx-auto max-w-3xl px-4 py-8">
      <h1 className="text-2xl font-semibold tracking-tight">{t('report.title')}</h1>
      <p className="mt-2 text-navy-700">{t('report.intro')}</p>

      {showRestored && (
        <div
          className="mt-4 flex flex-wrap items-center gap-3 rounded-md bg-teal-50 px-4 py-2 text-sm text-teal-600"
          role="status"
        >
          {t('report.draftRestored', { when: relativeTime(draft.savedAt) })}
          <button
            type="button"
            className="underline"
            onClick={() => {
              clearDraft()
              setDraft(newDraft())
              setShowRestored(false)
              setStep(1)
            }}
          >
            {t('report.discardDraft')}
          </button>
        </div>
      )}

      <ol className="mt-6 flex gap-2 text-sm" aria-label={t('report.step', { n: step })}>
        {(['stepWhere', 'stepMatch', 'stepDetails'] as const).map((k, i) => (
          <li
            key={k}
            aria-current={step === i + 1 ? 'step' : undefined}
            className={`flex-1 rounded-md border px-3 py-1.5 ${step === i + 1 ? 'border-navy-900 bg-white font-medium' : 'border-navy-100 text-navy-700'}`}
          >
            {i + 1}. {t(`report.${k}`)}
          </li>
        ))}
      </ol>

      <div className="mt-6">
        {step === 1 && (
          <WhereStep draft={draft} update={update} onNext={() => setStep(draft.linked ? 3 : 2)} />
        )}
        {step === 2 && (
          <MatchStep draft={draft} update={update} onBack={() => setStep(1)} onNext={() => setStep(3)} />
        )}
        {step === 3 && (
          <DetailsStep
            draft={draft}
            update={update}
            onBack={() => setStep(draft.linked && presetIssue ? 1 : 2)}
            onDone={(out) => {
              clearDraft()
              setDone(out)
            }}
          />
        )}
      </div>
    </section>
  )
}

type StepProps = { draft: ReportDraft; update: (p: Partial<ReportDraft>) => void }

function WhereStep({ draft, update, onNext }: StepProps & { onNext: () => void }) {
  const { t } = useTranslation()
  const categories = useCategories()
  const outside = draft.point !== null && !inServiceArea(draft.point)
  const ready = draft.categoryId !== null && draft.point !== null && !outside
  return (
    <div className="space-y-5">
      <label className="flex flex-col gap-1 text-sm font-medium">
        {t('report.category')}
        <select
          value={draft.categoryId ?? ''}
          onChange={(e) =>
            update({
              categoryId: e.target.value ? Number(e.target.value) : null,
              hazardFlags: [],
              linked: null,
            })
          }
          className="rounded-md border border-navy-100 bg-white px-3 py-2 text-base font-normal"
        >
          <option value="">{t('report.chooseCategory')}</option>
          {categories.data
            ?.filter((c) => c.is_active)
            .map((c) => (
              <option key={c.id} value={c.id}>
                {t(`category.${c.slug}`, { defaultValue: c.name })}
              </option>
            ))}
        </select>
      </label>
      <Suspense fallback={<div className="h-72 rounded-xl border border-navy-100 bg-navy-50 sm:h-96" />}>
        <PinPicker value={draft.point} onChange={(point) => update({ point, linked: null })} />
      </Suspense>
      {outside && (
        <p className="text-sm text-amber-600" role="alert">
          {t('report.outsideArea')}
        </p>
      )}
      <div className="flex justify-end">
        <button type="button" disabled={!ready} onClick={onNext} className={primary}>
          {t('report.next')}
        </button>
      </div>
    </div>
  )
}

function MatchStep({
  draft,
  update,
  onBack,
  onNext,
}: StepProps & { onBack: () => void; onNext: () => void }) {
  const { t } = useTranslation()
  const nearby = useNearby(draft.point, draft.categoryId)
  const shown = nearby.data ?? []

  function choose(i: NearbyIssue, rank: number) {
    update(linkTo(draft, i, { rank, shown: shown.length, step: 'match' }))
    onNext()
  }

  return (
    <div>
      {nearby.isPending && <p className="text-sm">{t('report.checking')}</p>}
      {nearby.isError && <p className="text-sm text-amber-600">{t('common.error')}</p>}
      {nearby.data && shown.length === 0 && <p className="text-navy-700">{t('report.noMatches')}</p>}
      {shown.length > 0 && (
        <>
          <p className="text-navy-700">{t('report.matchIntro')}</p>
          <ul className="mt-3 space-y-2">
            {shown.map((i, rank) => (
              <li
                key={i.id}
                className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-navy-100 bg-white p-3"
              >
                <div>
                  <p className="font-medium">{i.title}</p>
                  <p className="mt-0.5 flex flex-wrap items-center gap-2 text-xs text-navy-700">
                    <StatusBadge status={i.status} />
                    {i.ref} · {t('explore.reports', { count: i.report_count })}
                  </p>
                  <div className="mt-1.5">
                    <MatchReasons band={i.match_band} score={i.match_score} reasons={i.match_reasons} />
                  </div>
                </div>
                <button type="button" onClick={() => choose(i, rank)} className={secondary}>
                  {t('report.thisOne')}
                </button>
              </li>
            ))}
          </ul>
        </>
      )}
      <div className="mt-6 flex justify-between gap-3">
        <button type="button" onClick={onBack} className={secondary}>
          {t('report.back')}
        </button>
        <button
          type="button"
          disabled={nearby.isPending}
          onClick={() => {
            update({ linked: null, observationType: 'new' })
            onNext()
          }}
          className={primary}
        >
          {shown.length > 0 ? t('report.noneMatch') : t('report.next')}
        </button>
      </div>
    </div>
  )
}

/** Link the draft to an existing issue; a report joins an issue only in its category. */
function linkTo(draft: ReportDraft, i: NearbyIssue, extra: Record<string, unknown>): Partial<ReportDraft> {
  const sameCategory = draft.categoryId === i.category_id
  return {
    linked: {
      id: i.id,
      ref: i.ref,
      title: i.title,
      reason: { ...extra, band: i.match_band, score: i.match_score, distance_m: i.distance_m },
    },
    observationType: 'still_present',
    categoryId: i.category_id,
    hazardFlags: sameCategory ? draft.hazardFlags : [],
    categoryChanged: !sameCategory,
  }
}

/** After the description is typed, text can reveal a match the pin alone did not. */
function MatchNudge({ draft, update }: StepProps) {
  const { t } = useTranslation()
  const [text, setText] = useState(draft.description)
  const [dismissed, setDismissed] = useState<number[]>([])
  useEffect(() => {
    const id = window.setTimeout(() => setText(draft.description), 600)
    return () => window.clearTimeout(id)
  }, [draft.description])
  const enabled = !draft.linked && text.trim().length >= 15
  const nearby = useNearby(draft.point, draft.categoryId, text, enabled)
  const hit = enabled
    ? nearby.data?.find((c) => c.match_band === 'strong' && !dismissed.includes(c.id))
    : undefined
  if (!hit) return null
  return (
    <div className="rounded-xl border border-teal-600/40 bg-teal-50 p-4" role="status">
      <p className="text-sm font-medium text-teal-600">{t('report.nudgeTitle')}</p>
      <p className="mt-1 font-medium">
        {hit.ref}: {hit.title}
      </p>
      <div className="mt-1.5">
        <MatchReasons band={hit.match_band} score={hit.match_score} reasons={hit.match_reasons} />
      </div>
      <div className="mt-3 flex flex-wrap gap-2">
        <button
          type="button"
          className={primary}
          onClick={() => update(linkTo(draft, hit, { step: 'details' }))}
        >
          {t('report.nudgeAdd')}
        </button>
        <button type="button" className={secondary} onClick={() => setDismissed((d) => [...d, hit.id])}>
          {t('report.nudgeDismiss')}
        </button>
      </div>
    </div>
  )
}

function DetailsStep({
  draft,
  update,
  onBack,
  onDone,
}: StepProps & { onBack: () => void; onDone: (o: ReportCreatedOut) => void }) {
  const { t } = useTranslation()
  const categories = useCategories()
  const create = useCreateReport()
  const fileRef = useRef<HTMLInputElement>(null)
  const [uploading, setUploading] = useState(false)
  const [photoError, setPhotoError] = useState<string | null>(null)
  const category = categories.data?.find((c) => c.id === draft.categoryId)

  async function addPhoto(file: File) {
    if (!draft.point) return
    setUploading(true)
    setPhotoError(null)
    try {
      const meta = await readPhotoMeta(file)
      const blob = await compressImage(file)
      const fields: Record<string, string | number> = { pin_lat: draft.point.lat, pin_lng: draft.point.lng }
      if (meta.lat !== undefined && meta.lng !== undefined) {
        fields.photo_lat = meta.lat
        fields.photo_lng = meta.lng
      }
      if (meta.takenAt) fields.photo_taken_at = meta.takenAt
      const ev = await uploadEvidence(blob, fields)
      update({ photos: [...draft.photos, { id: ev.id, url: ev.url }] })
    } catch (e) {
      setPhotoError(t('report.photoFailed', { msg: e instanceof Error ? e.message : '' }))
    } finally {
      setUploading(false)
      if (fileRef.current) fileRef.current.value = ''
    }
  }

  function submit(e: React.FormEvent) {
    e.preventDefault()
    if (!draft.point || draft.categoryId === null) return
    create.mutate(
      {
        category_id: draft.categoryId,
        description: draft.description,
        lat: draft.point.lat,
        lng: draft.point.lng,
        hazard_flags: draft.hazardFlags,
        observation_type: draft.linked ? draft.observationType : 'new',
        issue_id: draft.linked?.id ?? null,
        evidence_ids: draft.photos.map((p) => p.id),
        idempotency_key: draft.idempotencyKey,
        match_reason: draft.linked?.reason ?? null,
      },
      { onSuccess: onDone },
    )
  }

  const tooShort = draft.description.trim().length < 10

  return (
    <form onSubmit={submit} className="space-y-5">
      {draft.linked && (
        <p className="rounded-md bg-teal-50 px-4 py-2 text-sm text-teal-600">
          {t('report.linkingTo', { ref: draft.linked.ref, title: draft.linked.title })}
          {draft.categoryChanged && <span className="block text-xs">{t('report.categoryChanged')}</span>}
        </p>
      )}

      {draft.linked && (
        <fieldset>
          <legend className="text-sm font-medium">{t('report.observation')}</legend>
          <div className="mt-1 flex flex-wrap gap-2">
            {FOLLOW_UPS.map((o) => (
              <label
                key={o}
                className="flex items-center gap-2 rounded-md border border-navy-100 bg-white px-3 py-1.5 text-sm"
              >
                <input
                  type="radio"
                  name="observation"
                  checked={draft.observationType === o}
                  onChange={() => update({ observationType: o })}
                />
                {t(`observation.${o}`)}
              </label>
            ))}
          </div>
        </fieldset>
      )}

      <div className="flex flex-col gap-1">
        <label htmlFor="report-description" className="text-sm font-medium">
          {t('report.description')}
        </label>
        <textarea
          id="report-description"
          required
          rows={4}
          maxLength={1000}
          value={draft.description}
          onChange={(e) => update({ description: e.target.value })}
          aria-describedby="desc-hint"
          className="rounded-md border border-navy-100 bg-white px-3 py-2 text-base"
        />
        <p id="desc-hint" className="text-xs text-navy-700">
          {t('report.descriptionHint')}
        </p>
      </div>

      <MatchNudge draft={draft} update={update} />

      {category && category.hazard_flags.length > 0 && (
        <fieldset>
          <legend className="text-sm font-medium">{t('report.hazards')}</legend>
          <div className="mt-1 flex flex-wrap gap-2">
            {category.hazard_flags.map((h) => (
              <label
                key={h.key}
                className="flex items-center gap-2 rounded-md border border-navy-100 bg-white px-3 py-1.5 text-sm"
              >
                <input
                  type="checkbox"
                  checked={draft.hazardFlags.includes(h.key)}
                  onChange={(e) =>
                    update({
                      hazardFlags: e.target.checked
                        ? [...draft.hazardFlags, h.key]
                        : draft.hazardFlags.filter((k) => k !== h.key),
                    })
                  }
                />
                {h.label}
              </label>
            ))}
          </div>
        </fieldset>
      )}

      <div>
        <p className="text-sm font-medium">{t('report.photos')}</p>
        <p className="text-xs text-navy-700">{t('report.photosHint')}</p>
        <ul className="mt-2 flex flex-wrap gap-2">
          {draft.photos.map((p) => (
            <li key={p.id} className="relative">
              <img src={p.url} alt="" className="h-24 w-24 rounded-md object-cover" />
              <button
                type="button"
                onClick={() => update({ photos: draft.photos.filter((x) => x.id !== p.id) })}
                className="absolute top-1 right-1 rounded bg-white/90 px-1.5 text-xs"
              >
                {t('report.removePhoto')}
              </button>
            </li>
          ))}
        </ul>
        {draft.photos.length < 4 && (
          <label className={`${secondary} mt-2 inline-block cursor-pointer has-[:focus-visible]:outline-2`}>
            {uploading ? t('report.uploading') : t('report.addPhoto')}
            <input
              ref={fileRef}
              type="file"
              accept="image/jpeg,image/png,image/webp"
              capture="environment"
              disabled={uploading}
              className="sr-only"
              onChange={(e) => {
                const f = e.target.files?.[0]
                if (f) void addPhoto(f)
              }}
            />
          </label>
        )}
        {photoError && (
          <p className="mt-1 text-sm text-amber-600" role="alert">
            {photoError}
          </p>
        )}
      </div>

      {create.isError && (
        <p className="text-sm text-amber-600" role="alert">
          {create.error instanceof ApiError ? create.error.message : t('common.error')}
        </p>
      )}

      <div className="flex justify-between gap-3">
        <button type="button" onClick={onBack} className={secondary}>
          {t('report.back')}
        </button>
        <button type="submit" disabled={tooShort || uploading || create.isPending} className={primary}>
          {create.isPending ? t('report.submitting') : t('report.submit')}
        </button>
      </div>
    </form>
  )
}

function Done({ out, onAgain }: { out: ReportCreatedOut; onAgain: () => void }) {
  const { t } = useTranslation()
  return (
    <section className="mx-auto max-w-xl px-4 py-12 text-center" role="status">
      <h1 className="text-2xl font-semibold">{t('report.doneTitle')}</h1>
      <p className="mt-3">
        {out.created_issue
          ? t('report.doneNew', { ref: out.issue_ref })
          : t('report.doneLinked', { ref: out.issue_ref })}
      </p>
      <p className="mt-2 text-sm text-navy-700">
        {out.held_for_review ? t('report.doneHeld') : t('report.doneUnreviewed')}
      </p>
      <div className="mt-6 flex justify-center gap-3">
        <Link to={`/issues/${out.issue_id}`} className={primary}>
          {t('report.viewIssue')}
        </Link>
        <button type="button" onClick={onAgain} className={secondary}>
          {t('report.another')}
        </button>
      </div>
    </section>
  )
}

const primary =
  'rounded-md bg-navy-900 px-4 py-2 font-medium text-white hover:bg-navy-800 disabled:cursor-not-allowed disabled:opacity-50'
const secondary = 'rounded-md border border-navy-100 bg-white px-4 py-2 text-sm hover:bg-navy-50'

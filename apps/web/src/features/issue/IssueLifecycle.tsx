import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router'
import { ApiError } from '../../api/client'
import {
  uploadEvidence,
  useAddNote,
  useDecideResolution,
  useEditTitle,
  useMe,
  useSubmitResolution,
  useTransition,
  type IssueDetail,
} from '../../api/hooks'
import { formatDate, relativeTime } from '../../lib/format'
import { compressImage } from '../../lib/image'

const btn =
  'rounded-md border border-navy-100 bg-white px-3 py-1.5 text-sm hover:bg-navy-50 disabled:opacity-50'
const primary =
  'rounded-md bg-navy-900 px-3 py-1.5 text-sm font-medium text-white hover:bg-navy-800 disabled:opacity-50'
const input = 'w-full rounded-md border border-navy-100 bg-white px-3 py-2 text-sm'

function ErrorLine({ error }: { error: unknown }) {
  const { t } = useTranslation()
  if (!error) return null
  return (
    <p className="text-sm text-amber-600" role="alert">
      {error instanceof ApiError ? error.message : t('common.error')}
    </p>
  )
}

/** Shown only to roles that can act; the server enforces every rule again. */
export function StaffPanel({ issue }: { issue: IssueDetail }) {
  const { t } = useTranslation()
  const p = issue.permissions
  const move = useTransition(issue.id)
  const [reason, setReason] = useState('')
  if (!p.actions.length && !p.can_submit_resolution && !p.can_decide_resolution && !p.can_edit_title)
    return null
  return (
    <section className="space-y-4 rounded-xl border border-navy-700/30 bg-white p-5" aria-labelledby="staff">
      <div>
        <h2 id="staff" className="font-semibold">
          {t('actions.title')}
        </h2>
        <p className="text-xs text-navy-700">{t('actions.hint')}</p>
      </div>
      {p.actions.length > 0 && (
        <div className="space-y-2">
          <label className="block text-sm">
            {p.actions.some((a) => a.reason_required)
              ? t('actions.reasonRequired', {
                  actions: p.actions
                    .filter((a) => a.reason_required)
                    .map((a) => t(`actions.${a.name}`))
                    .join(', '),
                })
              : t('actions.reason')}
            <input value={reason} onChange={(e) => setReason(e.target.value)} className={`${input} mt-1`} />
          </label>
          <div className="flex flex-wrap gap-2">
            {p.actions.map((a) => (
              <button
                key={a.name}
                type="button"
                disabled={move.isPending || (a.reason_required && reason.trim().length < 3)}
                className={a.name === 'reject' ? btn : primary}
                onClick={() =>
                  move.mutate({ action: a.name, reason: reason || null }, { onSuccess: () => setReason('') })
                }
              >
                {t(`actions.${a.name}`)}
              </button>
            ))}
          </div>
          <ErrorLine error={move.error} />
        </div>
      )}
      {p.can_submit_resolution && <ResolutionForm issueId={issue.id} />}
      {p.can_decide_resolution && issue.resolution && issue.resolution.outcome === 'pending' && (
        <DecisionForm issueId={issue.id} resolutionId={issue.resolution.id} />
      )}
      {p.can_edit_title && <TitleForm issue={issue} />}
    </section>
  )
}

/** Also used by the field crew view, where the camera opens straight away. */
export function ResolutionForm({
  issueId,
  onDone,
  camera = false,
}: {
  issueId: number
  onDone?: () => void
  /** On phones, open the rear camera directly instead of the gallery. */
  camera?: boolean
}) {
  const { t } = useTranslation()
  const submit = useSubmitResolution(issueId)
  const demo = Boolean(useMe().data?.is_demo)
  const [note, setNote] = useState('')
  const [photos, setPhotos] = useState<{ id: string; url: string }[]>([])
  const [uploading, setUploading] = useState(false)
  const [uploadError, setUploadError] = useState<unknown>(null)
  async function add(file: File) {
    setUploading(true)
    setUploadError(null)
    try {
      const ev = await uploadEvidence(await compressImage(file), {})
      setPhotos((p) => [...p, { id: ev.id, url: ev.url }])
    } catch (e) {
      setUploadError(e)
    } finally {
      setUploading(false)
    }
  }
  return (
    <form
      className="space-y-2 border-t border-navy-100 pt-4"
      onSubmit={(e) => {
        e.preventDefault()
        submit.mutate({ note, evidence_ids: photos.map((p) => p.id) }, { onSuccess: () => onDone?.() })
      }}
    >
      <h3 className="text-sm font-semibold">{t('actions.resolutionTitle')}</h3>
      <p className="text-xs text-navy-700">{t('actions.resolutionHint')}</p>
      <label className="block text-sm">
        {t('actions.resolutionNote')}
        <textarea
          value={note}
          onChange={(e) => setNote(e.target.value)}
          rows={2}
          className={`${input} mt-1`}
        />
      </label>
      <div className="flex flex-wrap items-center gap-2">
        {photos.map((p) => (
          <img key={p.id} src={p.url} alt="" className="h-16 w-16 rounded object-cover" />
        ))}
        {demo && <span className="text-xs text-navy-700">{t('demo.noPhotos')}</span>}
        {!demo && photos.length < 4 && (
          <label className={`${btn} cursor-pointer`}>
            {uploading ? t('report.uploading') : t('report.addPhoto')}
            <input
              type="file"
              accept="image/jpeg,image/png,image/webp"
              capture={camera ? 'environment' : undefined}
              className="sr-only"
              onChange={(e) => {
                const f = e.target.files?.[0]
                if (f) void add(f)
              }}
            />
          </label>
        )}
      </div>
      <ErrorLine error={uploadError ?? submit.error} />
      <button
        type="submit"
        className={primary}
        disabled={note.trim().length < 10 || submit.isPending || uploading}
      >
        {t('actions.resolutionSubmit')}
      </button>
    </form>
  )
}

const OUTCOMES = [
  ['verified', 'decisionVerified'],
  ['needs_more_evidence', 'decisionNeedsMore'],
  ['partially_resolved', 'decisionPartial'],
] as const

function DecisionForm({ issueId, resolutionId }: { issueId: number; resolutionId: number }) {
  const { t } = useTranslation()
  const decide = useDecideResolution(issueId, resolutionId)
  const [outcome, setOutcome] = useState<string>('verified')
  const [reason, setReason] = useState('')
  return (
    <form
      className="space-y-2 border-t border-navy-100 pt-4"
      onSubmit={(e) => {
        e.preventDefault()
        decide.mutate({ outcome, reason: reason || null })
      }}
    >
      <h3 className="text-sm font-semibold">{t('actions.decisionTitle')}</h3>
      <fieldset className="flex flex-wrap gap-2 text-sm">
        <legend className="sr-only">{t('actions.decisionTitle')}</legend>
        {OUTCOMES.map(([value, key]) => (
          <label
            key={value}
            className="flex items-center gap-1.5 rounded-md border border-navy-100 px-2 py-1"
          >
            <input
              type="radio"
              name="outcome"
              checked={outcome === value}
              onChange={() => setOutcome(value)}
            />
            {t(`actions.${key}`)}
          </label>
        ))}
      </fieldset>
      <label className="block text-sm">
        {outcome === 'verified' ? t('actions.reason') : t('actions.reasonRequired')}
        <input value={reason} onChange={(e) => setReason(e.target.value)} className={`${input} mt-1`} />
      </label>
      <ErrorLine error={decide.error} />
      <button type="submit" className={primary} disabled={decide.isPending}>
        {t('actions.decisionSubmit')}
      </button>
    </form>
  )
}

function TitleForm({ issue }: { issue: IssueDetail }) {
  const { t } = useTranslation()
  const edit = useEditTitle(issue.id)
  const [title, setTitle] = useState(issue.title)
  const [reason, setReason] = useState('')
  return (
    <details className="border-t border-navy-100 pt-4">
      <summary className="cursor-pointer text-sm font-semibold">{t('actions.retitle')}</summary>
      <form
        className="mt-2 space-y-2"
        onSubmit={(e) => {
          e.preventDefault()
          edit.mutate({ title, reason })
        }}
      >
        <input
          value={title}
          onChange={(e) => setTitle(e.target.value)}
          className={input}
          aria-label={t('actions.retitle')}
        />
        <input
          value={reason}
          onChange={(e) => setReason(e.target.value)}
          placeholder={t('actions.retitleReason')}
          aria-label={t('actions.retitleReason')}
          className={input}
        />
        <ErrorLine error={edit.error} />
        <button type="submit" className={primary} disabled={edit.isPending || reason.trim().length < 3}>
          {t('actions.retitleSave')}
        </button>
      </form>
    </details>
  )
}

/** The claimed fix, its challenge window and community confirmations (U9). */
export function ResolutionCard({ issue }: { issue: IssueDetail }) {
  const { t } = useTranslation()
  const [now] = useState(() => Date.now())
  const r = issue.resolution
  if (!r) return null
  const windowOpen = new Date(r.challenge_until).getTime() > now
  const askResidents = issue.status === 'resolution_submitted' && !r.submitted_by_me
  return (
    <section
      data-tour="resolution"
      className="rounded-xl border border-teal-600/30 bg-white p-4"
      aria-labelledby="fix"
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 id="fix" className="font-semibold">
          {t('resolution.title')}
        </h2>
        <span className="rounded-full bg-teal-50 px-2 py-0.5 text-xs text-teal-600">
          {t(`resolution.outcome.${r.outcome}`)}
        </span>
      </div>
      <p className="mt-1 text-xs text-navy-700">
        {t('resolution.submitted', { when: relativeTime(r.submitted_at) })} ·{' '}
        {r.outcome === 'pending'
          ? windowOpen
            ? t('resolution.window', { when: formatDate(r.challenge_until) })
            : t('resolution.windowClosed')
          : r.decided_at && formatDate(r.decided_at)}
        {r.submitted_by_me && ` · ${t('resolution.yours')}`}
      </p>
      <p className="mt-2">{r.note}</p>
      {r.decision_reason && <p className="mt-1 text-sm text-navy-700">{r.decision_reason}</p>}
      {r.photos.length > 0 && (
        <ul className="mt-2 flex flex-wrap gap-2">
          {r.photos.map((p) => (
            <li key={p.id}>
              <img src={p.url} alt={t('resolution.photoAlt')} className="h-24 w-32 rounded object-cover" />
            </li>
          ))}
        </ul>
      )}
      <p className="mt-2 text-sm">{t('resolution.confirmations', { count: r.confirmations })}</p>
      {askResidents && (
        <div className="mt-3 rounded-md bg-navy-50 p-3 text-sm">
          <p>{t('resolution.askResidents')}</p>
          <div className="mt-2 flex flex-wrap gap-2">
            <Link to={`/report?issue=${issue.id}&obs=looks_fixed`} className={primary}>
              {t('resolution.looksFixed')}
            </Link>
            <Link to={`/report?issue=${issue.id}&obs=still_present`} className={btn}>
              {t('resolution.stillThere')}
            </Link>
          </div>
        </div>
      )}
    </section>
  )
}

export function WatchBanner({ issue }: { issue: IssueDetail }) {
  const { t } = useTranslation()
  if (issue.status !== 'watching' || !issue.watch_until) return null
  return (
    <p className="rounded-md bg-teal-50 px-4 py-2 text-sm text-teal-600">
      {t('resolution.watching', { date: formatDate(issue.watch_until) })}{' '}
      <Link className="underline" to={`/report?issue=${issue.id}&obs=still_present`}>
        {t('resolution.stillThere')}
      </Link>
    </p>
  )
}

const KINDS = [
  'worse_at_night',
  'here_since',
  'access_blocked',
  'safety_risk',
  'smell_or_health',
  'other',
] as const

/** Typed context notes (U14 B): structure first, free text optional and screened. */
export function NotesSection({ issue }: { issue: IssueDetail }) {
  const { t } = useTranslation()
  const me = useMe().data
  const add = useAddNote(issue.id)
  const [kind, setKind] = useState<(typeof KINDS)[number]>('worse_at_night')
  const [text, setText] = useState('')
  const [since, setSince] = useState('')
  return (
    <section aria-labelledby="notes">
      <h2 id="notes" className="font-semibold">
        {t('notes.title')}
      </h2>
      {issue.notes.length === 0 && <p className="mt-1 text-sm text-navy-700">{t('notes.empty')}</p>}
      <ul className="mt-2 flex flex-wrap gap-2">
        {issue.notes.map((n) => (
          <li key={n.id} className="rounded-lg border border-navy-100 bg-white px-3 py-1.5 text-sm">
            <span className="font-medium">{t(`notes.kinds.${n.kind}`)}</span>
            {n.since && <span> {formatDate(n.since).split(',')[0]}</span>}
            {n.text && <span className="text-navy-700"> · {n.text}</span>}
            {n.moderation_state === 'held' && <span className="text-amber-600"> · {t('notes.held')}</span>}
          </li>
        ))}
      </ul>
      {me ? (
        <form
          className="mt-3 flex flex-wrap items-end gap-2"
          onSubmit={(e) => {
            e.preventDefault()
            add.mutate(
              { kind, text: text || null, since: kind === 'here_since' && since ? since : null },
              { onSuccess: () => setText('') },
            )
          }}
        >
          <label className="text-sm">
            {t('notes.kind')}
            <select
              value={kind}
              onChange={(e) => setKind(e.target.value as (typeof KINDS)[number])}
              className={`${input} mt-1`}
            >
              {KINDS.map((k) => (
                <option key={k} value={k}>
                  {t(`notes.kinds.${k}`)}
                </option>
              ))}
            </select>
          </label>
          {kind === 'here_since' && (
            <label className="text-sm">
              {t('notes.since')}
              <input
                type="date"
                value={since}
                onChange={(e) => setSince(e.target.value)}
                className={`${input} mt-1`}
              />
            </label>
          )}
          <label className="min-w-48 flex-1 text-sm">
            {t('notes.text')}
            <input
              value={text}
              maxLength={300}
              onChange={(e) => setText(e.target.value)}
              className={`${input} mt-1`}
            />
          </label>
          <button type="submit" className={primary} disabled={add.isPending}>
            {t('notes.submit')}
          </button>
          <div className="w-full">
            <ErrorLine error={add.error} />
          </div>
        </form>
      ) : (
        <p className="mt-2 text-sm">
          <Link to="/login" className="underline">
            {t('notes.signIn')}
          </Link>
        </p>
      )}
    </section>
  )
}

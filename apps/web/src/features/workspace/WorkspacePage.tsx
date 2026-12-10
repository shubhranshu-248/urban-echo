import { useEffect, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, useNavigate, useSearchParams } from 'react-router'
import { ApiError } from '../../api/client'
import {
  useAdminUsers,
  useDecideAppeal,
  useMe,
  useModerate,
  useModerateNote,
  useQueue,
  useSetRole,
  type QueueItem,
} from '../../api/hooks'
import { StatusBadge } from '../../components/StatusBadge'
import { WorkBoard } from '../partner/WorkBoard'
import { AuditLog } from '../platform/AuditLog'
import { Integrations } from '../platform/Integrations'
import { relativeTime } from '../../lib/format'

const btn =
  'rounded-md border border-navy-100 bg-white px-3 py-1.5 text-sm hover:bg-navy-50 disabled:opacity-50'
const primary =
  'rounded-md bg-navy-900 px-3 py-1.5 text-sm font-medium text-white hover:bg-navy-800 disabled:opacity-50'

type Tab = 'moderation' | 'fieldwork' | 'integrations' | 'audit' | 'users'

export function WorkspacePage() {
  const { t } = useTranslation()
  const me = useMe().data
  const [params, setParams] = useSearchParams()
  if (!me) return null
  const role = me.role
  const tabs: Tab[] = [
    ...(role === 'moderator' || role === 'admin' ? (['moderation'] as const) : []),
    ...(role === 'partner' || role === 'resolver' || role === 'admin' ? (['fieldwork'] as const) : []),
    ...(role === 'partner' || role === 'admin' ? (['integrations'] as const) : []),
    ...(role === 'moderator' || role === 'admin' ? (['audit'] as const) : []),
    ...(role === 'admin' ? (['users'] as const) : []),
  ]
  const tab = (tabs as string[]).includes(params.get('tab') ?? '') ? (params.get('tab') as Tab) : tabs[0]
  return (
    <section className="mx-auto max-w-5xl px-4 py-8">
      <h1 className="text-2xl font-semibold">{t('workspace.title')}</h1>
      <div className="mt-4 flex gap-1 border-b border-navy-100" role="tablist">
        {tabs.map((x) => (
          <button
            key={x}
            role="tab"
            aria-selected={tab === x}
            onClick={() => setParams({ tab: x }, { replace: true })}
            className={`-mb-px border-b-2 px-3 py-2 text-sm ${tab === x ? 'border-navy-900 font-medium' : 'border-transparent text-navy-700'}`}
          >
            {t(`workspace.${x}`)}
          </button>
        ))}
      </div>
      <div className="mt-6">
        {tab === 'moderation' && <Moderation />}
        {tab === 'fieldwork' && <WorkBoard />}
        {tab === 'integrations' && <Integrations />}
        {tab === 'audit' && <AuditLog />}
        {tab === 'users' && <Users myId={me.id} />}
      </div>
    </section>
  )
}

// ---- moderation queue ------------------------------------------------------------------

function Moderation() {
  const { t } = useTranslation()
  const [kind, setKind] = useState<'all' | 'held' | 'appeals'>('all')
  const queue = useQueue(kind)
  const moderate = useModerate()
  const moderateNote = useModerateNote()
  const [index, setIndex] = useState(0)
  const [pending, setPending] = useState<'hold' | 'reject' | null>(null)
  const navigate = useNavigate()
  const items = queue.data?.reports ?? []
  const current = items[Math.min(index, items.length - 1)]

  // Keyboard shortcuts (U16): J/K move, A approve, H hold, R reject, O open the issue.
  useEffect(() => {
    function onKey(e: KeyboardEvent) {
      const el = e.target as HTMLElement
      if (['INPUT', 'TEXTAREA', 'SELECT'].includes(el.tagName) || e.metaKey || e.ctrlKey || !current) return
      const k = e.key.toLowerCase()
      if (k === 'j') setIndex((i) => Math.min(i + 1, items.length - 1))
      else if (k === 'k') setIndex((i) => Math.max(i - 1, 0))
      else if (k === 'a' && !current.appeal_reason)
        moderate.mutate({ reportId: current.report_id, action: 'approve' })
      else if (k === 'h' && !current.appeal_reason) setPending('hold')
      else if (k === 'r' && !current.appeal_reason) setPending('reject')
      else if (k === 'o') void navigate(`/issues/${current.issue_id}`)
      else return
      e.preventDefault()
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [current, items.length, moderate, navigate])

  return (
    <div>
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex gap-1">
          {(['all', 'held', 'appeals'] as const).map((k) => (
            <button
              key={k}
              onClick={() => {
                setKind(k)
                setIndex(0)
              }}
              className={kind === k ? primary : btn}
              aria-pressed={kind === k}
            >
              {t(`workspace.kinds.${k}`)}
            </button>
          ))}
        </div>
        <p className="text-xs text-navy-700">{t('workspace.shortcuts')}</p>
      </div>
      {queue.isPending && <p className="mt-4">{t('common.loading')}</p>}
      {queue.data && items.length === 0 && <p className="mt-4 text-navy-700">{t('workspace.queueEmpty')}</p>}
      {moderate.error && (
        <p className="mt-2 text-sm text-amber-600" role="alert">
          {moderate.error instanceof ApiError ? moderate.error.message : t('common.error')}
        </p>
      )}
      <ul className="mt-4 space-y-2">
        {items.map((item, i) => (
          <QueueCard
            key={item.report_id}
            item={item}
            active={item === current}
            onFocus={() => setIndex(i)}
            pending={item === current ? pending : null}
            setPending={setPending}
            reasons={queue.data!}
          />
        ))}
      </ul>
      {(queue.data?.notes.length ?? 0) > 0 && (
        <div className="mt-8">
          <h2 className="font-semibold">{t('workspace.heldNotes')}</h2>
          <ul className="mt-2 space-y-2">
            {queue.data!.notes.map((n) => (
              <li
                key={n.id}
                className="flex flex-wrap items-center gap-3 rounded-xl border border-navy-100 bg-white p-3 text-sm"
              >
                <Link to={`/issues/${n.issue_id}`} className="underline">
                  #{n.issue_id}
                </Link>
                <span>{n.text}</span>
                <span className="text-amber-600">
                  {t('workspace.pii', { kinds: n.pii_flags.join(', ') })}
                </span>
                <span className="ml-auto flex gap-2">
                  <button
                    className={btn}
                    onClick={() => moderateNote.mutate({ noteId: n.id, action: 'approve' })}
                  >
                    {t('workspace.approve')}
                  </button>
                  <button
                    className={btn}
                    onClick={() => moderateNote.mutate({ noteId: n.id, action: 'reject' })}
                  >
                    {t('workspace.reject')}
                  </button>
                </span>
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  )
}

function QueueCard({
  item,
  active,
  onFocus,
  pending,
  setPending,
  reasons,
}: {
  item: QueueItem
  active: boolean
  onFocus: () => void
  pending: 'hold' | 'reject' | null
  setPending: (p: 'hold' | 'reject' | null) => void
  reasons: { reject_reasons: string[]; hold_reasons: string[] }
}) {
  const { t } = useTranslation()
  const moderate = useModerate()
  const appeal = useDecideAppeal()
  const [note, setNote] = useState('')
  const options = pending === 'hold' ? reasons.hold_reasons : reasons.reject_reasons
  return (
    <li
      onClick={onFocus}
      className={`rounded-xl border bg-white p-4 ${active ? 'border-navy-900 ring-1 ring-navy-900' : 'border-navy-100'}`}
      aria-current={active || undefined}
    >
      <div className="flex flex-wrap items-center gap-2 text-xs text-navy-700">
        <Link to={`/issues/${item.issue_id}`} className="font-medium text-navy-900 underline">
          {item.issue_ref}: {item.issue_title}
        </Link>
        <StatusBadge status={item.issue_status} />
        <span>
          {t('priority.value', { value: item.priority })} · {t(`observation.${item.observation_type}`)} ·{' '}
          {relativeTime(item.created_at)}
        </span>
        {item.synthetic && (
          <span className="rounded border border-dashed px-1">{t('workspace.synthetic')}</span>
        )}
        {item.pii_flags.length > 0 && (
          <span className="text-amber-600">{t('workspace.pii', { kinds: item.pii_flags.join(', ') })}</span>
        )}
      </div>
      <p className="mt-2">{item.description}</p>
      {item.photos.length > 0 && (
        <div className="mt-2 flex gap-2">
          {item.photos.map((p) => (
            <img key={p.id} src={p.url} alt="" className="h-20 w-28 rounded object-cover" />
          ))}
        </div>
      )}
      {item.appeal_reason ? (
        <div className="mt-3 space-y-2 rounded-md bg-navy-50 p-3 text-sm">
          <p>{t('workspace.appealFrom', { reason: item.appeal_reason })}</p>
          <input
            value={note}
            onChange={(e) => setNote(e.target.value)}
            placeholder={t('workspace.appealNote')}
            aria-label={t('workspace.appealNote')}
            className="w-full rounded-md border border-navy-100 px-2 py-1"
          />
          <div className="flex gap-2">
            {[true, false].map((overturn) => (
              <button
                key={String(overturn)}
                className={overturn ? primary : btn}
                disabled={note.trim().length < 3 || appeal.isPending}
                onClick={() => appeal.mutate({ reportId: item.report_id, overturn, note })}
              >
                {t(overturn ? 'workspace.overturn' : 'workspace.uphold')}
              </button>
            ))}
          </div>
          {appeal.error && (
            <p className="text-amber-600">{appeal.error instanceof ApiError ? appeal.error.message : ''}</p>
          )}
        </div>
      ) : (
        <div className="mt-3 flex flex-wrap items-center gap-2">
          <button
            className={primary}
            onClick={() => moderate.mutate({ reportId: item.report_id, action: 'approve' })}
          >
            {t('workspace.approve')}
          </button>
          <button className={btn} onClick={() => setPending('hold')}>
            {t('workspace.hold')}
          </button>
          <button className={btn} onClick={() => setPending('reject')}>
            {t('workspace.reject')}
          </button>
          {active && pending && (
            <select
              autoFocus
              aria-label={t('workspace.chooseReason')}
              className="rounded-md border border-navy-100 px-2 py-1.5 text-sm"
              defaultValue=""
              onChange={(e) => {
                if (!e.target.value) return
                moderate.mutate({ reportId: item.report_id, action: pending, reason: e.target.value })
                setPending(null)
              }}
              onKeyDown={(e) => e.key === 'Escape' && setPending(null)}
            >
              <option value="">{t('workspace.chooseReason')}</option>
              {options.map((r) => (
                <option key={r} value={r}>
                  {t(`reasons.${r}`)}
                </option>
              ))}
            </select>
          )}
          {moderate.error && (
            <span className="text-sm text-amber-600">
              {moderate.error instanceof ApiError ? moderate.error.message : ''}
            </span>
          )}
        </div>
      )}
    </li>
  )
}

// ---- users and roles -------------------------------------------------------------------

const ROLES = ['resident', 'moderator', 'partner', 'resolver', 'admin'] as const

function Users({ myId }: { myId: string }) {
  const { t } = useTranslation()
  const [q, setQ] = useState('')
  const users = useAdminUsers(q)
  const setRole = useSetRole()
  const [draft, setDraft] = useState<Record<string, { role: string; reason: string }>>({})
  return (
    <div>
      <p className="text-sm text-navy-700">{t('workspace.usersIntro')}</p>
      <input
        type="search"
        value={q}
        onChange={(e) => setQ(e.target.value)}
        placeholder={t('workspace.search')}
        aria-label={t('workspace.search')}
        className="mt-3 w-full max-w-sm rounded-md border border-navy-100 px-3 py-2 text-sm"
      />
      {setRole.error && (
        <p className="mt-2 text-sm text-amber-600">
          {setRole.error instanceof ApiError ? setRole.error.message : t('common.error')}
        </p>
      )}
      <ul className="mt-4 space-y-2">
        {users.data?.map((u) => {
          const d = draft[u.id] ?? { role: u.role, reason: '' }
          const set = (patch: Partial<typeof d>) => setDraft((x) => ({ ...x, [u.id]: { ...d, ...patch } }))
          return (
            <li
              key={u.id}
              className="flex flex-wrap items-center gap-2 rounded-xl border border-navy-100 bg-white p-3 text-sm"
            >
              <span className="min-w-48 flex-1">
                <span className="font-medium">{u.display_name}</span>{' '}
                <span className="text-navy-700">{u.email}</span>
              </span>
              <select
                value={d.role}
                disabled={u.id === myId}
                onChange={(e) => set({ role: e.target.value })}
                aria-label={t('workspace.role')}
                className="rounded-md border border-navy-100 px-2 py-1"
              >
                {ROLES.map((r) => (
                  <option key={r} value={r}>
                    {t(`roles.${r}`)}
                  </option>
                ))}
              </select>
              {d.role !== u.role && (
                <>
                  <input
                    value={d.reason}
                    onChange={(e) => set({ reason: e.target.value })}
                    placeholder={t('workspace.roleReason')}
                    aria-label={t('workspace.roleReason')}
                    className="rounded-md border border-navy-100 px-2 py-1"
                  />
                  <button
                    className={primary}
                    disabled={d.reason.trim().length < 3 || setRole.isPending}
                    onClick={() => setRole.mutate({ userId: u.id, role: d.role, reason: d.reason })}
                  >
                    {t('workspace.save')}
                  </button>
                </>
              )}
            </li>
          )
        })}
      </ul>
    </div>
  )
}

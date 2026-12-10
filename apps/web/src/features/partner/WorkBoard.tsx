import { useMemo, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router'
import { ApiError } from '../../api/client'
import {
  useBoard,
  useBulk,
  useCategories,
  useCategoryLabel,
  useCrew,
  useMe,
  type BoardItem,
  type BulkOut,
} from '../../api/hooks'
import { SlaChip } from '../../components/SlaChip'
import { StatusBadge } from '../../components/StatusBadge'
import { SLA_ICON, SLA_STYLE, urgency } from '../../lib/sla'

type State = BoardItem['sla']['state']
type Stage = BoardItem['sla']['stage']
const STATES: State[] = ['breached', 'due_soon', 'on_track', 'paused']
const STAGES: Stage[] = ['acknowledge', 'fix', 'verify']
const BULK = ['acknowledge', 'assign', 'start_work'] as const

const chip = (on: boolean) =>
  `rounded-full border px-3 py-1 text-xs ${on ? 'border-navy-900 bg-navy-900 text-white' : 'border-navy-100 bg-white hover:bg-navy-50'}`

/**
 * The ward office's board: every open job with its service timer, most urgent first.
 * Select several to acknowledge, assign or start them in one step; each is still checked
 * and recorded on its own timeline.
 */
export function WorkBoard() {
  const { t } = useTranslation()
  const me = useMe().data
  const isPartner = me?.role === 'partner' || me?.role === 'admin'
  const board = useBoard()
  const categories = useCategories()
  const [state, setState] = useState<State | null>(null)
  const [stage, setStage] = useState<Stage | null>(null)
  const [category, setCategory] = useState<number | null>(null)
  const [sort, setSort] = useState<'urgency' | 'priority'>('urgency')
  const [selected, setSelected] = useState<Set<number>>(new Set())
  const [now] = useState(() => Date.now())
  const [result, setResult] = useState<BulkOut | null>(null)

  const items = useMemo(() => {
    const list = (board.data?.items ?? []).filter(
      (i) =>
        (!state || i.sla.state === state) &&
        (!stage || i.sla.stage === stage) &&
        (!category || i.issue.category_id === category),
    )
    return sort === 'urgency'
      ? [...list].sort((a, b) => urgency(a.sla, now) - urgency(b.sla, now))
      : [...list].sort((a, b) => b.issue.priority - a.issue.priority)
  }, [board.data, state, stage, category, sort, now])

  const toggle = (id: number) =>
    setSelected((s) => {
      const next = new Set(s)
      if (next.has(id)) next.delete(id)
      else next.add(id)
      return next
    })
  const allShown = items.length > 0 && items.every((i) => selected.has(i.issue.id))

  if (board.isPending) return <p>{t('common.loading')}</p>
  if (board.isError) return <p className="text-amber-600">{t('common.error')}</p>
  const { counts, performance: p } = board.data

  return (
    <div className="pb-24">
      <p className="text-sm text-navy-700">{t('board.intro')}</p>
      <div className="mt-4 grid grid-cols-2 gap-3 sm:grid-cols-4">
        {STATES.map((s) => (
          <button
            key={s}
            type="button"
            aria-pressed={state === s}
            onClick={() => setState(state === s ? null : s)}
            className={`rounded-xl border p-3 text-left ${SLA_STYLE[s]} ${state === s ? 'ring-2 ring-navy-900' : ''}`}
          >
            <span className="flex items-center gap-1.5 text-xs font-medium uppercase tracking-wide">
              <span aria-hidden="true">{SLA_ICON[s]}</span>
              {t(`board.${s}`)}
            </span>
            <span className="mt-1 block text-2xl font-semibold text-navy-900">{counts[s] ?? 0}</span>
          </button>
        ))}
      </div>
      <p className="mt-3 text-sm text-navy-700">
        {p.acknowledged + p.fixes_submitted === 0
          ? t('board.perfNone', { days: p.days })
          : t('board.perf', {
              days: p.days,
              ack: p.acknowledged,
              ackOk: p.acknowledged_on_time,
              median: p.median_ack_hours ?? '–',
              fixes: p.fixes_submitted,
              fixOk: p.fixes_on_time,
            })}
      </p>

      <div className="mt-5 flex flex-wrap items-center gap-2">
        <button type="button" className={chip(stage === null)} onClick={() => setStage(null)}>
          {t('board.filterAll')}
        </button>
        {STAGES.map((s) => (
          <button key={s} type="button" className={chip(stage === s)} onClick={() => setStage(s)}>
            {t(`board.stage.${s}`)}
          </button>
        ))}
        <select
          aria-label={t('board.category')}
          value={category ?? ''}
          onChange={(e) => setCategory(e.target.value ? Number(e.target.value) : null)}
          className="rounded-md border border-navy-100 bg-white px-2 py-1 text-sm"
        >
          <option value="">{t('board.allCategories')}</option>
          {categories.data?.map((c) => (
            <option key={c.id} value={c.id}>
              {t(`category.${c.slug}`, { defaultValue: c.name })}
            </option>
          ))}
        </select>
        <select
          aria-label={t('board.sort')}
          value={sort}
          onChange={(e) => setSort(e.target.value as 'urgency' | 'priority')}
          className="rounded-md border border-navy-100 bg-white px-2 py-1 text-sm"
        >
          <option value="urgency">{t('board.sortUrgency')}</option>
          <option value="priority">{t('board.sortPriority')}</option>
        </select>
        <span className="ml-auto text-sm text-navy-700">{t('board.shown', { count: items.length })}</span>
      </div>

      {result && (
        <div role="status" className="mt-3 rounded-lg border border-navy-100 bg-white p-3 text-sm">
          <div className="flex items-start justify-between gap-3">
            <p className="font-medium">
              {t('board.bulkDone', { done: result.done, total: result.results.length })}
            </p>
            <button type="button" className="text-xs underline" onClick={() => setResult(null)}>
              {t('board.clear')}
            </button>
          </div>
          <ul className="mt-1 max-h-24 overflow-y-auto text-xs text-amber-600">
            {result.results
              .filter((r) => !r.ok)
              .map((r) => (
                <li key={r.issue_id}>
                  {t('board.bulkRefused', {
                    ref:
                      board.data.items.find((i) => i.issue.id === r.issue_id)?.issue.ref ?? `#${r.issue_id}`,
                    error: r.error,
                  })}
                </li>
              ))}
          </ul>
        </div>
      )}

      {items.length === 0 ? (
        <p className="mt-6 text-navy-700">{t('board.empty')}</p>
      ) : (
        <div className="mt-3 overflow-hidden rounded-xl border border-navy-100 bg-white">
          <label className="flex items-center gap-3 border-b border-navy-100 bg-navy-50 px-3 py-2 text-xs font-medium">
            <input
              type="checkbox"
              checked={allShown}
              onChange={() => setSelected(allShown ? new Set() : new Set(items.map((i) => i.issue.id)))}
            />
            {t('board.selectAll')}
          </label>
          <ul className="divide-y divide-navy-100">
            {items.slice(0, 200).map((i) => (
              <Row key={i.issue.id} item={i} now={now} checked={selected.has(i.issue.id)} onToggle={toggle} />
            ))}
          </ul>
        </div>
      )}

      {selected.size > 0 && (
        <BulkBar
          ids={[...selected]}
          isPartner={isPartner}
          onClear={() => setSelected(new Set())}
          onResult={setResult}
        />
      )}
    </div>
  )
}

function Row({
  item,
  now,
  checked,
  onToggle,
}: {
  item: BoardItem
  now: number
  checked: boolean
  onToggle: (id: number) => void
}) {
  const { t } = useTranslation()
  const catLabel = useCategoryLabel()
  const i = item.issue
  return (
    <li className={`flex items-start gap-3 px-3 py-2.5 ${checked ? 'bg-teal-50' : ''}`}>
      <input
        type="checkbox"
        className="mt-1"
        checked={checked}
        onChange={() => onToggle(i.id)}
        aria-label={t('board.select', { ref: i.ref })}
      />
      <div className="min-w-0 flex-1">
        <Link to={`/issues/${i.id}`} className="font-medium hover:underline">
          {i.title}
        </Link>
        <p className="text-xs text-navy-700">
          {i.ref} · {catLabel(i.category_slug)} · {t('priority.value', { value: i.priority })} ·{' '}
          {item.assignee?.name ?? t('board.unassigned')}
          {i.synthetic && (
            <span className="ml-1 rounded border border-dashed px-1">{t('workspace.synthetic')}</span>
          )}
        </p>
      </div>
      <div className="flex shrink-0 flex-col items-end gap-1">
        <SlaChip sla={item.sla} now={now} />
        <StatusBadge status={i.status} />
      </div>
    </li>
  )
}

function BulkBar({
  ids,
  isPartner,
  onClear,
  onResult,
}: {
  ids: number[]
  isPartner: boolean
  onClear: () => void
  onResult: (r: BulkOut) => void
}) {
  const { t } = useTranslation()
  const actions = BULK.filter((a) => isPartner || a === 'start_work')
  const [action, setAction] = useState<(typeof BULK)[number]>(actions[0])
  const [assignee, setAssignee] = useState('')
  const crew = useCrew(isPartner)
  const bulk = useBulk()

  return (
    <div className="fixed inset-x-0 bottom-16 z-30 px-4 sm:bottom-4">
      <div
        className="mx-auto max-w-5xl rounded-xl border border-navy-100 bg-white p-3 shadow-lg"
        role="region"
        aria-label={t('board.selected', { count: ids.length })}
      >
        <div className="flex flex-wrap items-center gap-2 text-sm">
          <span className="font-medium">{t('board.selected', { count: ids.length })}</span>
          <select
            aria-label={t('actions.title')}
            value={action}
            onChange={(e) => setAction(e.target.value as (typeof BULK)[number])}
            className="rounded-md border border-navy-100 px-2 py-1"
          >
            {actions.map((a) => (
              <option key={a} value={a}>
                {t(`actions.${a}`)}
              </option>
            ))}
          </select>
          {action === 'assign' && (
            <select
              aria-label={t('board.assignTo')}
              value={assignee}
              onChange={(e) => setAssignee(e.target.value)}
              className="rounded-md border border-navy-100 px-2 py-1"
            >
              <option value="">{t('board.office')}</option>
              {crew.data?.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.name} · {t('board.jobs', { count: c.open_jobs })}
                </option>
              ))}
            </select>
          )}
          <button
            type="button"
            disabled={bulk.isPending}
            onClick={() =>
              bulk.mutate(
                { issue_ids: ids, action, assignee_id: action === 'assign' && assignee ? assignee : null },
                {
                  onSuccess: (r) => {
                    onResult(r)
                    onClear()
                  },
                },
              )
            }
            className="rounded-md bg-navy-900 px-3 py-1.5 font-medium text-white disabled:opacity-50"
          >
            {bulk.isPending ? t('actions.working') : t('board.apply')}
          </button>
          <button type="button" onClick={onClear} className="ml-auto underline">
            {t('board.clear')}
          </button>
        </div>
        {bulk.error && (
          <p role="alert" className="mt-2 text-sm text-amber-600">
            {bulk.error instanceof ApiError ? bulk.error.message : t('common.error')}
          </p>
        )}
      </div>
    </div>
  )
}

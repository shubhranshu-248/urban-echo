import {
  keepPreviousData,
  useMutation,
  useQuery,
  useQueryClient,
  type QueryClient,
} from '@tanstack/react-query'
import { useMemo } from 'react'
import { useTranslation } from 'react-i18next'
import { setSignedInHint, signedInHint } from '../lib/session'
import { api, ApiError } from './client'
import type { components } from './schema'

export type Me = components['schemas']['MeOut']
export type Category = components['schemas']['CategoryOut']
export type RegisterIn = components['schemas']['RegisterIn']
export type LoginIn = components['schemas']['LoginIn']

export function useHealth() {
  return useQuery({
    queryKey: ['health'],
    queryFn: () => api<{ status: string; version: string }>('/health?public=1'),
    staleTime: 60_000,
    retry: 1,
  })
}

/** The signed-in user, or null when signed out. */
export function useMe() {
  return useQuery({
    queryKey: ['me'],
    queryFn: async () => {
      try {
        const me = await api<Me>('/me')
        setSignedInHint(true)
        return me
      } catch (e) {
        if (e instanceof ApiError && e.status === 401) {
          setSignedInHint(false)
          return null
        }
        throw e
      }
    },
    staleTime: 5 * 60_000,
  })
}

/**
 * Whose view of the data to ask for. Signed-out visitors get the public view, which the
 * CDN caches; until /me answers, a remembered hint decides so nothing waits on it.
 */
export function useViewer(): 'public' | 'me' {
  const me = useMe()
  if (me.data === undefined) return signedInHint() ? 'me' : 'public'
  return me.data ? 'me' : 'public'
}

function withViewer(path: string, viewer: 'public' | 'me') {
  if (viewer === 'me') return path
  return path + (path.includes('?') ? '&' : '?') + 'public=1'
}

export function useCategories() {
  return useQuery({
    queryKey: ['categories'],
    queryFn: () => api<Category[]>('/categories'),
    staleTime: 10 * 60_000,
    meta: { persist: true },
  })
}

export function useLogin() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (body: LoginIn) => api<Me>('/auth/login', { method: 'POST', body: JSON.stringify(body) }),
    onSuccess: (me) => signedIn(qc, me),
  })
}

function signedIn(qc: QueryClient, me: Me) {
  setSignedInHint(true)
  qc.setQueryData(['me'], me)
}

export function useRegister() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (body: RegisterIn) =>
      api<Me>('/auth/register', { method: 'POST', body: JSON.stringify(body) }),
    onSuccess: (me) => signedIn(qc, me),
  })
}

export type DemoRole = 'moderator' | 'partner' | 'resolver'

/** One-click shared demo accounts; the server lets them change only demo data. */
export function useDemoLogin() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (role: DemoRole) => api<Me>('/auth/demo', { method: 'POST', body: JSON.stringify({ role }) }),
    onSuccess: (me) => {
      qc.removeQueries({ predicate: (q) => q.queryKey[0] !== 'me' })
      signedIn(qc, me)
    },
  })
}

export function useLogout() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: () => api<void>('/auth/logout', { method: 'POST' }),
    onSuccess: () => {
      setSignedInHint(false)
      qc.setQueryData(['me'], null)
      qc.removeQueries({ predicate: (q) => q.queryKey[0] !== 'me' })
      void qc.invalidateQueries()
    },
  })
}

// ---- Milestone 2: issues, reports, evidence ---------------------------------------

export type IssueSummary = components['schemas']['IssueSummary']
export type IssueDetail = components['schemas']['IssueDetail']
export type NearbyIssue = components['schemas']['NearbyIssue']
export type IssuePage = components['schemas']['IssuePage']
export type ReportCreateIn = components['schemas']['ReportCreateIn']
export type ReportCreatedOut = components['schemas']['ReportCreatedOut']
export type EvidenceOut = components['schemas']['EvidenceOut']
export type MyReport = components['schemas']['MyReportOut']

export type MatchReason = components['schemas']['MatchReason']
export type PriorityPart = components['schemas']['PriorityPart']
export type IssueLink = components['schemas']['IssueLinkOut']

export type IssueFilters = {
  category?: string
  status: 'open' | 'resolved' | 'all'
  q?: string
  sort?: 'priority' | 'recent'
}

const OPEN = new Set([
  'submitted',
  'under_review',
  'confirmed',
  'acknowledged',
  'assigned',
  'in_progress',
  'resolution_submitted',
])
const RESOLVED = new Set(['verified_resolved', 'watching', 'closed'])

export function inStatusGroup(status: string, group: IssueFilters['status']) {
  if (group === 'open') return OPEN.has(status)
  if (group === 'resolved') return RESOLVED.has(status)
  return status !== 'rejected'
}

/**
 * Every visible issue, fetched once and kept warm. Filters, search and sorting then run
 * in the browser, so changing them is instant instead of a network round trip.
 */
export function useAllIssues() {
  const viewer = useViewer()
  return useQuery({
    queryKey: ['issues', viewer],
    queryFn: () => api<IssuePage>(withViewer('/issues?status=all&limit=500', viewer)),
    staleTime: 30_000,
    placeholderData: keepPreviousData,
    meta: { persist: viewer === 'public' },
  })
}

export function useIssues(filters: IssueFilters) {
  const all = useAllIssues()
  const data = useMemo(() => {
    if (!all.data) return undefined
    const q = filters.q?.trim().toLowerCase()
    const items = all.data.items.filter(
      (i) =>
        inStatusGroup(i.status, filters.status) &&
        (!filters.category || i.category_slug === filters.category) &&
        (!q || i.title.toLowerCase().includes(q) || i.ref.toLowerCase().includes(q)),
    )
    items.sort((a, b) =>
      filters.sort === 'recent'
        ? b.updated_at.localeCompare(a.updated_at) || b.id - a.id
        : b.priority - a.priority || b.updated_at.localeCompare(a.updated_at) || b.id - a.id,
    )
    return { items, total: items.length }
  }, [all.data, filters.status, filters.category, filters.q, filters.sort])
  return { ...all, data }
}

function issueQuery(id: number, viewer: 'public' | 'me') {
  return {
    queryKey: ['issue', id, viewer],
    queryFn: () => api<IssueDetail>(withViewer(`/issues/${id}`, viewer)),
    staleTime: 15_000,
    meta: { persist: viewer === 'public' },
  }
}

export function useIssue(id: number) {
  const viewer = useViewer()
  return useQuery({ ...issueQuery(id, viewer), enabled: Number.isFinite(id) })
}

/** What the list already knows about an issue, to paint its page before details arrive. */
export function useIssueSummary(id: number): IssueSummary | undefined {
  const all = useAllIssues()
  return all.data?.items.find((i) => i.id === id)
}

/** Warm an issue page on hover or focus, so the click feels instant. */
export function usePrefetchIssue() {
  const qc = useQueryClient()
  const viewer = useViewer()
  return (id: number) => void qc.prefetchQuery(issueQuery(id, viewer))
}

/** Scored match candidates. Pass the draft description to use the text signal too. */
export function useNearby(
  point: { lat: number; lng: number } | null,
  categoryId: number | null,
  description = '',
  enabled = true,
) {
  const q = description.trim()
  return useQuery({
    queryKey: ['nearby', point, categoryId, q],
    enabled: enabled && point !== null && categoryId !== null,
    staleTime: 30_000,
    placeholderData: keepPreviousData,
    queryFn: () => {
      const p = new URLSearchParams({ lat: String(point!.lat), lng: String(point!.lng) })
      p.set('category_id', String(categoryId))
      if (q) p.set('q', q.slice(0, 1000))
      return api<NearbyIssue[]>(`/issues/nearby?${p.toString()}`)
    },
  })
}

export function useCreateReport() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (body: ReportCreateIn) =>
      api<ReportCreatedOut>('/reports', { method: 'POST', body: JSON.stringify(body) }),
    onSuccess: (out) => {
      void qc.invalidateQueries({ queryKey: ['issues'] })
      void qc.invalidateQueries({ queryKey: ['issue', out.issue_id] })
      void qc.invalidateQueries({ queryKey: ['my-reports'] })
    },
  })
}

export function useMyReports() {
  return useQuery({ queryKey: ['my-reports'], queryFn: () => api<MyReport[]>('/me/reports') })
}

/** Multipart upload; the API client's JSON content-type must not be sent here. */
export async function uploadEvidence(
  file: Blob,
  fields: Record<string, string | number>,
): Promise<EvidenceOut> {
  const form = new FormData()
  form.append('file', file, 'photo.jpg')
  for (const [k, v] of Object.entries(fields)) form.append(k, String(v))
  const res = await fetch('/api/v1/evidence', {
    method: 'POST',
    body: form,
    credentials: 'same-origin',
    headers: { 'x-requested-with': 'urban-echo' },
  })
  if (!res.ok) {
    const body = (await res.json().catch(() => ({}))) as { detail?: string }
    throw new ApiError(res.status, typeof body.detail === 'string' ? body.detail : res.statusText)
  }
  return (await res.json()) as EvidenceOut
}

// ---- Milestone 4: lifecycle, verification, moderation, notes, admin -------------------

export type Resolution = components['schemas']['ResolutionOut']
export type IssueNote = components['schemas']['NoteOut']
export type QueueOut = components['schemas']['QueueOut']
export type QueueItem = components['schemas']['QueueItem']
export type UserRow = components['schemas']['UserRow']

/** Mutations that return the updated issue write it straight into the cache. */
function useIssueMutation<B>(issueId: number, path: string, method = 'POST') {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (body: B) =>
      api<IssueDetail>(`/issues/${issueId}${path}`, { method, body: JSON.stringify(body) }),
    onSuccess: (d) => {
      // Staff actions are signed in, so the answer is the signed-in view of the issue.
      qc.setQueryData(['issue', issueId, 'me'], d)
      void qc.invalidateQueries({ queryKey: ['issue', issueId, 'public'] })
      void qc.invalidateQueries({ queryKey: ['issues'] })
      void qc.invalidateQueries({ queryKey: ['queue'] })
      void qc.invalidateQueries({ queryKey: ['board'] })
    },
  })
}

export const useTransition = (id: number) =>
  useIssueMutation<{ action: string; reason?: string | null }>(id, '/transitions')
export const useSubmitResolution = (id: number) =>
  useIssueMutation<{ note: string; evidence_ids: string[] }>(id, '/resolutions')
export const useDecideResolution = (id: number, resolutionId: number) =>
  useIssueMutation<{ outcome: string; reason?: string | null }>(id, `/resolutions/${resolutionId}/decision`)
export const useAddNote = (id: number) =>
  useIssueMutation<{ kind: string; text?: string | null; since?: string | null }>(id, '/notes')
export const useEditTitle = (id: number) =>
  useIssueMutation<{ title: string; reason: string }>(id, '', 'PATCH')

export function useQueue(kind: 'all' | 'held' | 'appeals', enabled = true) {
  return useQuery({
    queryKey: ['queue', kind],
    enabled,
    queryFn: () => api<QueueOut>(`/moderation/queue?kind=${kind}`),
  })
}

function useStaffMutation<B>(path: (b: B) => string, body: (b: B) => unknown) {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (b: B) => api<void>(path(b), { method: 'POST', body: JSON.stringify(body(b)) }),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ['queue'] })
      void qc.invalidateQueries({ queryKey: ['issues'] })
      void qc.invalidateQueries({ queryKey: ['issue'] })
      void qc.invalidateQueries({ queryKey: ['my-reports'] })
    },
  })
}

type ModerateArgs = {
  reportId: number
  action: 'approve' | 'hold' | 'reject'
  reason?: string
  note?: string
}
export const useModerate = () =>
  useStaffMutation<ModerateArgs>(
    (b) => `/moderation/reports/${b.reportId}`,
    ({ action, reason, note }) => ({ action, reason, note }),
  )
export const useDecideAppeal = () =>
  useStaffMutation<{ reportId: number; overturn: boolean; note: string }>(
    (b) => `/moderation/reports/${b.reportId}/appeal`,
    ({ overturn, note }) => ({ overturn, note }),
  )
export const useModerateNote = () =>
  useStaffMutation<{ noteId: number; action: 'approve' | 'reject' }>(
    (b) => `/moderation/notes/${b.noteId}`,
    ({ action }) => ({ action }),
  )
export const useAppeal = () =>
  useStaffMutation<{ reportId: number; reason: string }>(
    (b) => `/reports/${b.reportId}/appeal`,
    ({ reason }) => ({ reason }),
  )

export function useAdminUsers(q: string) {
  return useQuery({
    queryKey: ['admin-users', q],
    queryFn: () => api<UserRow[]>(`/admin/users${q ? `?q=${encodeURIComponent(q)}` : ''}`),
  })
}

export function useSetRole() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (b: { userId: string; role: string; reason: string }) =>
      api<Me>(`/admin/users/${b.userId}/role`, {
        method: 'PUT',
        body: JSON.stringify({ role: b.role, reason: b.reason }),
      }),
    onSuccess: () => void qc.invalidateQueries({ queryKey: ['admin-users'] }),
  })
}

// ---- Neighbourhood Pulse and the city feed -------------------------------------------

export type Pulse = components['schemas']['PulseOut']
export type ActivityItem = components['schemas']['ActivityItem']

export function usePulse(area?: string) {
  return useQuery({
    queryKey: ['pulse', area ?? 'city'],
    queryFn: () => api<Pulse>(area ? `/pulse?area=${encodeURIComponent(area)}` : '/pulse'),
    staleTime: 60_000,
    meta: { persist: true },
  })
}

export function useActivityFeed(limit = 12) {
  return useQuery({
    queryKey: ['activity-feed', limit],
    queryFn: () => api<ActivityItem[]>(`/activity?limit=${limit}`),
    staleTime: 15_000,
    refetchInterval: 60_000,
    meta: { persist: true },
  })
}

// ---- Following, places and the inbox ---------------------------------------------------

export type InboxItem = components['schemas']['NotificationOut']
export type Inbox = components['schemas']['InboxOut']
export type Zone = components['schemas']['ZoneOut']
export type ZoneIn = components['schemas']['ZoneIn']

/** Follow or unfollow, updating the page at once and rolling back if the server says no. */
export function useFollow(id: number) {
  const qc = useQueryClient()
  const viewer = useViewer()
  const key = ['issue', id, viewer]
  return useMutation({
    mutationFn: (follow: boolean) =>
      api<{ following: boolean; followers: number }>(`/issues/${id}/follow`, {
        method: follow ? 'PUT' : 'DELETE',
      }),
    onMutate: async (follow) => {
      await qc.cancelQueries({ queryKey: key })
      const before = qc.getQueryData<IssueDetail>(key)
      if (before)
        qc.setQueryData<IssueDetail>(key, {
          ...before,
          following: follow,
          followers: Math.max(0, before.followers + (follow ? 1 : -1)),
        })
      return { before }
    },
    onError: (_e, _v, ctx) => ctx?.before && qc.setQueryData(key, ctx.before),
    onSuccess: (state) => {
      const now = qc.getQueryData<IssueDetail>(key)
      if (now) qc.setQueryData<IssueDetail>(key, { ...now, ...state })
      void qc.invalidateQueries({ queryKey: ['following'] })
    },
  })
}

export function useFollowing() {
  return useQuery({
    queryKey: ['following'],
    queryFn: () => api<{ items: IssueSummary[] }>('/me/following'),
  })
}

export function useUnread(enabled: boolean) {
  return useQuery({
    queryKey: ['inbox', 'unread'],
    queryFn: () => api<number>('/me/inbox/unread'),
    enabled,
    refetchInterval: 60_000,
    refetchOnWindowFocus: true,
  })
}

export function useInbox() {
  return useQuery({ queryKey: ['inbox', 'list'], queryFn: () => api<Inbox>('/me/inbox') })
}

export function useMarkRead() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (ids?: number[]) =>
      api<number>('/me/inbox/read', { method: 'POST', body: JSON.stringify({ ids: ids ?? null }) }),
    onMutate: (ids) => {
      const list = qc.getQueryData<Inbox>(['inbox', 'list'])
      if (list) {
        const items = list.items.map((n) => (!ids || ids.includes(n.id) ? { ...n, read: true } : n))
        qc.setQueryData<Inbox>(['inbox', 'list'], { items, unread: items.filter((n) => !n.read).length })
        qc.setQueryData(['inbox', 'unread'], items.filter((n) => !n.read).length)
      }
    },
    onSettled: () => void qc.invalidateQueries({ queryKey: ['inbox'] }),
  })
}

export function useZones() {
  return useQuery({ queryKey: ['zones'], queryFn: () => api<Zone[]>('/me/zones') })
}

export function useAddZone() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (body: ZoneIn) => api<Zone>('/me/zones', { method: 'POST', body: JSON.stringify(body) }),
    onSuccess: (zone) => qc.setQueryData<Zone[]>(['zones'], (old) => [...(old ?? []), zone]),
  })
}

export function useDeleteZone() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (id: number) => api<void>(`/me/zones/${id}`, { method: 'DELETE' }),
    onMutate: (id) => qc.setQueryData<Zone[]>(['zones'], (old) => old?.filter((z) => z.id !== id)),
    onSettled: () => void qc.invalidateQueries({ queryKey: ['zones'] }),
  })
}

// ---- partner portal and field crew ----------------------------------------------------

export type Board = components['schemas']['BoardOut']
export type BoardItem = components['schemas']['BoardItem']
export type CrewMember = components['schemas']['CrewMember']
export type BulkOut = components['schemas']['BulkOut']

export function useBoard(mine = false) {
  return useQuery({
    queryKey: ['board', mine],
    queryFn: () => api<Board>(`/partner/board${mine ? '?mine=true' : ''}`),
    refetchInterval: 60_000,
  })
}

export function useCrew(enabled = true) {
  return useQuery({ queryKey: ['crew'], enabled, queryFn: () => api<CrewMember[]>('/partner/crew') })
}

export function useBulk() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (body: { issue_ids: number[]; action: string; assignee_id?: string | null }) =>
      api<BulkOut>('/partner/bulk', { method: 'POST', body: JSON.stringify(body) }),
    onSettled: () => {
      void qc.invalidateQueries({ queryKey: ['board'] })
      void qc.invalidateQueries({ queryKey: ['crew'] })
      void qc.invalidateQueries({ queryKey: ['issues'] })
      void qc.invalidateQueries({ queryKey: ['issue'] })
    },
  })
}

/** Category display name by slug, from the cached category list. */
export function useCategoryLabel() {
  const categories = useCategories()
  const { t } = useTranslation()
  return (slug: string) => {
    const c = categories.data?.find((x) => x.slug === slug)
    return t(`category.${slug}`, { defaultValue: c?.name ?? slug.replaceAll('-', ' ') })
  }
}

// ---- transparency hub --------------------------------------------------------------------

export type Scorecard = components['schemas']['ScorecardOut']
export type CategoryScore = components['schemas']['CategoryScore']

export function useScorecard() {
  return useQuery({
    queryKey: ['scorecard'],
    queryFn: () => api<Scorecard>('/transparency/scorecard'),
    staleTime: 5 * 60_000,
    meta: { persist: true },
  })
}

// ---- community circles -------------------------------------------------------------------

export type CircleList = components['schemas']['CircleList']
export type CircleDetail = components['schemas']['CircleDetail']
export type CircleIn = components['schemas']['CircleIn']

export function useCircles() {
  return useQuery({ queryKey: ['circles'], queryFn: () => api<CircleList>('/circles') })
}

export function useCircle(id: number) {
  return useQuery({
    queryKey: ['circle', id],
    enabled: Number.isFinite(id),
    queryFn: () => api<CircleDetail>(`/circles/${id}`),
  })
}

function useCircleMutation<B>(fn: (b: B) => Promise<CircleDetail>) {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: fn,
    onSuccess: (c) => {
      qc.setQueryData(['circle', c.id], c)
      void qc.invalidateQueries({ queryKey: ['circles'] })
    },
  })
}

export const useCreateCircle = () =>
  useCircleMutation((b: CircleIn) =>
    api<CircleDetail>('/circles', { method: 'POST', body: JSON.stringify(b) }),
  )
export const useJoinCircle = () =>
  useCircleMutation((code: string) =>
    api<CircleDetail>('/circles/join', { method: 'POST', body: JSON.stringify({ code }) }),
  )
export const useRotateCode = (id: number) =>
  useCircleMutation(() => api<CircleDetail>(`/circles/${id}/invite-code`, { method: 'POST' }))

export function useLeaveCircle() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (id: number) => api<void>(`/circles/${id}/membership`, { method: 'DELETE' }),
    onSuccess: (_, id) => {
      qc.removeQueries({ queryKey: ['circle', id] })
      void qc.invalidateQueries({ queryKey: ['circles'] })
    },
  })
}

// ---- platform: webhooks and audit --------------------------------------------------------

export type Endpoint = components['schemas']['EndpointOut']
export type Delivery = components['schemas']['DeliveryOut']
export type AuditRow = components['schemas']['AuditRow']
export type PlatformInfo = components['schemas']['PlatformInfo']

export function usePlatformInfo() {
  return useQuery({
    queryKey: ['platform'],
    queryFn: () => api<PlatformInfo>('/platform/info'),
    staleTime: Infinity,
  })
}

export function useEndpoints() {
  return useQuery({ queryKey: ['webhooks'], queryFn: () => api<Endpoint[]>('/webhooks') })
}

export function useDeliveries(id: number | null) {
  return useQuery({
    queryKey: ['webhooks', id, 'deliveries'],
    enabled: id !== null,
    queryFn: () => api<Delivery[]>(`/webhooks/${id}/deliveries`),
    refetchInterval: 15_000,
  })
}

export function useWebhookMutations() {
  const qc = useQueryClient()
  const refresh = () => void qc.invalidateQueries({ queryKey: ['webhooks'] })
  return {
    create: useMutation({
      mutationFn: (b: { url: string; events: string[] }) =>
        api<Endpoint>('/webhooks', { method: 'POST', body: JSON.stringify(b) }),
      onSuccess: refresh,
    }),
    remove: useMutation({
      mutationFn: (id: number) => api<void>(`/webhooks/${id}`, { method: 'DELETE' }),
      onSuccess: refresh,
    }),
    test: useMutation({
      mutationFn: (id: number) => api<Delivery>(`/webhooks/${id}/test`, { method: 'POST' }),
      onSuccess: refresh,
    }),
  }
}

export function useAudit(action: string) {
  return useQuery({
    queryKey: ['audit', action],
    queryFn: () => api<AuditRow[]>(`/admin/audit${action ? `?action=${encodeURIComponent(action)}` : ''}`),
  })
}

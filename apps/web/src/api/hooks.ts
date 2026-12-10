import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api, ApiError } from './client'
import type { components } from './schema'

export type Me = components['schemas']['MeOut']
export type Category = components['schemas']['CategoryOut']
export type RegisterIn = components['schemas']['RegisterIn']
export type LoginIn = components['schemas']['LoginIn']

export function useHealth() {
  return useQuery({
    queryKey: ['health'],
    queryFn: () => api<{ status: string; version: string }>('/health'),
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
        return await api<Me>('/me')
      } catch (e) {
        if (e instanceof ApiError && e.status === 401) return null
        throw e
      }
    },
    staleTime: 5 * 60_000,
  })
}

export function useCategories() {
  return useQuery({
    queryKey: ['categories'],
    queryFn: () => api<Category[]>('/categories'),
    staleTime: 10 * 60_000,
  })
}

export function useLogin() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (body: LoginIn) => api<Me>('/auth/login', { method: 'POST', body: JSON.stringify(body) }),
    onSuccess: (me) => qc.setQueryData(['me'], me),
  })
}

export function useRegister() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (body: RegisterIn) =>
      api<Me>('/auth/register', { method: 'POST', body: JSON.stringify(body) }),
    onSuccess: (me) => qc.setQueryData(['me'], me),
  })
}

export function useLogout() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: () => api<void>('/auth/logout', { method: 'POST' }),
    onSuccess: () => {
      qc.setQueryData(['me'], null)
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

export function useIssues(filters: IssueFilters) {
  const params = new URLSearchParams({
    status: filters.status,
    limit: '500',
    sort: filters.sort ?? 'priority',
  })
  if (filters.category) params.append('category', filters.category)
  if (filters.q) params.set('q', filters.q)
  return useQuery({
    queryKey: ['issues', filters],
    queryFn: () => api<IssuePage>(`/issues?${params.toString()}`),
    staleTime: 30_000,
  })
}

export function useIssue(id: number) {
  return useQuery({
    queryKey: ['issue', id],
    queryFn: () => api<IssueDetail>(`/issues/${id}`),
    enabled: Number.isFinite(id),
  })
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

import { useQuery } from '@tanstack/react-query'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router'
import { usePlatformInfo } from '../../api/hooks'

type Spec = { paths: Record<string, Record<string, { summary?: string; tags?: string[] }>> }
const METHODS = ['get', 'post', 'put', 'patch', 'delete'] as const
const METHOD_STYLE: Record<string, string> = {
  get: 'bg-teal-50 text-teal-600',
  post: 'bg-navy-50 text-navy-900',
  put: 'bg-amber-50 text-amber-600',
  patch: 'bg-amber-50 text-amber-600',
  delete: 'bg-amber-50 text-amber-600',
}

const QUICK = `# Open issues near you (public, cached at the edge)
curl "https://urban-echo-seven.vercel.app/api/v1/issues?status=open&public=1"

# Neighbourhood Pulse for the demo area
curl "https://urban-echo-seven.vercel.app/api/v1/pulse?area=echo-nagar-demo"

# Every public issue as GeoJSON (CC BY 4.0)
curl -O "https://urban-echo-seven.vercel.app/api/v1/open-data/issues.geojson"`

/** Developer portal: quick start, auth rules, webhooks and the live endpoint list. */
export function DevelopersPage() {
  const { t } = useTranslation()
  const info = usePlatformInfo()
  const spec = useQuery({
    queryKey: ['openapi'],
    staleTime: Infinity,
    queryFn: async () => (await (await fetch('/api/openapi.json')).json()) as Spec,
  })
  const groups = new Map<string, { method: string; path: string; summary: string }[]>()
  for (const [path, ops] of Object.entries(spec.data?.paths ?? {})) {
    for (const m of METHODS) {
      const op = ops[m]
      if (!op) continue
      const tag = op.tags?.[0] ?? 'other'
      groups.set(tag, [...(groups.get(tag) ?? []), { method: m, path, summary: op.summary ?? '' }])
    }
  }
  return (
    <section className="mx-auto max-w-5xl px-4 py-8">
      <h1 className="text-3xl font-semibold tracking-tight">{t('dev.title')}</h1>
      <p className="mt-2 max-w-3xl text-navy-700">{t('dev.intro')}</p>

      <div className="mt-8 grid gap-6 lg:grid-cols-2">
        <div className="rounded-xl border border-navy-100 bg-white p-5">
          <h2 className="text-lg font-semibold">{t('dev.quickTitle')}</h2>
          <p className="mt-1 text-sm text-navy-700">{t('dev.quickText')}</p>
          <pre tabIndex={0} className="mt-3 overflow-x-auto rounded bg-navy-900 p-3 text-xs text-white">
            {QUICK}
          </pre>
          <a href="/api/docs" className="mt-3 inline-block text-sm font-medium text-teal-600 underline">
            {t('dev.docs')} ↗
          </a>
        </div>
        <div className="space-y-4">
          <div className="rounded-xl border border-navy-100 bg-white p-5">
            <h2 className="text-lg font-semibold">{t('dev.authTitle')}</h2>
            <p className="mt-1 text-sm text-navy-700">{t('dev.authText')}</p>
          </div>
          <div className="rounded-xl border border-navy-100 bg-white p-5">
            <h2 className="text-lg font-semibold">{t('dev.hooksTitle')}</h2>
            <p className="mt-1 text-sm text-navy-700">
              {t('dev.hooksText', { events: info.data?.events.join(', ') ?? '…' })}
            </p>
          </div>
          <div className="rounded-xl border border-navy-100 bg-white p-5">
            <h2 className="text-lg font-semibold">{t('dev.dataTitle')}</h2>
            <p className="mt-1 text-sm text-navy-700">{t('dev.dataText')}</p>
            <Link
              to="/transparency"
              className="mt-2 inline-block text-sm font-medium text-teal-600 underline"
            >
              {t('transparency.title')} →
            </Link>
          </div>
        </div>
      </div>

      <h2 className="mt-10 text-xl font-semibold">{t('dev.endpointsTitle')}</h2>
      {spec.isPending && <p className="mt-3 text-sm">{t('dev.loading')}</p>}
      <div className="mt-3 grid gap-4 md:grid-cols-2">
        {[...groups.entries()].map(([tag, ops]) => (
          <div key={tag} className="rounded-xl border border-navy-100 bg-white p-4">
            <h3 className="font-semibold capitalize">{tag}</h3>
            <ul className="mt-2 space-y-1.5">
              {ops.map((o) => (
                <li key={o.method + o.path} className="text-xs">
                  <span
                    className={`mr-2 inline-block w-14 rounded px-1 text-center font-mono font-semibold uppercase ${METHOD_STYLE[o.method]}`}
                  >
                    {o.method}
                  </span>
                  <code className="break-all">{o.path}</code>
                  {o.summary && <span className="block pl-16 text-navy-700">{o.summary}</span>}
                </li>
              ))}
            </ul>
          </div>
        ))}
      </div>
    </section>
  )
}

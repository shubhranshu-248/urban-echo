import { useState, type FormEvent } from 'react'
import { useTranslation } from 'react-i18next'
import { ApiError } from '../../api/client'
import {
  useDeliveries,
  useEndpoints,
  usePlatformInfo,
  useWebhookMutations,
  type Endpoint,
} from '../../api/hooks'
import { relativeTime } from '../../lib/format'

const btn =
  'rounded-md border border-navy-100 bg-white px-3 py-1.5 text-sm hover:bg-navy-50 disabled:opacity-50'

/** Simulated webhooks: register, inspect signed deliveries, learn how to verify them. */
export function Integrations() {
  const { t } = useTranslation()
  const endpoints = useEndpoints()
  const [open, setOpen] = useState<number | null>(null)
  return (
    <div className="space-y-6">
      <p className="text-sm text-navy-700">{t('webhooks.intro')}</p>
      <AddEndpoint />
      {endpoints.data?.length === 0 && <p className="text-sm text-navy-700">{t('webhooks.none')}</p>}
      <ul className="space-y-3">
        {endpoints.data?.map((ep) => (
          <EndpointCard
            key={ep.id}
            ep={ep}
            open={open === ep.id}
            onToggle={() => setOpen(open === ep.id ? null : ep.id)}
          />
        ))}
      </ul>
      <details className="rounded-xl border border-navy-100 bg-white p-4 text-sm">
        <summary className="cursor-pointer font-medium">{t('webhooks.howTo')}</summary>
        <p className="mt-2 text-navy-700">{t('webhooks.howToText')}</p>
        <pre tabIndex={0} className="mt-2 overflow-x-auto rounded bg-navy-900 p-3 text-xs text-white">
          {VERIFY}
        </pre>
      </details>
    </div>
  )
}

const VERIFY = `import hashlib, hmac, time

def verify(secret: str, header: str, body: bytes) -> bool:
    parts = dict(p.split("=", 1) for p in header.split(","))
    if abs(time.time() - int(parts["t"])) > 300:
        return False
    mac = hmac.new(secret.encode(), parts["t"].encode() + b"." + body, hashlib.sha256)
    return hmac.compare_digest(mac.hexdigest(), parts["v1"])`

function AddEndpoint() {
  const { t } = useTranslation()
  const info = usePlatformInfo()
  const { create } = useWebhookMutations()
  const [url, setUrl] = useState('https://')
  const [events, setEvents] = useState<string[]>(['issue.status_changed'])
  function submit(e: FormEvent) {
    e.preventDefault()
    create.mutate({ url: url.trim(), events }, { onSuccess: () => setUrl('https://') })
  }
  return (
    <form onSubmit={submit} className="space-y-3 rounded-xl border border-navy-100 bg-white p-4">
      <label className="block text-sm">
        <span className="font-medium">{t('webhooks.url')}</span>
        <input
          type="url"
          value={url}
          onChange={(e) => setUrl(e.target.value)}
          maxLength={300}
          className="mt-1 block w-full rounded-md border border-navy-100 px-3 py-2 font-mono text-sm"
        />
      </label>
      <fieldset className="text-sm">
        <legend className="font-medium">{t('webhooks.events')}</legend>
        <div className="mt-1 flex flex-wrap gap-3">
          {info.data?.events.map((ev) => (
            <label key={ev} className="flex items-center gap-1.5 font-mono text-xs">
              <input
                type="checkbox"
                checked={events.includes(ev)}
                onChange={(e) =>
                  setEvents(e.target.checked ? [...events, ev] : events.filter((x) => x !== ev))
                }
              />
              {ev}
            </label>
          ))}
        </div>
      </fieldset>
      {create.error && (
        <p role="alert" className="text-sm text-amber-600">
          {create.error instanceof ApiError ? create.error.message : t('common.error')}
        </p>
      )}
      <button
        type="submit"
        disabled={create.isPending || events.length === 0 || url.length < 10}
        className="rounded-md bg-navy-900 px-3 py-1.5 text-sm font-medium text-white disabled:opacity-50"
      >
        {t('webhooks.add')}
      </button>
    </form>
  )
}

function EndpointCard({ ep, open, onToggle }: { ep: Endpoint; open: boolean; onToggle: () => void }) {
  const { t } = useTranslation()
  const { remove, test } = useWebhookMutations()
  const [reveal, setReveal] = useState(false)
  return (
    <li className="rounded-xl border border-navy-100 bg-white p-4">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div className="min-w-0">
          <p className="truncate font-mono text-sm font-medium">{ep.url}</p>
          <p className="text-xs text-navy-700">
            {ep.events.join(', ')} · {t('webhooks.deliveries', { count: ep.deliveries })}
          </p>
          <p className="mt-1 text-xs">
            {t('webhooks.secret')}:{' '}
            <code className="rounded bg-navy-50 px-1">{reveal ? ep.secret : '••••••••••••'}</code>{' '}
            <button type="button" className="underline" onClick={() => setReveal(!reveal)}>
              {reveal ? t('webhooks.hide') : t('webhooks.show')}
            </button>
          </p>
        </div>
        <div className="flex gap-2">
          <button type="button" className={btn} disabled={test.isPending} onClick={() => test.mutate(ep.id)}>
            {t('webhooks.test')}
          </button>
          <button type="button" className={btn} aria-expanded={open} onClick={onToggle}>
            {t('webhooks.log')}
          </button>
          <button type="button" className={`${btn} text-amber-600`} onClick={() => remove.mutate(ep.id)}>
            {t('webhooks.remove')}
          </button>
        </div>
      </div>
      {open && <Log id={ep.id} />}
    </li>
  )
}

function Log({ id }: { id: number }) {
  const { t } = useTranslation()
  const log = useDeliveries(id)
  if (log.isPending) return <p className="mt-3 text-sm">{t('common.loading')}</p>
  if (!log.data?.length) return <p className="mt-3 text-sm text-navy-700">{t('webhooks.logEmpty')}</p>
  return (
    <ul className="mt-3 space-y-2">
      {log.data.map((d) => (
        <li key={d.id}>
          <details className="rounded-lg border border-navy-100 p-2 text-sm">
            <summary className="flex cursor-pointer flex-wrap items-center gap-2">
              <code className="font-medium">{d.event}</code>
              <span className="rounded-full border border-dashed border-navy-700 px-1.5 text-[10px] uppercase">
                {t('webhooks.simulated')}
              </span>
              <span className="text-xs text-navy-700">{relativeTime(d.created_at)}</span>
            </summary>
            <p className="mt-2 text-xs text-navy-700">{t('webhooks.signature')}</p>
            <code className="block break-all rounded bg-navy-50 p-1 text-[11px]">{d.signature}</code>
            <pre
              tabIndex={0}
              className="mt-2 max-h-64 overflow-auto rounded bg-navy-900 p-2 text-[11px] text-white"
            >
              {JSON.stringify(d.payload, null, 2)}
            </pre>
          </details>
        </li>
      ))}
    </ul>
  )
}

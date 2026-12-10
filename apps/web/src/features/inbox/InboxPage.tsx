import { useTranslation } from 'react-i18next'
import { Link } from 'react-router'
import { useInbox, useMarkRead } from '../../api/hooks'
import { relativeTime } from '../../lib/format'

/** In-app updates about issues you follow and places you watch. No email, no tracking. */
export function InboxPage() {
  const { t } = useTranslation()
  const inbox = useInbox()
  const markRead = useMarkRead()
  return (
    <section className="mx-auto max-w-3xl px-4 py-10">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold">{t('inbox.title')}</h1>
          <p className="mt-1 text-sm text-navy-700">{t('inbox.intro')}</p>
        </div>
        {Boolean(inbox.data?.unread) && (
          <button
            type="button"
            onClick={() => markRead.mutate(undefined)}
            className="rounded-md border border-navy-100 bg-white px-3 py-1.5 text-sm hover:bg-navy-50"
          >
            {t('inbox.markAll')}
          </button>
        )}
      </div>
      {inbox.isPending && <p className="mt-6 text-sm">{t('common.loading')}</p>}
      {inbox.data?.items.length === 0 && (
        <div className="mt-6 rounded-xl border border-dashed border-navy-100 bg-white p-6 text-center text-navy-700">
          <p>{t('inbox.empty')}</p>
          <Link to="/places" className="mt-2 inline-block underline">
            {t('inbox.addPlace')}
          </Link>
        </div>
      )}
      <ul className="mt-6 space-y-2">
        {inbox.data?.items.map((n) => (
          <li key={n.id}>
            <Link
              to={`/issues/${n.issue_id}`}
              onClick={() => !n.read && markRead.mutate([n.id])}
              className={`flex gap-3 rounded-xl border p-4 transition-colors hover:border-navy-700 ${
                n.read ? 'border-navy-100 bg-white' : 'border-teal-600/40 bg-teal-50'
              }`}
            >
              {!n.read && (
                <span className="mt-1.5 h-2 w-2 shrink-0 rounded-full bg-teal-600" aria-hidden="true" />
              )}
              <span className="min-w-0 flex-1">
                <span className="block font-medium">
                  {t(`inbox.kind.${n.kind}`, {
                    zone: String(n.data.zone ?? ''),
                    circle: String(n.data.circle ?? ''),
                  })}
                </span>
                <span className="block truncate text-sm">
                  {n.ref} · {n.title}
                </span>
                <span className="text-xs text-navy-700">
                  {relativeTime(n.created_at)}
                  {Number(n.data.repeats) > 1 &&
                    ` · ${t('inbox.repeats', { count: Number(n.data.repeats) })}`}
                  {!n.read && <span className="sr-only"> · {t('inbox.unread')}</span>}
                </span>
              </span>
            </Link>
          </li>
        ))}
      </ul>
    </section>
  )
}

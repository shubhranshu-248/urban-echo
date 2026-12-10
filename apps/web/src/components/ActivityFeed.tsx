import { useTranslation } from 'react-i18next'
import { Link } from 'react-router'
import { useActivityFeed, type ActivityItem } from '../api/hooks'
import { relativeTime } from '../lib/format'

const ICON: Record<string, string> = {
  reported: '●',
  confirmed_by_resident: '+',
  confirmed: '✓',
  resolution_submitted: '⚒',
  verified: '★',
  reopened: '↺',
  closed: '■',
}

/** What just happened across the city: issues and moments only, never people. */
export function ActivityFeed({ limit = 8 }: { limit?: number }) {
  const { t } = useTranslation()
  const feed = useActivityFeed(limit)
  if (feed.isPending)
    return (
      <ul className="space-y-2" aria-busy="true">
        {Array.from({ length: 4 }, (_, n) => (
          <li key={n} className="h-10 animate-pulse rounded-md bg-navy-50" />
        ))}
      </ul>
    )
  if (!feed.data?.length) return <p className="text-sm text-navy-700">{t('pulse.feedEmpty')}</p>
  return (
    <ol className="space-y-1" aria-live="polite">
      {feed.data.map((item: ActivityItem, i) => (
        <li key={`${item.issue_id}-${item.kind}-${i}`}>
          <Link
            to={`/issues/${item.issue_id}`}
            className="flex items-start gap-3 rounded-md p-2 text-sm hover:bg-navy-50"
          >
            <span
              aria-hidden="true"
              className={`mt-0.5 flex h-6 w-6 shrink-0 items-center justify-center rounded-full text-xs ${
                item.kind === 'verified' || item.kind === 'closed'
                  ? 'bg-teal-50 text-teal-600'
                  : item.kind === 'reopened'
                    ? 'bg-amber-50 text-amber-600'
                    : 'bg-navy-50 text-navy-700'
              }`}
            >
              {ICON[item.kind] ?? '•'}
            </span>
            <span className="min-w-0 flex-1">
              <span className="block truncate font-medium">{item.title}</span>
              <span className="text-xs text-navy-700">
                {t(`pulse.kind.${item.kind}`)} · {item.ref} · {relativeTime(item.at)}
              </span>
            </span>
          </Link>
        </li>
      ))}
    </ol>
  )
}

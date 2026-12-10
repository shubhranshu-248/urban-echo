import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { useAudit } from '../../api/hooks'
import { formatDate } from '../../lib/format'

const PREFIXES = ['report.', 'resolution.', 'issue.link.', 'user.', 'category.', 'area.']

/** Read-only view of the append-only audit log. */
export function AuditLog() {
  const { t } = useTranslation()
  const [action, setAction] = useState('')
  const audit = useAudit(action)
  return (
    <div>
      <p className="text-sm text-navy-700">{t('audit.intro')}</p>
      <label className="mt-3 flex items-center gap-2 text-sm">
        {t('audit.filter')}
        <select
          value={action}
          onChange={(e) => setAction(e.target.value)}
          className="rounded-md border border-navy-100 bg-white px-2 py-1"
        >
          <option value="">{t('audit.all')}</option>
          {PREFIXES.map((p) => (
            <option key={p} value={p}>
              {p}*
            </option>
          ))}
        </select>
      </label>
      {audit.isPending && <p className="mt-3 text-sm">{t('common.loading')}</p>}
      {audit.data?.length === 0 && <p className="mt-3 text-sm text-navy-700">{t('audit.empty')}</p>}
      {Boolean(audit.data?.length) && (
        <div className="mt-3 overflow-x-auto rounded-xl border border-navy-100 bg-white">
          <table className="w-full min-w-[640px] text-left text-sm">
            <thead className="bg-navy-50 text-xs text-navy-700">
              <tr>
                <th scope="col" className="px-3 py-2 font-medium">
                  {t('audit.when')}
                </th>
                <th scope="col" className="px-3 py-2 font-medium">
                  {t('audit.who')}
                </th>
                <th scope="col" className="px-3 py-2 font-medium">
                  {t('audit.action')}
                </th>
                <th scope="col" className="px-3 py-2 font-medium">
                  {t('audit.target')}
                </th>
                <th scope="col" className="px-3 py-2 font-medium">
                  {t('audit.reason')}
                </th>
              </tr>
            </thead>
            <tbody className="divide-y divide-navy-100">
              {audit.data?.map((a) => (
                <tr key={a.id}>
                  <td className="whitespace-nowrap px-3 py-2 text-xs">{formatDate(a.created_at)}</td>
                  <td className="px-3 py-2">
                    {a.actor ?? t('audit.system')}
                    {a.actor_role && (
                      <span className="block text-xs text-navy-700">{t(`roles.${a.actor_role}`)}</span>
                    )}
                  </td>
                  <td className="px-3 py-2 font-mono text-xs">{a.action}</td>
                  <td className="px-3 py-2 font-mono text-xs">
                    {a.target_type} {a.target_id}
                  </td>
                  <td className="px-3 py-2 text-xs">{a.reason}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  )
}

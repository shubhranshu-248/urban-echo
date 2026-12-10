import type { FormEvent } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, useLocation, useNavigate } from 'react-router'
import { useLogin } from '../../api/hooks'
import { Field } from '../../components/Field'
import { AuthCard } from './AuthCard'
import { DemoRoles } from './DemoRoles'

export function LoginPage() {
  const { t } = useTranslation()
  const login = useLogin()
  const navigate = useNavigate()
  const from = (useLocation().state as { from?: string } | null)?.from ?? '/activity'

  function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault()
    const f = new FormData(e.currentTarget)
    login.mutate(
      { email: String(f.get('email')), password: String(f.get('password')) },
      { onSuccess: () => void navigate(from, { replace: true }) },
    )
  }

  return (
    <>
      <AuthCard
        title={t('auth.signInTitle')}
        error={login.error?.message}
        onSubmit={submit}
        footer={
          <>
            {t('auth.noAccount')}{' '}
            <Link to="/register" className="text-teal-600 underline">
              {t('auth.goRegister')}
            </Link>
          </>
        }
      >
        <Field label={t('auth.email')} name="email" type="email" autoComplete="email" required />
        <Field
          label={t('auth.password')}
          name="password"
          type="password"
          autoComplete="current-password"
          required
        />
        <button
          type="submit"
          disabled={login.isPending}
          className="rounded-md bg-navy-800 px-4 py-2 font-medium text-white hover:bg-navy-700 disabled:opacity-60"
        >
          {login.isPending ? t('auth.working') : t('auth.submitSignIn')}
        </button>
      </AuthCard>
      <div className="mx-auto max-w-2xl px-4 pb-10">
        <DemoRoles />
      </div>
    </>
  )
}

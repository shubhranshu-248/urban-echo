import type { FormEvent } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, useNavigate } from 'react-router'
import { useRegister } from '../../api/hooks'
import { Field } from '../../components/Field'
import { AuthCard } from './AuthCard'

export function RegisterPage() {
  const { t } = useTranslation()
  const register = useRegister()
  const navigate = useNavigate()

  function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault()
    const f = new FormData(e.currentTarget)
    register.mutate(
      {
        email: String(f.get('email')),
        display_name: String(f.get('display_name')),
        password: String(f.get('password')),
      },
      { onSuccess: () => void navigate('/activity', { replace: true }) },
    )
  }

  return (
    <AuthCard
      title={t('auth.registerTitle')}
      error={register.error?.message}
      onSubmit={submit}
      footer={
        <>
          {t('auth.haveAccount')}{' '}
          <Link to="/login" className="text-teal-600 underline">
            {t('auth.goSignIn')}
          </Link>
        </>
      }
    >
      <Field
        label={t('auth.displayName')}
        hint={t('auth.displayNameHint')}
        name="display_name"
        autoComplete="nickname"
        minLength={2}
        maxLength={60}
        required
      />
      <Field label={t('auth.email')} name="email" type="email" autoComplete="email" required />
      <Field
        label={t('auth.password')}
        hint={t('auth.passwordHint')}
        name="password"
        type="password"
        autoComplete="new-password"
        minLength={10}
        required
      />
      <button
        type="submit"
        disabled={register.isPending}
        className="rounded-md bg-navy-800 px-4 py-2 font-medium text-white hover:bg-navy-700 disabled:opacity-60"
      >
        {register.isPending ? t('auth.working') : t('auth.submitRegister')}
      </button>
    </AuthCard>
  )
}

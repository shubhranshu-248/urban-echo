import type { FormEvent, ReactNode } from 'react'

export function AuthCard(props: {
  title: string
  error?: string | null
  onSubmit: (e: FormEvent<HTMLFormElement>) => void
  children: ReactNode
  footer: ReactNode
}) {
  return (
    <section className="mx-auto max-w-md px-4 py-10">
      <h1 className="text-2xl font-semibold">{props.title}</h1>
      <form
        onSubmit={props.onSubmit}
        className="mt-6 flex flex-col gap-4 rounded-xl border border-navy-100 bg-white p-6 shadow-sm"
        noValidate
      >
        {props.error && (
          <p role="alert" className="rounded-md bg-amber-50 px-3 py-2 text-sm text-amber-600">
            {props.error}
          </p>
        )}
        {props.children}
      </form>
      <p className="mt-4 text-sm">{props.footer}</p>
    </section>
  )
}

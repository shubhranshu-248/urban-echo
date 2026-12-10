import { useId, type InputHTMLAttributes } from 'react'

type Props = InputHTMLAttributes<HTMLInputElement> & { label: string; hint?: string }

/** Labelled input with an optional hint, wired for screen readers. */
export function Field({ label, hint, ...input }: Props) {
  const id = useId()
  const hintId = hint ? `${id}-hint` : undefined
  return (
    <div className="flex flex-col gap-1">
      <label htmlFor={id} className="text-sm font-medium">
        {label}
      </label>
      <input
        id={id}
        aria-describedby={hintId}
        className="rounded-md border border-navy-100 bg-white px-3 py-2 text-base focus:border-teal-600"
        {...input}
      />
      {hint && (
        <p id={hintId} className="text-xs text-navy-700">
          {hint}
        </p>
      )}
    </div>
  )
}

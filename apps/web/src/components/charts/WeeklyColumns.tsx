import { useState } from 'react'

export type ColumnPoint = { label: string; value: number }

/**
 * One series of weekly counts as thin columns. Rounded data ends sit on a shared
 * baseline, gridlines stay recessive, only the peak and the latest week are labelled,
 * and every column has a hover/focus tooltip and an accessible name.
 */
export function WeeklyColumns({
  points,
  title,
  unit,
  color = 'var(--color-teal-600)',
}: {
  points: ColumnPoint[]
  title: string
  unit: (n: number) => string
  color?: string
}) {
  const [active, setActive] = useState<number | null>(null)
  const W = 560
  const H = 160
  const top = 18
  const bottom = 22
  const left = 4
  const plotH = H - top - bottom
  const max = Math.max(1, ...points.map((p) => p.value))
  const step = (W - left) / points.length
  const barW = Math.min(28, step * 0.62)
  const peak = points.reduce((best, p, i) => (p.value > points[best].value ? i : best), 0)
  const last = points.length - 1
  const y = (v: number) => top + plotH - (v / max) * plotH

  return (
    <figure className="relative">
      <figcaption className="text-sm font-medium">{title}</figcaption>
      <svg viewBox={`0 0 ${W} ${H}`} className="mt-2 w-full" role="img" aria-label={title}>
        {[0.5, 1].map((f) => (
          <line
            key={f}
            x1={left}
            x2={W}
            y1={y(max * f)}
            y2={y(max * f)}
            stroke="var(--color-navy-100)"
            strokeDasharray="2 4"
          />
        ))}
        <line x1={left} x2={W} y1={top + plotH} y2={top + plotH} stroke="var(--color-navy-100)" />
        {points.map((p, i) => {
          const x = left + i * step + (step - barW) / 2
          const h = Math.max(p.value > 0 ? 2 : 0, top + plotH - y(p.value))
          const r = Math.min(4, h / 2, barW / 2)
          const yTop = top + plotH - h
          const labelled = (i === peak || i === last) && p.value > 0
          return (
            <g
              key={p.label}
              tabIndex={0}
              role="img"
              aria-label={`${p.label}: ${unit(p.value)}`}
              onMouseEnter={() => setActive(i)}
              onMouseLeave={() => setActive(null)}
              onFocus={() => setActive(i)}
              onBlur={() => setActive(null)}
              className="outline-none"
            >
              {/* hit target wider and taller than the mark */}
              <rect x={left + i * step} y={top} width={step} height={plotH} fill="transparent" />
              {h > 0 && (
                <path
                  d={`M${x},${top + plotH} V${yTop + r} Q${x},${yTop} ${x + r},${yTop} H${x + barW - r} Q${x + barW},${yTop} ${x + barW},${yTop + r} V${top + plotH} Z`}
                  fill={color}
                  opacity={active === null || active === i ? 1 : 0.45}
                />
              )}
              {labelled && (
                <text
                  x={x + barW / 2}
                  y={yTop - 5}
                  textAnchor="middle"
                  className="fill-navy-900 text-[11px] font-medium"
                >
                  {p.value}
                </text>
              )}
              {(i === 0 || i === last || i % 4 === 0) && (
                <text x={x + barW / 2} y={H - 6} textAnchor="middle" className="fill-navy-700 text-[10px]">
                  {p.label}
                </text>
              )}
            </g>
          )
        })}
      </svg>
      {active !== null && (
        <div
          role="status"
          className="pointer-events-none absolute top-6 rounded-md border border-navy-100 bg-white px-2 py-1 text-xs shadow"
          style={{ left: `${Math.min(80, ((active + 0.5) / points.length) * 100)}%` }}
        >
          <span className="font-medium">{points[active].label}</span> · {unit(points[active].value)}
        </div>
      )}
    </figure>
  )
}

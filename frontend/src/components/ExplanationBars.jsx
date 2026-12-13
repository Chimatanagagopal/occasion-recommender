import { explanationLevel } from '../utils/explanationLevel.js'

const explanationRows = [
  ['lexical', 'Keyword match'],
  ['dense', 'Meaning match'],
  ['category_fit', 'Category fit'],
  ['title_match', 'Named for occasion'],
]

/** @param {{ explanation?: Record<string, number | string> }} props */
export function ExplanationBars({ explanation = {} }) {
  const strength = explanation.strength ?? 'weak'

  return (
    <div className="mt-4 space-y-3">
      {explanationRows.map(([key, label]) => {
        const score = Number(explanation[key])
        const normalizedScore = Number.isFinite(score)
          ? Math.min(1, Math.max(0, score))
          : 0
        const level = explanationLevel(explanation[key])
        return (
          <div
            className="grid grid-cols-[8rem_minmax(0,1fr)_3rem] items-center gap-3"
            key={key}
          >
            <span className="text-xs font-medium text-slate-700">{label}</span>
            <div
              aria-label={`${label}: ${level}`}
              className="h-2 overflow-hidden rounded-full bg-slate-100"
              role="img"
            >
              <span
                className="block h-full rounded-full bg-violet-600"
                style={{ width: `${normalizedScore * 100}%` }}
              />
            </div>
            <span className="text-right text-xs font-bold tabular-nums text-slate-800">
              {level}
            </span>
          </div>
        )
      })}
      <p className="pt-1 text-sm font-semibold capitalize text-violet-900">
        {strength} match
      </p>
    </div>
  )
}

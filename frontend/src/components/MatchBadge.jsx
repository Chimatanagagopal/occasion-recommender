/** @param {{ score: number }} props */
export function MatchBadge({ score }) {
  const percentage = Math.round(score * 100)
  const matchLevel =
    percentage >= 75 ? 'High' : percentage >= 40 ? 'Medium' : 'Low'
  const colourClasses =
    matchLevel === 'High'
      ? 'bg-emerald-100 text-emerald-950'
      : matchLevel === 'Medium'
        ? 'bg-amber-100 text-amber-950'
        : 'bg-slate-200 text-slate-900'

  return (
    <span
      aria-label={`${matchLevel} match, ${percentage}%`}
      className={`inline-flex rounded-full px-2.5 py-1 text-xs font-semibold ${colourClasses}`}
    >
      {percentage}% match · {matchLevel}
    </span>
  )
}

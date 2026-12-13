const matchStyles = {
  strong: {
    label: 'Strong match',
    className: 'bg-emerald-50 text-emerald-950 ring-emerald-200',
    icon: '✓',
  },
  good: {
    label: 'Good match',
    className: 'bg-amber-50 text-amber-950 ring-amber-200',
    icon: '✦',
  },
  weak: {
    label: 'Weak match',
    className: 'bg-slate-100 text-slate-800 ring-slate-200',
    icon: '•',
  },
}

/** @param {{ strength?: 'strong' | 'good' | 'weak' }} props */
export function MatchBadge({ strength = 'weak' }) {
  const match = matchStyles[strength] ?? matchStyles.weak

  return (
    <span
      aria-label={match.label}
      className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-1.5 text-xs font-bold shadow-sm ring-1 ring-inset ${match.className}`}
    >
      <span aria-hidden="true" className="text-sm leading-none">
        {match.icon}
      </span>
      {match.label}
    </span>
  )
}

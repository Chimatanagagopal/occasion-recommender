/** @param {{ count: number, occasion: string }} props */
export function ResultsHeader({ count, occasion }) {
  const giftLabel = count === 1 ? 'gift' : 'gifts'

  return (
    <h2 className="mb-5 text-xl font-semibold text-slate-900 sm:text-2xl">
      {count} {giftLabel} for{' '}
      <span className="text-indigo-800">{occasion}</span>
    </h2>
  )
}

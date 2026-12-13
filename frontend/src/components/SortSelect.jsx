/** @param {{ value: string, onChange: (value: string) => void }} props */
export function SortSelect({ value, onChange }) {
  return (
    <label className="flex items-center gap-2 text-sm font-semibold text-slate-700">
      <span>Sort by</span>
      <select
        className="min-h-11 rounded-xl border border-slate-300 bg-white px-3 text-sm text-slate-900 shadow-sm focus-visible:outline-none focus-visible:ring-4 focus-visible:ring-violet-200"
        onChange={(event) => onChange(event.target.value)}
        value={value}
      >
        <option value="best-match">Best match</option>
        <option value="price-low">Price: low to high</option>
        <option value="price-high">Price: high to low</option>
      </select>
    </label>
  )
}

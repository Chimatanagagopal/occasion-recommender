/** @param {{ occasion: string, suggestions: string[], onSelect: (occasion: string) => void }} props */
export function EmptyState({ occasion, suggestions, onSelect }) {
  return (
    <div className="rounded-2xl border border-slate-200 bg-white px-6 py-10 text-center shadow-sm">
      <h2 className="text-xl font-semibold text-slate-900">
        No gifts found for “{occasion}”
      </h2>
      <p className="mx-auto mt-2 max-w-lg text-sm leading-6 text-slate-700">
        Try another occasion or choose one of these popular ideas.
      </p>
      <div
        aria-label="Suggested occasions to try"
        className="mt-5 flex flex-wrap justify-center gap-2"
        role="group"
      >
        {suggestions.slice(0, 4).map((suggestion) => (
          <button
            className="rounded-full border border-indigo-300 bg-indigo-50 px-3 py-1.5 text-sm font-medium text-indigo-900 hover:bg-indigo-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-700 focus-visible:ring-offset-2"
            key={suggestion}
            onClick={() => onSelect(suggestion)}
            type="button"
          >
            {suggestion}
          </button>
        ))}
      </div>
    </div>
  )
}

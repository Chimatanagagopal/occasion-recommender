/** @param {{ occasion: string, suggestions: string[], onSelect: (occasion: string) => void }} props */
export function EmptyState({ occasion, suggestions, onSelect }) {
  return (
    <div className="rounded-2xl border border-violet-100 bg-white px-6 py-10 text-center shadow-soft">
      <span aria-hidden="true" className="text-4xl">🎁</span>
      <h2 className="mt-3 text-xl font-bold text-slate-950">
        No gifts found for “{occasion}”
      </h2>
      <p className="mx-auto mt-2 max-w-lg text-sm leading-6 text-slate-600">
        Try another occasion or choose one of these popular ideas.
      </p>
      <div
        aria-label="Suggested occasions to try"
        className="mt-5 flex flex-wrap justify-center gap-2"
        role="group"
      >
        {suggestions.slice(0, 4).map((suggestion) => (
          <button
            className="rounded-full border border-violet-200 bg-violet-50 px-3 py-1.5 text-sm font-semibold text-violet-900 transition-colors duration-200 hover:bg-violet-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-violet-700 focus-visible:ring-offset-2 motion-reduce:transition-none"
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

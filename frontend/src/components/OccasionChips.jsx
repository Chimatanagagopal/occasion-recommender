/** @param {{ occasions: string[], activeOccasion: string | null, onSelect: (occasion: string) => void, isLoading?: boolean }} props */
export function OccasionChips({
  occasions,
  activeOccasion,
  onSelect,
  isLoading = false,
}) {
  return (
    <div aria-label="Suggested occasions" className="mt-5" role="group">
      <p className="mb-2 text-sm font-medium text-slate-700">
        Popular occasions
      </p>
      {isLoading ? (
        <p className="text-sm text-slate-600">Loading suggestions...</p>
      ) : (
        <div className="flex flex-wrap gap-2">
          {occasions.map((occasion) => {
            const isActive = activeOccasion === occasion
            return (
              <button
                aria-pressed={isActive}
                className={`rounded-full border px-3 py-1.5 text-sm font-medium focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-700 focus-visible:ring-offset-2 ${
                  isActive
                    ? 'border-indigo-700 bg-indigo-700 text-white'
                    : 'border-slate-300 bg-white text-slate-800 hover:border-indigo-700 hover:text-indigo-800'
                }`}
                key={occasion}
                onClick={() => onSelect(occasion)}
                type="button"
              >
                {occasion}
              </button>
            )
          })}
        </div>
      )}
    </div>
  )
}

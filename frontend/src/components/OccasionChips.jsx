const occasionEmojis = {
  Birthday: '🎂',
  Wedding: '💍',
  Anniversary: '💞',
  Diwali: '🪔',
  Holi: '🎨',
  Christmas: '🎄',
  "Valentine's Day": '❤️',
  'Baby Shower': '👶',
  Housewarming: '🏠',
  Engagement: '💎',
  "Mother's Day": '💐',
  'Raksha Bandhan': '🎀',
  'Office Party': '💼',
  Farewell: '👋',
}

/** @param {{ occasions: string[], activeOccasion: string | null, onSelect: (occasion: string) => void, isLoading?: boolean }} props */
export function OccasionChips({
  occasions,
  activeOccasion,
  onSelect,
  isLoading = false,
}) {
  return (
    <div aria-label="Suggested occasions" className="mt-7" role="group">
      <p className="mb-3 text-xs font-bold uppercase tracking-[0.16em] text-slate-600">
        Find a gift for
      </p>
      {isLoading ? (
        <p className="text-sm text-slate-600" role="status">
          Loading occasion ideas…
        </p>
      ) : (
        <div className="-mx-5 overflow-x-auto px-5 pb-2 sm:-mx-8 sm:px-8 lg:mx-0 lg:overflow-visible lg:px-0">
          <div className="flex w-max gap-3 lg:grid lg:w-auto lg:grid-cols-7">
            {occasions.map((occasion) => {
              const isActive = activeOccasion === occasion
              return (
                <button
                  aria-pressed={isActive}
                  className={`group flex min-w-24 flex-col items-center gap-2 rounded-2xl border px-3 py-3 text-center shadow-sm transition duration-200 hover:-translate-y-0.5 hover:shadow-card focus-visible:outline-none focus-visible:ring-4 focus-visible:ring-violet-300 motion-reduce:transition-none motion-reduce:hover:translate-y-0 lg:min-w-0 ${
                    isActive
                      ? 'border-violet-600 bg-violet-700 text-white shadow-soft'
                      : 'border-white/90 bg-white/80 text-slate-800 hover:border-violet-200 hover:bg-white'
                  }`}
                  key={occasion}
                  onClick={() => onSelect(occasion)}
                  type="button"
                >
                  <span aria-hidden="true" className="text-2xl leading-none">
                    {occasionEmojis[occasion] ?? '🎁'}
                  </span>
                  <span className="max-w-28 text-xs font-semibold leading-tight">
                    {occasion}
                  </span>
                </button>
              )
            })}
          </div>
        </div>
      )}
    </div>
  )
}

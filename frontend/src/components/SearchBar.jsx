/** @param {{ value: string, onChange: (value: string) => void, onSubmit: () => void, onClear: () => void }} props */
export function SearchBar({ value, onChange, onSubmit, onClear }) {
  function handleSubmit(event) {
    event.preventDefault()
    onSubmit()
  }

  return (
    <form
      className="mt-7 flex flex-col gap-3 sm:flex-row sm:items-end"
      role="search"
      onSubmit={handleSubmit}
    >
      <div className="min-w-0 flex-1">
        <label
          className="mb-2 block text-sm font-bold text-slate-800"
          htmlFor="occasion"
        >
          What&apos;s the occasion?
        </label>
        <div className="relative">
          <svg
            aria-hidden="true"
            className="pointer-events-none absolute left-4 top-1/2 size-5 -translate-y-1/2 text-violet-500"
            fill="none"
            viewBox="0 0 24 24"
          >
            <circle
              cx="10.8"
              cy="10.8"
              r="6.8"
              stroke="currentColor"
              strokeWidth="1.8"
            />
            <path
              d="m16 16 4 4"
              stroke="currentColor"
              strokeLinecap="round"
              strokeWidth="1.8"
            />
          </svg>
          <input
            autoComplete="off"
            className="min-h-14 w-full rounded-2xl border border-violet-200 bg-white py-3 pl-12 pr-12 text-base text-slate-950 shadow-card outline-none placeholder:text-slate-400 transition-shadow duration-200 focus-visible:border-violet-500 focus-visible:ring-4 focus-visible:ring-violet-200 motion-reduce:transition-none"
            id="occasion"
            maxLength={100}
            name="occasion"
            onChange={(event) => onChange(event.currentTarget.value)}
            placeholder="Try Birthday, Wedding or Diwali"
            type="text"
            value={value}
          />
          {value.length > 0 && (
            <button
              aria-label="Clear occasion"
              className="absolute right-2 top-1/2 grid size-10 -translate-y-1/2 place-items-center rounded-xl text-xl text-slate-500 transition-colors duration-200 hover:bg-violet-50 hover:text-violet-800 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-violet-600 focus-visible:ring-offset-2 motion-reduce:transition-none"
              onClick={onClear}
              type="button"
            >
              <span aria-hidden="true">×</span>
            </button>
          )}
        </div>
      </div>
      <button
        className="min-h-14 rounded-2xl bg-violet-700 px-7 py-3 font-bold text-white shadow-soft transition duration-200 hover:-translate-y-0.5 hover:bg-violet-800 hover:shadow-lift focus-visible:outline-none focus-visible:ring-4 focus-visible:ring-violet-300 focus-visible:ring-offset-2 motion-reduce:transition-none motion-reduce:hover:translate-y-0"
        type="submit"
      >
        Search gifts
      </button>
    </form>
  )
}

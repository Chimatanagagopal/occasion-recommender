/** @param {{ value: string, onChange: (value: string) => void, onSubmit: () => void, onClear: () => void }} props */
export function SearchBar({ value, onChange, onSubmit, onClear }) {
  function handleSubmit(event) {
    event.preventDefault()
    onSubmit()
  }

  return (
    <form
      className="flex flex-col gap-3 sm:flex-row"
      role="search"
      onSubmit={handleSubmit}
    >
      <div className="relative min-w-0 flex-1">
        <label
          className="mb-2 block text-sm font-semibold text-slate-800"
          htmlFor="occasion"
        >
          What's the occasion?
        </label>
        <input
          autoComplete="off"
          className="w-full rounded-xl border border-slate-300 bg-white px-4 py-3 pr-12 text-slate-900 shadow-sm outline-none placeholder:text-slate-500 focus-visible:border-indigo-700 focus-visible:ring-2 focus-visible:ring-indigo-700 focus-visible:ring-offset-2"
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
            className="absolute right-3 top-[2.65rem] grid size-8 place-items-center rounded-full text-xl text-slate-600 hover:bg-slate-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-700 focus-visible:ring-offset-2"
            onClick={onClear}
            type="button"
          >
            <span aria-hidden="true">×</span>
          </button>
        )}
      </div>
      <button
        className="min-h-12 self-end rounded-xl bg-indigo-700 px-6 py-3 font-semibold text-white shadow-sm transition-colors hover:bg-indigo-800 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-700 focus-visible:ring-offset-2 motion-reduce:transition-none"
        type="submit"
      >
        Search
      </button>
    </form>
  )
}

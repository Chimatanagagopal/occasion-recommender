/** @param {{ filters: object, categories: Array<{ name: string, count: number }>, priceRange: { min: number | null, max: number | null }, onChange: (filters: object) => void, onClear: () => void, activeCount: number }} props */
export function FilterSidebar({
  filters,
  categories,
  priceRange,
  onChange,
  onClear,
  activeCount,
}) {
  return (
    <aside className="hidden lg:block">
      <div className="sticky top-24 rounded-2xl border border-slate-200 bg-white p-5 shadow-card">
        <div className="mb-4 flex items-center justify-between">
          <h3 className="text-base font-bold text-slate-950">Filters</h3>
          <span className="text-xs text-slate-500">{activeCount} active</span>
        </div>
        <FilterControls
          activeCount={activeCount}
          categories={categories}
          filters={filters}
          idPrefix="desktop"
          onChange={onChange}
          onClear={onClear}
          priceRange={priceRange}
        />
      </div>
    </aside>
  )
}

/** @param {{ filters: object, categories: Array<{ name: string, count: number }>, priceRange: { min: number | null, max: number | null }, onChange: (filters: object) => void, onClear: () => void, activeCount: number, idPrefix: string }} props */
export function FilterControls({
  filters,
  categories,
  priceRange,
  onChange,
  onClear,
  activeCount,
  idPrefix,
}) {
  const setField = (field, value) => onChange({ ...filters, [field]: value })

  const toggleCategory = (category) => {
    const selected = new Set(filters.categories)
    if (selected.has(category)) {
      selected.delete(category)
    } else {
      selected.add(category)
    }
    setField('categories', [...selected])
  }

  return (
    <div className="space-y-5">
      <fieldset>
        <legend className="mb-2 text-sm font-semibold text-slate-800">
          Match quality
        </legend>
        <div className="space-y-2">
          {[
            ['all', 'All'],
            ['good', 'Good and above'],
            ['strong', 'Strong only'],
          ].map(([value, label]) => (
            <label
              className="flex items-center gap-2 text-sm text-slate-700"
              key={value}
            >
              <input
                checked={filters.quality === value}
                className="size-4 accent-violet-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-violet-500"
                name={`${idPrefix}-quality`}
                onChange={() => setField('quality', value)}
                type="radio"
                value={value}
              />
              {label}
            </label>
          ))}
        </div>
      </fieldset>

      <fieldset>
        <legend className="mb-2 text-sm font-semibold text-slate-800">
          Category
        </legend>
        <div className="max-h-52 space-y-2 overflow-y-auto pr-1">
          {categories.map(({ name, count }, index) => {
            const inputId = `${idPrefix}-category-${index}`
            return (
              <label
                className="flex items-center justify-between gap-2 text-sm text-slate-700"
                key={name}
              >
                <span className="flex min-w-0 items-center gap-2">
                  <input
                    checked={filters.categories.includes(name)}
                    className="size-4 shrink-0 accent-violet-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-violet-500"
                    id={inputId}
                    onChange={() => toggleCategory(name)}
                    type="checkbox"
                  />
                  <span className="truncate">{name}</span>
                </span>
                <span
                  aria-label={`${count} ${count === 1 ? 'gift' : 'gifts'}`}
                  className="text-xs tabular-nums text-slate-500"
                >
                  {count}
                </span>
              </label>
            )
          })}
        </div>
      </fieldset>

      <fieldset>
        <legend className="mb-2 text-sm font-semibold text-slate-800">
          Price (INR)
        </legend>
        <div className="grid grid-cols-2 gap-2">
          <label className="sr-only" htmlFor={`${idPrefix}-min-price`}>
            Minimum price in INR
          </label>
          <input
            className="min-w-0 rounded-lg border border-slate-300 px-2.5 py-2 text-sm focus-visible:outline-none focus-visible:ring-4 focus-visible:ring-violet-200"
            id={`${idPrefix}-min-price`}
            min="0"
            onChange={(event) => setField('minPrice', event.target.value)}
            placeholder={
              priceRange.min === null ? 'Min' : String(priceRange.min)
            }
            type="number"
            value={filters.minPrice}
          />
          <label className="sr-only" htmlFor={`${idPrefix}-max-price`}>
            Maximum price in INR
          </label>
          <input
            className="min-w-0 rounded-lg border border-slate-300 px-2.5 py-2 text-sm focus-visible:outline-none focus-visible:ring-4 focus-visible:ring-violet-200"
            id={`${idPrefix}-max-price`}
            min="0"
            onChange={(event) => setField('maxPrice', event.target.value)}
            placeholder={
              priceRange.max === null ? 'Max' : String(priceRange.max)
            }
            type="number"
            value={filters.maxPrice}
          />
        </div>
      </fieldset>

      <div className="space-y-3">
        <label className="flex items-center gap-2 text-sm text-slate-700">
          <input
            checked={filters.inStockOnly}
            className="size-4 accent-violet-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-violet-500"
            onChange={(event) => setField('inStockOnly', event.target.checked)}
            type="checkbox"
          />
          In stock only
        </label>
        <label className="flex items-center gap-2 text-sm text-slate-700">
          <input
            checked={filters.savedOnly}
            className="size-4 accent-violet-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-violet-500"
            onChange={(event) => setField('savedOnly', event.target.checked)}
            type="checkbox"
          />
          Saved only
        </label>
      </div>

      <button
        className="w-full rounded-xl border border-violet-200 px-3 py-2.5 text-sm font-semibold text-violet-900 transition-colors hover:bg-violet-50 focus-visible:outline-none focus-visible:ring-4 focus-visible:ring-violet-200 disabled:cursor-not-allowed disabled:opacity-50 motion-reduce:transition-none"
        disabled={activeCount === 0}
        onClick={onClear}
        type="button"
      >
        Clear all
      </button>
    </div>
  )
}

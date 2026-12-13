import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { getOccasions } from './api/client.js'
import { EmptyState } from './components/EmptyState.jsx'
import { ErrorState } from './components/ErrorState.jsx'
import { FilterDrawer } from './components/FilterDrawer.jsx'
import { FilterSidebar } from './components/FilterSidebar.jsx'
import { HowItWorksDialog } from './components/HowItWorksDialog.jsx'
import { IdleState } from './components/IdleState.jsx'
import { OccasionChips } from './components/OccasionChips.jsx'
import { ProductGrid } from './components/ProductGrid.jsx'
import { SearchBar } from './components/SearchBar.jsx'
import { SortSelect } from './components/SortSelect.jsx'
import { UnderstoodBanner } from './components/UnderstoodBanner.jsx'
import { useFavourites } from './hooks/useFavourites.js'
import { useRecommendations } from './hooks/useRecommendations.js'
import {
  filterResults,
  getPriceRange,
  sortResults,
} from './utils/filterResults.js'

const SEARCH_DEBOUNCE_MS = 400
const SORT_BEST_MATCH = 'best-match'

function createDefaultFilters() {
  return {
    quality: 'all',
    categories: [],
    minPrice: '',
    maxPrice: '',
    inStockOnly: false,
    savedOnly: false,
  }
}

function countActiveFilters(filters) {
  return (
    Number(filters.quality !== 'all') +
    Number(filters.categories.length > 0) +
    Number(filters.minPrice !== '' || filters.maxPrice !== '') +
    Number(filters.inStockOnly) +
    Number(filters.savedOnly)
  )
}

function App() {
  const [draft, setDraft] = useState('')
  const [committed, setCommitted] = useState('')
  const [immediateOccasion, setImmediateOccasion] = useState(null)
  const [activeOccasion, setActiveOccasion] = useState(null)
  const [occasions, setOccasions] = useState([])
  const [occasionsLoading, setOccasionsLoading] = useState(true)
  const [occasionsError, setOccasionsError] = useState(false)
  const [filters, setFilters] = useState(createDefaultFilters)
  const [sortOrder, setSortOrder] = useState(SORT_BEST_MATCH)
  const [filterDrawerOpen, setFilterDrawerOpen] = useState(false)
  const [howItWorksOpen, setHowItWorksOpen] = useState(false)
  const { savedIds, toggleSaved } = useFavourites()
  const searchTimerRef = useRef(null)
  const resultsRef = useRef(null)
  const filterButtonRef = useRef(null)
  const howItWorksButtonRef = useRef(null)
  const lastCommittedRef = useRef(committed)
  const recommendations = useRecommendations(draft, {
    immediate: immediateOccasion !== null && immediateOccasion === draft.trim(),
    delay: SEARCH_DEBOUNCE_MS,
  })

  useEffect(() => {
    let isMounted = true

    getOccasions()
      .then((response) => {
        if (isMounted) {
          setOccasions(response.occasions)
          setOccasionsLoading(false)
        }
      })
      .catch(() => {
        if (isMounted) {
          setOccasionsError(true)
          setOccasionsLoading(false)
        }
      })

    return () => {
      isMounted = false
    }
  }, [])

  useEffect(
    () => () => {
      if (searchTimerRef.current !== null) {
        clearTimeout(searchTimerRef.current)
      }
    },
    [],
  )

  useEffect(() => {
    if (lastCommittedRef.current !== committed) {
      lastCommittedRef.current = committed
      setFilters(createDefaultFilters())
      setFilterDrawerOpen(false)
    }
  }, [committed])

  const closeFilterDrawer = useCallback(() => setFilterDrawerOpen(false), [])
  const closeHowItWorks = useCallback(() => setHowItWorksOpen(false), [])
  const clearFilters = useCallback(() => setFilters(createDefaultFilters()), [])

  const categories = useMemo(() => {
    const counts = new Map()
    for (const result of recommendations.results) {
      const category = result.product.vendor_category_desc || 'General'
      counts.set(category, (counts.get(category) ?? 0) + 1)
    }
    return [...counts.entries()]
      .map(([name, count]) => ({ name, count }))
      .sort((left, right) => left.name.localeCompare(right.name))
  }, [recommendations.results])
  const priceRange = useMemo(
    () => getPriceRange(recommendations.results),
    [recommendations.results],
  )
  const visibleResults = useMemo(
    () =>
      sortResults(
        filterResults(recommendations.results, filters, savedIds),
        sortOrder,
      ),
    [recommendations.results, filters, savedIds, sortOrder],
  )
  const activeFilterCount = countActiveFilters(filters)

  function scheduleCommit(value) {
    if (searchTimerRef.current !== null) {
      clearTimeout(searchTimerRef.current)
    }
    searchTimerRef.current = setTimeout(() => {
      setCommitted(value.trim())
      searchTimerRef.current = null
    }, SEARCH_DEBOUNCE_MS)
  }

  function handleDraftChange(value) {
    setDraft(value)
    setImmediateOccasion(null)
    setActiveOccasion(null)
    scheduleCommit(value)
  }

  function scrollToResultsOnSmallScreen() {
    if (!window.matchMedia('(max-width: 639px)').matches) {
      return
    }
    const behavior = window.matchMedia('(prefers-reduced-motion: reduce)')
      .matches
      ? 'auto'
      : 'smooth'
    window.requestAnimationFrame(() => {
      resultsRef.current?.scrollIntoView({ behavior, block: 'start' })
    })
  }

  function submitSearch(value = draft, selectedOccasion = null) {
    const normalized = value.trim()
    const isRepeatedImmediateSearch =
      normalized === committed.trim() &&
      normalized === draft.trim() &&
      immediateOccasion === normalized

    if (searchTimerRef.current !== null) {
      clearTimeout(searchTimerRef.current)
      searchTimerRef.current = null
    }

    setDraft(normalized)
    setCommitted(normalized)
    setImmediateOccasion(normalized)
    setFilters(createDefaultFilters())
    setFilterDrawerOpen(false)
    setActiveOccasion(
      selectedOccasion ??
        (activeOccasion === normalized ? activeOccasion : null),
    )

    if (isRepeatedImmediateSearch) {
      recommendations.refetch()
    }
    scrollToResultsOnSmallScreen()
  }

  const draftMatchesCommitted = draft.trim() === committed.trim()
  const visibleStatus = draftMatchesCommitted ? recommendations.status : 'idle'
  const liveMessage =
    visibleStatus === 'loading'
      ? `Searching gifts for ${committed}.`
      : visibleStatus === 'success'
        ? visibleResults.length === 0
          ? `No gifts match these filters. Showing 0 of ${recommendations.results.length} gifts for ${committed}.`
          : `Showing ${visibleResults.length} of ${recommendations.results.length} gifts for ${committed}.`
        : visibleStatus === 'empty'
          ? `No gifts found for ${committed}.`
          : visibleStatus === 'error'
            ? recommendations.error?.message
            : ''

  return (
    <div className="flex min-h-screen flex-col bg-page text-slate-900">
      <a
        className="fixed left-4 top-4 z-[100] -translate-y-24 rounded-xl bg-violet-800 px-4 py-3 text-sm font-bold text-white shadow-soft transition-transform focus:translate-y-0 focus-visible:outline-none focus-visible:ring-4 focus-visible:ring-violet-300 motion-reduce:transition-none"
        href="#recommendations"
      >
        Skip to results
      </a>
      <header className="sticky top-0 z-30 border-b border-violet-100/80 bg-white/90 shadow-sm backdrop-blur-md">
        <div className="mx-auto flex h-16 max-w-7xl items-center justify-between px-4 sm:px-8">
          <a
            aria-label="GiftWise home"
            className="inline-flex items-center gap-2.5 rounded-xl text-violet-950 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-violet-600 focus-visible:ring-offset-2"
            href="#top"
          >
            <span className="grid size-9 place-items-center rounded-xl bg-violet-100 text-violet-700">
              <svg
                aria-hidden="true"
                className="size-5"
                fill="none"
                viewBox="0 0 24 24"
              >
                <path
                  d="M20 12v9H4v-9m18-5H2v5h20V7Zm-10 14V7m0 0H7.5a2.5 2.5 0 1 1 2.5-2.5C10 6 12 7 12 7Zm0 0h4.5A2.5 2.5 0 1 0 14 4.5C14 6 12 7 12 7Z"
                  stroke="currentColor"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  strokeWidth="1.7"
                />
              </svg>
            </span>
            <span className="text-lg font-extrabold tracking-tight">
              GiftWise
            </span>
          </a>
          <div className="flex items-center gap-2">
            <button
              aria-expanded={howItWorksOpen}
              aria-haspopup="dialog"
              className="min-h-10 rounded-xl px-2 text-xs font-bold text-violet-800 hover:bg-violet-50 focus-visible:outline-none focus-visible:ring-4 focus-visible:ring-violet-200 sm:px-3 sm:text-sm"
              onClick={() => setHowItWorksOpen(true)}
              ref={howItWorksButtonRef}
              type="button"
            >
              How it works
            </button>
            <button
              aria-label={`Show saved gifts (${savedIds.size})`}
              aria-pressed={filters.savedOnly}
              className={`relative grid size-10 place-items-center rounded-xl border focus-visible:outline-none focus-visible:ring-4 focus-visible:ring-violet-300 ${
                filters.savedOnly
                  ? 'border-violet-300 bg-violet-100 text-violet-800'
                  : 'border-slate-200 bg-white text-rose-600 hover:bg-rose-50'
              }`}
              onClick={() =>
                setFilters((current) => ({
                  ...current,
                  savedOnly: !current.savedOnly,
                }))
              }
              type="button"
            >
              <svg
                aria-hidden="true"
                className="size-5"
                fill={savedIds.size > 0 ? 'currentColor' : 'none'}
                viewBox="0 0 24 24"
              >
                <path
                  d="M20.8 4.6a5.5 5.5 0 0 0-7.8 0L12 5.7l-1.1-1.1a5.5 5.5 0 0 0-7.8 7.8l1.1 1.1L12 21l7.8-7.5 1.1-1.1a5.5 5.5 0 0 0-.1-7.8Z"
                  stroke="currentColor"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  strokeWidth="1.8"
                />
              </svg>
              <span className="absolute -right-1 -top-1 min-w-5 rounded-full bg-violet-700 px-1 text-[10px] font-bold leading-5 text-white">
                {savedIds.size}
              </span>
            </button>
            <div className="hidden items-center gap-2 sm:flex">
              <span className="rounded-full border border-violet-100 bg-violet-50 px-3 py-1 text-xs font-semibold text-violet-800">
                Hybrid AI ranking
              </span>
              <span className="rounded-full border border-indigo-100 bg-indigo-50 px-3 py-1 text-xs font-semibold text-indigo-800">
                Vector search
              </span>
            </div>
          </div>
        </div>
      </header>

      <main
        className="mx-auto w-full max-w-7xl flex-1 px-4 pb-12 pt-6 sm:px-8 sm:pt-10"
        id="top"
      >
        <section
          aria-labelledby="page-title"
          className="relative isolate overflow-hidden rounded-[2rem] border border-violet-100 bg-gradient-to-br from-violet-100 via-violet-50 to-indigo-50 p-5 shadow-soft sm:p-8 lg:p-12"
        >
          <div
            aria-hidden="true"
            className="pointer-events-none absolute -right-20 -top-28 -z-10 size-80 rounded-full bg-white/50 blur-3xl"
          />
          <div className="mx-auto max-w-4xl">
            <p className="mb-3 text-xs font-bold uppercase tracking-[0.2em] text-violet-800 sm:text-sm">
              Thoughtful gifting, made easy
            </p>
            <h1
              className="max-w-3xl text-3xl font-extrabold leading-tight tracking-tight text-slate-950 sm:text-4xl lg:text-5xl"
              id="page-title"
            >
              Find the perfect gift for every occasion
            </h1>
            <p className="mt-3 max-w-2xl text-sm leading-6 text-slate-700 sm:text-base">
              Tell us what you’re celebrating and discover a little something
              they’ll love.
            </p>
            <SearchBar
              onChange={handleDraftChange}
              onClear={() => handleDraftChange('')}
              onSubmit={() => submitSearch()}
              value={draft}
            />
            <OccasionChips
              activeOccasion={activeOccasion}
              isLoading={occasionsLoading}
              occasions={occasions}
              onSelect={(occasion) => submitSearch(occasion, occasion)}
            />
            {occasionsError && (
              <p className="mt-2 text-sm text-rose-800" role="status">
                Suggested occasions are temporarily unavailable.
              </p>
            )}
          </div>
        </section>

        <section
          aria-label="Product recommendations"
          className="mt-10 scroll-mt-8"
          id="recommendations"
          ref={resultsRef}
          tabIndex={-1}
        >
          <p aria-atomic="true" className="sr-only" role="status">
            {liveMessage}
          </p>
          {visibleStatus === 'success' && (
            <>
              <UnderstoodBanner
                count={recommendations.total}
                understood={recommendations.understood}
                query={committed}
              />
              <div className="mb-5 flex flex-wrap items-end justify-between gap-3">
                <h2 className="text-xl font-bold text-slate-950 sm:text-2xl">
                  Showing {visibleResults.length} of{' '}
                  {recommendations.results.length} gifts
                </h2>
                <div className="flex w-full items-center justify-between gap-3 sm:w-auto sm:justify-end">
                  <button
                    aria-expanded={filterDrawerOpen}
                    aria-haspopup="dialog"
                    className="relative min-h-11 rounded-xl border border-slate-300 bg-white px-4 text-sm font-semibold text-slate-800 shadow-sm focus-visible:outline-none focus-visible:ring-4 focus-visible:ring-violet-200 lg:hidden"
                    onClick={() => setFilterDrawerOpen(true)}
                    ref={filterButtonRef}
                    type="button"
                  >
                    Filters
                    {activeFilterCount > 0 && (
                      <span className="ml-2 inline-grid size-5 place-items-center rounded-full bg-violet-700 text-[10px] font-bold text-white">
                        {activeFilterCount}
                      </span>
                    )}
                  </button>
                  <SortSelect onChange={setSortOrder} value={sortOrder} />
                </div>
              </div>
              <FilterDrawer
                activeCount={activeFilterCount}
                categories={categories}
                filters={filters}
                onChange={setFilters}
                onClear={clearFilters}
                onClose={closeFilterDrawer}
                open={filterDrawerOpen}
                priceRange={priceRange}
                returnFocusRef={filterButtonRef}
              />
              <div className="grid items-start gap-6 lg:grid-cols-[17rem_minmax(0,1fr)]">
                <FilterSidebar
                  activeCount={activeFilterCount}
                  categories={categories}
                  filters={filters}
                  onChange={setFilters}
                  onClear={clearFilters}
                  priceRange={priceRange}
                />
                <div className="min-w-0">
                  {visibleResults.length === 0 ? (
                    <div className="rounded-2xl border border-violet-100 bg-white px-6 py-10 text-center shadow-card">
                      <span aria-hidden="true" className="text-4xl">
                        🧭
                      </span>
                      <h3 className="mt-3 text-xl font-bold text-slate-950">
                        No gifts match these filters
                      </h3>
                      <p className="mt-2 text-sm text-slate-600">
                        Try broadening your choices to see more recommendations.
                      </p>
                      <button
                        className="mt-5 min-h-11 rounded-xl bg-violet-700 px-5 py-2.5 text-sm font-bold text-white hover:bg-violet-800 focus-visible:outline-none focus-visible:ring-4 focus-visible:ring-violet-300"
                        onClick={clearFilters}
                        type="button"
                      >
                        Clear filters
                      </button>
                    </div>
                  ) : (
                    <ProductGrid
                      isLoading={false}
                      onToggleSaved={toggleSaved}
                      results={visibleResults}
                      savedIds={savedIds}
                    />
                  )}
                </div>
              </div>
            </>
          )}
          {visibleStatus === 'loading' && (
            <ProductGrid isLoading results={[]} />
          )}
          {visibleStatus === 'empty' && (
            <EmptyState
              occasion={committed}
              onSelect={(occasion) => submitSearch(occasion, occasion)}
              suggestions={occasions}
            />
          )}
          {visibleStatus === 'error' && (
            <ErrorState
              error={recommendations.error}
              onRetry={recommendations.refetch}
            />
          )}
          {visibleStatus === 'idle' && <IdleState />}
        </section>
      </main>

      <footer className="border-t border-violet-100 bg-white">
        <div className="mx-auto grid max-w-7xl gap-6 px-4 py-6 sm:px-8 lg:grid-cols-[minmax(0,1fr)_auto] lg:items-center">
          <div>
            <p className="text-sm font-bold text-slate-900">
              Thoughtful gifts for life’s meaningful moments.
            </p>
            <p className="mt-1 text-xs leading-5 text-slate-600 sm:text-sm">
              Ranking combines keyword search, semantic meaning and occasion
              category fit.
            </p>
          </div>
          <div>
            <p className="mb-2 text-xs font-bold uppercase tracking-wider text-slate-600">
              Built with
            </p>
            <ul className="flex flex-wrap gap-2" aria-label="Technology stack">
              {[
                'React',
                'Tailwind',
                'FastAPI',
                'sentence-transformers',
                'FAISS',
                'Pinecone',
              ].map((technology) => (
                <li
                  className="rounded-full border border-slate-200 bg-slate-50 px-2.5 py-1 text-xs font-semibold text-slate-700"
                  key={technology}
                >
                  {technology}
                </li>
              ))}
            </ul>
          </div>
        </div>
      </footer>
      {howItWorksOpen && (
        <HowItWorksDialog
          onClose={closeHowItWorks}
          returnFocusRef={howItWorksButtonRef}
        />
      )}
    </div>
  )
}

export default App

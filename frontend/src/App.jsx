import { useEffect, useRef, useState } from 'react'
import { getHealth, getOccasions } from './api/client.js'
import { EmptyState } from './components/EmptyState.jsx'
import { ErrorState } from './components/ErrorState.jsx'
import { IdleState } from './components/IdleState.jsx'
import { OccasionChips } from './components/OccasionChips.jsx'
import { ProductGrid } from './components/ProductGrid.jsx'
import { ResultsHeader } from './components/ResultsHeader.jsx'
import { SearchBar } from './components/SearchBar.jsx'
import { useRecommendations } from './hooks/useRecommendations.js'

const SEARCH_DEBOUNCE_MS = 400

function App() {
  const [draft, setDraft] = useState('')
  const [committed, setCommitted] = useState('')
  const [immediateOccasion, setImmediateOccasion] = useState(null)
  const [activeOccasion, setActiveOccasion] = useState(null)
  const [occasions, setOccasions] = useState([])
  const [occasionsLoading, setOccasionsLoading] = useState(true)
  const [occasionsError, setOccasionsError] = useState(false)
  const [apiStatus, setApiStatus] = useState({ status: 'checking', size: null })
  const searchTimerRef = useRef(null)
  const resultsRef = useRef(null)
  const recommendations = useRecommendations(draft, {
    immediate: immediateOccasion !== null && immediateOccasion === draft.trim(),
    delay: SEARCH_DEBOUNCE_MS,
  })

  useEffect(() => {
    let isMounted = true

    getHealth()
      .then((health) => {
        if (isMounted) {
          setApiStatus({ status: 'connected', size: health.catalog_size })
        }
      })
      .catch(() => {
        if (isMounted) {
          setApiStatus({ status: 'unreachable', size: null })
        }
      })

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
        ? `${recommendations.total} ${
            recommendations.total === 1 ? 'gift' : 'gifts'
          } found for ${committed}.`
        : visibleStatus === 'empty'
          ? `No gifts found for ${committed}.`
          : visibleStatus === 'error'
            ? recommendations.error?.message
            : ''

  return (
    <div className="flex min-h-screen flex-col bg-stone-50 text-slate-900">
      <header className="border-b border-slate-200 bg-white">
        <div className="mx-auto flex max-w-7xl flex-col gap-3 px-5 py-5 sm:flex-row sm:items-center sm:justify-between sm:px-8">
          <div>
            <p className="text-lg font-bold tracking-tight text-indigo-900 sm:text-xl">
              Occasion-Based Product Recommendation System
            </p>
            <p className="mt-1 text-sm text-slate-700">
              Thoughtful finds for every moment worth celebrating.
            </p>
          </div>
          <p
            aria-label="Backend API status"
            className="text-sm font-medium text-slate-700"
          >
            {apiStatus.status === 'checking' && 'Connecting to the API...'}
            {apiStatus.status === 'connected' &&
              `API connected (${apiStatus.size} products)`}
            {apiStatus.status === 'unreachable' && 'API unreachable'}
          </p>
        </div>
      </header>

      <main className="mx-auto w-full max-w-7xl flex-1 px-5 py-8 sm:px-8 sm:py-12">
        <section
          aria-labelledby="page-title"
          className="rounded-3xl bg-indigo-50/70 p-5 sm:p-8 lg:p-10"
        >
          <div className="max-w-3xl">
            <p className="mb-2 text-sm font-bold uppercase tracking-[0.16em] text-indigo-800">
              Find something meaningful
            </p>
            <h1
              className="mb-6 text-3xl font-semibold tracking-tight text-slate-950 sm:text-4xl"
              id="page-title"
            >
              A gift for every occasion
            </h1>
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
          ref={resultsRef}
        >
          <p aria-atomic="true" className="sr-only" role="status">
            {liveMessage}
          </p>
          {visibleStatus === 'success' && (
            <>
              <ResultsHeader
                count={recommendations.total}
                occasion={committed}
              />
              <ProductGrid
                isLoading={false}
                results={recommendations.results}
              />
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

      <footer className="border-t border-slate-200 bg-white">
        <div className="mx-auto flex max-w-7xl flex-col gap-1 px-5 py-5 text-sm text-slate-600 sm:flex-row sm:items-center sm:justify-between sm:px-8">
          <p>Made for the moments that matter.</p>
          <p>Occasion-Based Product Recommendation System</p>
        </div>
      </footer>
    </div>
  )
}

export default App

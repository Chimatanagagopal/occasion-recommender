import { useCallback, useState } from 'react'
import { ErrorBoundary } from './ErrorBoundary.jsx'
import { ProductCard } from './ProductCard.jsx'
import { QuickViewDialog } from './QuickViewDialog.jsx'
import { SkeletonCard } from './SkeletonCard.jsx'
import { getProductId } from '../utils/filterResults.js'

/** @param {{ results: Array<{ product: object, score: number, reasons: string[], explanation?: object }>, isLoading: boolean, savedIds: Set<string>, onToggleSaved: (id: string) => void }} props */
export function ProductGrid({ results, isLoading, savedIds, onToggleSaved }) {
  const [selectedResult, setSelectedResult] = useState(null)
  const [returnFocusElement, setReturnFocusElement] = useState(null)

  const openQuickView = useCallback((result, element) => {
    setReturnFocusElement(element)
    setSelectedResult(result)
  }, [])
  const closeQuickView = useCallback(() => setSelectedResult(null), [])

  if (isLoading) {
    return (
      <div
        aria-busy="true"
        aria-label="Loading recommendations"
        className="grid grid-cols-1 gap-5 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4"
        role="group"
      >
        {Array.from({ length: 8 }, (_, index) => (
          <SkeletonCard key={index} />
        ))}
      </div>
    )
  }

  return (
    <ErrorBoundary>
      <>
        <div
          aria-label="Recommended gifts"
          className="results-grid grid grid-cols-1 gap-5 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4"
          role="list"
        >
          {results.map((result, index) => {
            const productId = getProductId(result)
            return (
              <div
                key={productId ?? `${result.product.title}-${index}`}
                role="listitem"
              >
                <ProductCard
                  explanation={result.explanation}
                  isSaved={productId !== null && savedIds.has(productId)}
                  onOpen={(element) => openQuickView(result, element)}
                  onToggleSaved={() => onToggleSaved(productId)}
                  product={result.product}
                  reasons={result.reasons}
                />
              </div>
            )
          })}
        </div>
        {selectedResult && (
          <QuickViewDialog
            onClose={closeQuickView}
            onToggleSaved={() => onToggleSaved(getProductId(selectedResult))}
            result={selectedResult}
            returnFocusElement={returnFocusElement}
            saved={savedIds.has(getProductId(selectedResult))}
          />
        )}
      </>
    </ErrorBoundary>
  )
}

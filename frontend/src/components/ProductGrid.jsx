import { ErrorBoundary } from './ErrorBoundary.jsx'
import { ProductCard } from './ProductCard.jsx'
import { SkeletonCard } from './SkeletonCard.jsx'

/** @param {{ results: Array<{ product: object, score: number, reasons: string[] }>, isLoading: boolean }} props */
export function ProductGrid({ results, isLoading }) {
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
      <div
        aria-label="Recommended gifts"
        className="grid grid-cols-1 gap-5 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4"
        role="list"
      >
        {results.map((result, index) => (
          <div
            key={
              result.product.product_id ?? `${result.product.title}-${index}`
            }
            role="listitem"
          >
            <ProductCard
              product={result.product}
              reasons={result.reasons}
              score={result.score}
            />
          </div>
        ))}
      </div>
    </ErrorBoundary>
  )
}

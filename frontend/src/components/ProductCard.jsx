import { useState } from 'react'
import { formatPrice } from '../utils/formatPrice.js'
import { MatchBadge } from './MatchBadge.jsx'

/**
 * @param {{
 *   product: {
 *     title: string,
 *     vendor_category_desc?: string | null,
 *     description?: string,
 *     files?: string[],
 *     final_price?: number | null,
 *     price?: number | null,
 *     discount_percentage?: number | null,
 *     stock?: number | null
 *   },
 *   score: number,
 *   reasons: string[]
 * }} props
 */
export function ProductCard({ product, score, reasons }) {
  const [imageFailed, setImageFailed] = useState(false)
  const imageUrl = product.files?.find(
    (fileUrl) => typeof fileUrl === 'string' && fileUrl.length > 0,
  )
  const discount = Number(product.discount_percentage ?? 0)
  const hasDiscount = discount > 0
  const finalPrice = product.final_price ?? product.price

  return (
    <article className="flex h-full flex-col overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm transition-shadow hover:shadow-md motion-reduce:transition-none">
      <div className="aspect-[4/3] overflow-hidden bg-slate-100">
        {imageUrl && !imageFailed ? (
          <img
            alt={product.title}
            className="h-full w-full object-cover"
            loading="lazy"
            onError={() => setImageFailed(true)}
            src={imageUrl}
          />
        ) : (
          <div
            aria-label={`${product.title} image unavailable`}
            className="grid h-full place-items-center px-4 text-center text-sm font-medium text-slate-600"
            role="img"
          >
            <span aria-hidden="true" className="text-3xl text-indigo-700">
              ✦
            </span>
            <span>No image available</span>
          </div>
        )}
      </div>

      <div className="flex flex-1 flex-col p-4">
        <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
          <span className="rounded-full bg-indigo-50 px-2.5 py-1 text-xs font-semibold text-indigo-900">
            {product.vendor_category_desc || 'General'}
          </span>
          <MatchBadge score={score} />
        </div>

        <h3 className="text-base font-semibold leading-snug text-slate-900">
          {product.title}
        </h3>
        <p className="mt-2 line-clamp-3 min-h-[4.5rem] text-sm leading-6 text-slate-700">
          {product.description}
        </p>

        {reasons.length > 0 && (
          <ul
            aria-label="Why this product matched"
            className="mt-3 flex flex-wrap gap-1.5"
          >
            {reasons.slice(0, 3).map((reason) => (
              <li
                className="rounded-full bg-slate-100 px-2 py-1 text-xs text-slate-700"
                key={reason}
              >
                {reason}
              </li>
            ))}
          </ul>
        )}

        <div className="mt-auto flex flex-wrap items-end gap-x-2 gap-y-1 pt-4">
          {finalPrice !== null && finalPrice !== undefined && (
            <span className="text-lg font-bold text-slate-900">
              {formatPrice(finalPrice)}
            </span>
          )}
          {hasDiscount &&
            product.price !== null &&
            product.price !== undefined && (
              <>
                <del className="text-sm text-slate-600">
                  {formatPrice(product.price)}
                </del>
                <span className="rounded bg-rose-100 px-1.5 py-0.5 text-xs font-semibold text-rose-900">
                  -
                  {new Intl.NumberFormat('en-IN', {
                    maximumFractionDigits: 2,
                  }).format(discount)}
                  %
                </span>
              </>
            )}
        </div>
        {product.stock === 0 && (
          <p className="mt-2 text-sm font-semibold text-rose-800">
            Out of stock
          </p>
        )}
      </div>
    </article>
  )
}

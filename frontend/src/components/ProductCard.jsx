import { formatPrice } from '../utils/formatPrice.js'
import { FavouriteButton } from './FavouriteButton.jsx'
import { MatchBadge } from './MatchBadge.jsx'
import { ProductImage } from './ProductImage.jsx'

/**
 * @param {{
 *   product: {
 *     title: string,
 *     product_id?: string | number,
 *     id?: string | number,
 *     brand?: string | null,
 *     vendor_category_desc?: string | null,
 *     description?: string,
 *     files?: string[],
 *     final_price?: number | null,
 *     price?: number | null,
 *     discount_percentage?: number | null,
 *     stock?: number | null
 *   },
 *   reasons: string[],
 *   explanation?: { strength?: 'strong' | 'good' | 'weak' },
 *   isSaved: boolean,
 *   onToggleSaved: () => void,
 *   onOpen: (element: HTMLElement) => void
 * }} props
 */
export function ProductCard({
  product,
  reasons,
  explanation,
  isSaved,
  onToggleSaved,
  onOpen,
}) {
  const imageUrl = product.files?.find(
    (fileUrl) => typeof fileUrl === 'string' && fileUrl.length > 0,
  )
  const discount = Number(product.discount_percentage ?? 0)
  const hasDiscount = discount > 0
  const finalPrice = product.final_price ?? product.price
  const outOfStock =
    product.stock !== null &&
    product.stock !== undefined &&
    product.stock !== '' &&
    Number.isFinite(Number(product.stock)) &&
    Number(product.stock) <= 0

  return (
    <article
      aria-label={`${product.title}${outOfStock ? ', out of stock' : ''}`}
      className="group flex h-full cursor-pointer flex-col overflow-hidden rounded-2xl border border-slate-200/80 bg-white shadow-card transition duration-200 hover:-translate-y-1 hover:shadow-lift focus-visible:outline-none focus-visible:ring-4 focus-visible:ring-violet-300 motion-reduce:transition-none motion-reduce:hover:translate-y-0"
      onClick={(event) => {
        event.currentTarget.focus()
        onOpen(event.currentTarget)
      }}
      onKeyDown={(event) => {
        if (
          event.target === event.currentTarget &&
          (event.key === 'Enter' || event.key === ' ')
        ) {
          event.preventDefault()
          onOpen(event.currentTarget)
        }
      }}
      tabIndex={0}
    >
      <div className="relative aspect-[4/5] overflow-hidden bg-violet-50">
        <ProductImage
          category={product.vendor_category_desc}
          className="h-full w-full object-cover transition-transform duration-300 group-hover:scale-105 motion-reduce:transition-none motion-reduce:group-hover:scale-100"
          src={imageUrl}
          title={product.title}
        />
        <div className="absolute left-3 top-3">
          <MatchBadge strength={explanation?.strength ?? 'weak'} />
        </div>
        <FavouriteButton
          className="absolute right-3 top-3"
          onToggle={onToggleSaved}
          saved={isSaved}
          title={product.title}
        />
        {outOfStock && (
          <div
            aria-label="Out of stock"
            className="absolute inset-0 grid place-items-center bg-slate-950/55"
            role="status"
          >
            <span className="rounded-full bg-white px-4 py-2 text-sm font-bold text-slate-900 shadow-lg">
              Out of stock
            </span>
          </div>
        )}
      </div>

      <div className="flex flex-1 flex-col p-4 sm:p-5">
        {product.brand && (
          <p className="mb-1.5 text-[10px] font-extrabold uppercase tracking-[0.16em] text-slate-500">
            {product.brand}
          </p>
        )}
        <h3 className="line-clamp-2 min-h-12 text-base font-bold leading-6 text-slate-950">
          {product.title}
        </h3>
        <div className="mt-2">
          <span className="inline-flex max-w-full rounded-lg bg-violet-50 px-2.5 py-1 text-[11px] font-bold leading-4 text-violet-800">
            {product.vendor_category_desc || 'General'}
          </span>
        </div>
        <p className="mt-3 line-clamp-2 min-h-10 text-sm leading-5 text-slate-600">
          {product.description ||
            'A thoughtful find for a moment worth celebrating.'}
        </p>

        <div className="mt-auto flex flex-wrap items-baseline gap-x-2 gap-y-1 pt-4">
          {finalPrice !== null && finalPrice !== undefined && (
            <span className="text-xl font-extrabold tracking-tight text-slate-950">
              {formatPrice(finalPrice)}
            </span>
          )}
          {hasDiscount &&
            product.price !== null &&
            product.price !== undefined && (
              <>
                <del className="text-sm text-slate-500">
                  {formatPrice(product.price)}
                </del>
                <span className="rounded-md bg-rose-50 px-1.5 py-0.5 text-[11px] font-bold text-rose-800">
                  -
                  {new Intl.NumberFormat('en-IN', {
                    maximumFractionDigits: 2,
                  }).format(discount)}
                  %
                </span>
              </>
            )}
        </div>
        {reasons.length > 0 && (
          <ul
            aria-label="Why this product matched"
            className="mt-3 flex flex-wrap gap-1.5"
          >
            {reasons.slice(0, 2).map((reason) => (
              <li
                className="max-w-full rounded-full border border-slate-200 bg-slate-50 px-2.5 py-1 text-[11px] leading-4 text-slate-600"
                key={reason}
              >
                {reason}
              </li>
            ))}
          </ul>
        )}
      </div>
    </article>
  )
}

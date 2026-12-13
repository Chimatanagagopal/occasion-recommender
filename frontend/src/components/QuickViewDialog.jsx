import { useEffect, useRef, useState } from 'react'
import { formatPrice } from '../utils/formatPrice.js'
import { FavouriteButton } from './FavouriteButton.jsx'
import { ExplanationBars } from './ExplanationBars.jsx'
import { ProductImage } from './ProductImage.jsx'

function stockMessage(stock) {
  if (
    stock === null ||
    stock === undefined ||
    stock === '' ||
    !Number.isFinite(Number(stock))
  ) {
    return 'In stock'
  }
  const quantity = Number(stock)
  if (quantity <= 0) {
    return 'Out of stock'
  }
  if (quantity <= 5) {
    return `Only ${quantity} left`
  }
  return 'In stock'
}

function discountLabel(discount) {
  return `-${new Intl.NumberFormat('en-IN', {
    maximumFractionDigits: 2,
  }).format(discount)}%`
}

/** @param {{ result: object, saved: boolean, onToggleSaved: () => void, onClose: () => void, returnFocusElement: HTMLElement | null }} props */
export function QuickViewDialog({
  result,
  saved,
  onToggleSaved,
  onClose,
  returnFocusElement,
}) {
  const dialogRef = useRef(null)
  const closeButtonRef = useRef(null)
  const [selectedImage, setSelectedImage] = useState(0)
  const { product, reasons = [], explanation = {} } = result
  const images = (product.files ?? []).filter(
    (file) => typeof file === 'string' && file.length > 0,
  )
  const activeImage = images[selectedImage]
  const finalPrice = product.final_price ?? product.price
  const discount = Number(product.discount_percentage ?? 0)
  const hasDiscount =
    discount > 0 && product.price !== null && product.price !== undefined
  const category = product.vendor_category_desc || 'General'

  useEffect(() => {
    const previousOverflow = document.body.style.overflow
    document.body.style.overflow = 'hidden'
    closeButtonRef.current?.focus()

    function handleKeyDown(event) {
      if (event.key === 'Escape') {
        event.preventDefault()
        onClose()
        return
      }
      if (event.key !== 'Tab') {
        return
      }

      const focusable = [
        ...dialogRef.current.querySelectorAll(
          'button:not([disabled]), input:not([disabled]), select:not([disabled]), a[href], [tabindex]:not([tabindex="-1"])',
        ),
      ]
      const first = focusable[0]
      const last = focusable[focusable.length - 1]
      if (!first || !last) {
        event.preventDefault()
        dialogRef.current.focus()
      } else if (event.shiftKey && document.activeElement === first) {
        event.preventDefault()
        last.focus()
      } else if (!event.shiftKey && document.activeElement === last) {
        event.preventDefault()
        first.focus()
      }
    }

    document.addEventListener('keydown', handleKeyDown)
    return () => {
      document.removeEventListener('keydown', handleKeyDown)
      document.body.style.overflow = previousOverflow
      returnFocusElement?.focus()
    }
  }, [onClose, returnFocusElement])

  return (
    <div
      className="fixed inset-0 z-[70] flex items-center justify-center bg-slate-950/60 p-0 backdrop-blur-sm sm:p-5"
      onClick={(event) => {
        if (event.target === event.currentTarget) {
          onClose()
        }
      }}
    >
      <div
        aria-labelledby="quick-view-title"
        aria-modal="true"
        className="max-h-[100dvh] w-full animate-dialog-in overflow-y-auto rounded-none bg-white shadow-2xl motion-reduce:animate-none sm:max-h-[92vh] sm:max-w-5xl sm:scale-100 sm:rounded-3xl"
        ref={dialogRef}
        role="dialog"
        tabIndex={-1}
      >
        <div className="sticky top-0 z-10 flex justify-end bg-white/90 p-3 backdrop-blur sm:absolute sm:right-0 sm:top-0">
          <button
            aria-label="Close quick view"
            className="grid size-10 place-items-center rounded-full bg-white text-slate-700 shadow-card hover:bg-slate-100 focus-visible:outline-none focus-visible:ring-4 focus-visible:ring-violet-200"
            onClick={onClose}
            ref={closeButtonRef}
            type="button"
          >
            <span aria-hidden="true" className="text-2xl leading-none">
              ×
            </span>
          </button>
        </div>
        <div className="grid gap-6 p-4 pt-0 sm:grid-cols-[minmax(0,0.9fr)_minmax(0,1.1fr)] sm:gap-8 sm:p-8">
          <div>
            <div className="aspect-[4/5] overflow-hidden rounded-2xl bg-violet-50 sm:max-h-[68vh]">
              <ProductImage
                category={category}
                className="h-full w-full object-cover"
                key={`${product.title}-${activeImage ?? 'no-image'}`}
                src={activeImage}
                title={product.title}
              />
            </div>
            {images.length > 1 && (
              <div
                aria-label="Product images"
                className="mt-3 flex gap-2 overflow-x-auto pb-1"
                role="group"
              >
                {images.map((image, index) => (
                  <button
                    aria-label={`View product image ${index + 1}`}
                    aria-pressed={selectedImage === index}
                    className={`size-16 shrink-0 overflow-hidden rounded-xl border-2 focus-visible:outline-none focus-visible:ring-4 focus-visible:ring-violet-200 ${
                      selectedImage === index
                        ? 'border-violet-600'
                        : 'border-slate-200'
                    }`}
                    key={`${image}-${index}`}
                    onClick={() => setSelectedImage(index)}
                    type="button"
                  >
                    <ProductImage
                      category={category}
                      className="h-full w-full object-cover"
                      compact
                      src={image}
                      title={product.title}
                    />
                  </button>
                ))}
              </div>
            )}
          </div>

          <div className="min-w-0 pb-4 sm:py-2">
            <div className="flex items-start justify-between gap-4 pr-1 sm:pr-10">
              <div className="min-w-0">
                {product.brand && (
                  <p className="mb-2 text-xs font-extrabold uppercase tracking-[0.16em] text-slate-500">
                    {product.brand}
                  </p>
                )}
                <h2
                  className="text-2xl font-extrabold leading-tight tracking-tight text-slate-950 sm:text-3xl"
                  id="quick-view-title"
                >
                  {product.title}
                </h2>
                <span className="mt-3 inline-flex rounded-lg bg-violet-50 px-3 py-1.5 text-xs font-bold text-violet-800">
                  {category}
                </span>
              </div>
              <FavouriteButton
                className="shrink-0"
                onToggle={onToggleSaved}
                saved={saved}
                title={product.title}
              />
            </div>

            <div className="mt-5 flex flex-wrap items-baseline gap-x-3 gap-y-1">
              {finalPrice !== null && finalPrice !== undefined && (
                <span className="text-2xl font-extrabold text-slate-950">
                  {formatPrice(finalPrice)}
                </span>
              )}
              {hasDiscount && (
                <>
                  <del className="text-sm text-slate-500">
                    {formatPrice(product.price)}
                  </del>
                  <span className="rounded-md bg-rose-50 px-2 py-1 text-xs font-bold text-rose-800">
                    {discountLabel(discount)}
                  </span>
                </>
              )}
            </div>
            <p
              className={`mt-3 text-sm font-semibold ${
                stockMessage(product.stock) === 'Out of stock'
                  ? 'text-rose-700'
                  : 'text-emerald-700'
              }`}
            >
              {stockMessage(product.stock)}
            </p>

            <p className="mt-4 whitespace-pre-line text-sm leading-6 text-slate-600">
              {product.description ||
                'A thoughtful find for a moment worth celebrating.'}
            </p>

            <section
              aria-labelledby="why-recommended"
              className="mt-6 border-t border-slate-200 pt-5"
            >
              <h3
                className="text-base font-bold text-slate-950"
                id="why-recommended"
              >
                Why this was recommended
              </h3>
              {reasons.length > 0 ? (
                <ul className="mt-3 space-y-1.5 text-sm text-slate-700">
                  {reasons.map((reason) => (
                    <li className="flex gap-2" key={reason}>
                      <span aria-hidden="true" className="text-violet-700">
                        •
                      </span>
                      <span>{reason}</span>
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="mt-3 text-sm text-slate-600">
                  No additional reason details available.
                </p>
              )}
              <ExplanationBars explanation={explanation} />
              <p className="mt-3 text-xs leading-5 text-slate-500">
                Scores combine keyword search, semantic embeddings and category
                fit.
              </p>
            </section>

            <button
              className="mt-6 min-h-11 w-full rounded-xl bg-violet-700 px-5 py-3 text-sm font-bold text-white transition-colors hover:bg-violet-800 focus-visible:outline-none focus-visible:ring-4 focus-visible:ring-violet-300 motion-reduce:transition-none"
              onClick={onClose}
              type="button"
            >
              Close
            </button>
          </div>
        </div>
      </div>
    </div>
  )
}

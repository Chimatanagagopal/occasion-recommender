import { useEffect, useRef } from 'react'
import { FilterControls } from './FilterSidebar.jsx'

/** @param {{ open: boolean, onClose: () => void, returnFocusRef: { current: HTMLElement | null }, filters: object, categories: Array<{ name: string, count: number }>, priceRange: { min: number | null, max: number | null }, onChange: (filters: object) => void, onClear: () => void, activeCount: number }} props */
export function FilterDrawer({
  open,
  onClose,
  returnFocusRef,
  filters,
  categories,
  priceRange,
  onChange,
  onClear,
  activeCount,
}) {
  const dialogRef = useRef(null)
  const closeButtonRef = useRef(null)

  useEffect(() => {
    if (!open) {
      return undefined
    }

    const previousOverflow = document.body.style.overflow
    const returnFocusElement = returnFocusRef.current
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
          'button:not([disabled]), input:not([disabled]), select:not([disabled]), [tabindex]:not([tabindex="-1"])',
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
  }, [open, onClose, returnFocusRef])

  if (!open) {
    return null
  }

  return (
    <div
      className="fixed inset-0 z-50 flex items-end justify-center bg-slate-950/50 p-0 lg:hidden"
      onClick={(event) => {
        if (event.target === event.currentTarget) {
          onClose()
        }
      }}
    >
      <div
        aria-labelledby="filter-drawer-title"
        aria-modal="true"
        className="max-h-[88vh] w-full animate-fade-in overflow-y-auto rounded-t-3xl bg-white p-5 pb-8 shadow-2xl motion-reduce:animate-none"
        ref={dialogRef}
        role="dialog"
        tabIndex={-1}
      >
        <div className="mb-5 flex items-center justify-between">
          <h2
            className="text-lg font-bold text-slate-950"
            id="filter-drawer-title"
          >
            Filters
          </h2>
          <button
            aria-label="Close filters"
            className="grid size-10 place-items-center rounded-full text-slate-600 hover:bg-slate-100 focus-visible:outline-none focus-visible:ring-4 focus-visible:ring-violet-200"
            onClick={onClose}
            ref={closeButtonRef}
            type="button"
          >
            <span aria-hidden="true" className="text-2xl leading-none">
              ×
            </span>
          </button>
        </div>
        <FilterControls
          activeCount={activeCount}
          categories={categories}
          filters={filters}
          idPrefix="mobile"
          onChange={onChange}
          onClear={onClear}
          priceRange={priceRange}
        />
      </div>
    </div>
  )
}

import { useEffect, useRef } from 'react'

const steps = [
  {
    title: 'Understand the occasion',
    description:
      'We handle typos and aliases like “b’day”, and can interpret unfamiliar occasions by meaning.',
    icon: 'sparkles',
  },
  {
    title: 'Search two ways',
    description:
      'Keyword search and semantic search over embeddings in a vector index (FAISS, or Pinecone when configured).',
    icon: 'search',
  },
  {
    title: 'Rank the results',
    description:
      'We combine the signals, fit products to the occasion, demote products named for another festival, and avoid near-duplicates.',
    icon: 'rank',
  },
  {
    title: 'Explain each pick',
    description: 'Every product card shows why that gift was recommended.',
    icon: 'explain',
  },
]

const iconPaths = {
  sparkles:
    'M12 3 13.8 8.2 19 10l-5.2 1.8L12 17l-1.8-5.2L5 10l5.2-1.8L12 3Zm6 12 1 2.5 2.5 1-2.5 1L18 22l-1-2.5-2.5-1 2.5-1L18 15Z',
  search: 'm20 20-4.3-4.3M17 10.5a6.5 6.5 0 1 1-13 0 6.5 6.5 0 0 1 13 0Z',
  rank: 'M5 19V9m7 10V5m7 14v-7M3 19h18M3 5h4M10 9h4M17 12h4',
  explain: 'M20 11.5a7.5 7.5 0 0 1-7.5 7.5H7l-4 2v-6a7.5 7.5 0 1 1 17-3.5Z',
}

/** @param {{ onClose: () => void, returnFocusRef: { current: HTMLElement | null } }} props */
export function HowItWorksDialog({ onClose, returnFocusRef }) {
  const dialogRef = useRef(null)
  const closeButtonRef = useRef(null)

  useEffect(() => {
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
          'button:not([disabled]), a[href], input:not([disabled]), select:not([disabled]), [tabindex]:not([tabindex="-1"])',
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
  }, [onClose, returnFocusRef])

  return (
    <div
      className="fixed inset-0 z-[80] flex items-center justify-center bg-slate-950/55 p-3 backdrop-blur-sm sm:p-6"
      onClick={(event) => {
        if (event.target === event.currentTarget) {
          onClose()
        }
      }}
    >
      <div
        aria-labelledby="how-it-works-title"
        aria-modal="true"
        className="max-h-[92vh] w-full max-w-5xl animate-dialog-in overflow-y-auto rounded-3xl bg-white p-5 shadow-2xl motion-reduce:animate-none sm:p-8"
        ref={dialogRef}
        role="dialog"
        tabIndex={-1}
      >
        <div className="mb-7 flex items-start justify-between gap-4">
          <div>
            <p className="text-xs font-bold uppercase tracking-[0.18em] text-violet-700">
              GiftWise
            </p>
            <h2
              className="mt-1 text-2xl font-extrabold tracking-tight text-slate-950 sm:text-3xl"
              id="how-it-works-title"
            >
              How it works
            </h2>
          </div>
          <button
            aria-label="Close how it works"
            className="grid size-10 shrink-0 place-items-center rounded-full text-slate-700 hover:bg-slate-100 focus-visible:outline-none focus-visible:ring-4 focus-visible:ring-violet-200"
            onClick={onClose}
            ref={closeButtonRef}
            type="button"
          >
            <span aria-hidden="true" className="text-2xl leading-none">
              ×
            </span>
          </button>
        </div>

        <ol className="grid gap-4 md:grid-cols-4">
          {steps.map((step, index) => (
            <li
              className="rounded-2xl border border-violet-100 bg-gradient-to-br from-violet-50 to-white p-4 sm:p-5"
              key={step.title}
            >
              <div className="mb-4 flex items-center gap-3">
                <span className="grid size-9 place-items-center rounded-full bg-violet-700 text-sm font-extrabold text-white">
                  {index + 1}
                </span>
                <span
                  aria-hidden="true"
                  className="grid size-10 place-items-center rounded-xl bg-white text-violet-800 shadow-sm"
                >
                  <svg
                    className="size-5"
                    fill="none"
                    stroke="currentColor"
                    strokeLinecap="round"
                    strokeLinejoin="round"
                    strokeWidth="1.7"
                    viewBox="0 0 24 24"
                  >
                    <path d={iconPaths[step.icon]} />
                  </svg>
                </span>
              </div>
              <h3 className="text-base font-bold text-slate-950">
                {step.title}
              </h3>
              <p className="mt-2 text-sm leading-6 text-slate-700">
                {step.description}
              </p>
            </li>
          ))}
        </ol>

        <p className="mt-6 rounded-xl bg-slate-50 px-4 py-3 text-sm leading-6 text-slate-700">
          Falls back to local search if the AI model or vector database is
          unavailable.
        </p>
        <button
          className="mt-5 min-h-11 w-full rounded-xl bg-violet-700 px-5 py-3 text-sm font-bold text-white transition-colors hover:bg-violet-800 focus-visible:outline-none focus-visible:ring-4 focus-visible:ring-violet-300 motion-reduce:transition-none sm:w-auto"
          onClick={onClose}
          type="button"
        >
          Close
        </button>
      </div>
    </div>
  )
}

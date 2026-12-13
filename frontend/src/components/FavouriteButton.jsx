/** @param {{ title: string, saved: boolean, onToggle: () => void, className?: string }} props */
export function FavouriteButton({ title, saved, onToggle, className = '' }) {
  return (
    <button
      aria-label={saved ? `Remove ${title} from saved` : `Save ${title}`}
      aria-pressed={saved}
      className={`grid size-10 place-items-center rounded-full border border-white/80 bg-white/95 text-rose-600 shadow-card transition hover:scale-105 hover:bg-rose-50 focus-visible:outline-none focus-visible:ring-4 focus-visible:ring-violet-300 motion-reduce:transition-none motion-reduce:hover:scale-100 ${className}`}
      onClick={(event) => {
        event.stopPropagation()
        onToggle()
      }}
      type="button"
    >
      <svg
        aria-hidden="true"
        className="size-5"
        fill={saved ? 'currentColor' : 'none'}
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
    </button>
  )
}

import { useState } from 'react'
import { getCategoryStyle } from '../utils/categoryStyle.js'

/**
 * @param {{ src?: string | null, title: string, category?: string | null, className?: string, compact?: boolean }} props
 */
export function ProductImage({
  src,
  title,
  category = '',
  className = 'h-full w-full',
  compact = false,
}) {
  const [failed, setFailed] = useState(!src)
  const style = getCategoryStyle(category)

  if (!src || failed) {
    return (
      <div
        aria-label={`${title} (image unavailable)`}
        className={`${className} flex flex-col items-center justify-between overflow-hidden p-2 text-center ${style.gradient}`}
        role="img"
      >
        <span
          aria-hidden="true"
          className={`flex min-h-0 flex-1 items-center justify-center ${
            compact ? 'text-2xl' : 'text-6xl'
          }`}
        >
          {style.emoji}
        </span>
        <span
          className={`line-clamp-2 max-w-full rounded-lg bg-white/90 font-semibold leading-tight text-slate-900 shadow-sm ${
            compact ? 'px-1 py-0.5 text-[7px]' : 'px-2 py-1 text-xs'
          }`}
        >
          {title}
        </span>
      </div>
    )
  }

  return (
    <img
      alt={title}
      className={className}
      decoding="async"
      loading="lazy"
      onError={() => setFailed(true)}
      referrerPolicy="no-referrer"
      src={src}
    />
  )
}

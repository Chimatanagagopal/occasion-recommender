/** @param {{ count: number, query: string, understood: { name: string | null, matched_by: string, matched_text: string, known: boolean } | null }} props */
export function UnderstoodBanner({ count, query, understood }) {
  if (!understood || (!understood.known && count === 0)) {
    return null
  }

  const { matched_by: matchedBy, matched_text: matchedText, name } = understood
  let message

  if (matchedBy === 'exact' || matchedBy === 'alias') {
    message = (
      <>
        Showing gifts for <strong>{name}</strong>
      </>
    )
  } else if (matchedBy === 'fuzzy') {
    message = (
      <>
        Showing gifts for <strong>{name}</strong> (we corrected “{query}”)
      </>
    )
  } else if (matchedBy === 'contains') {
    message = (
      <>
        We think you mean <strong>{name}</strong>
      </>
    )
  } else if (matchedBy === 'semantic') {
    message = (
      <>
        We understood “{matchedText}” as <strong>{name}</strong>, matched by
        meaning
      </>
    )
  } else {
    message = (
      <>
        We don&apos;t recognise this occasion, so these are the closest matches
        by meaning
      </>
    )
  }

  return (
    <div className="mb-6 flex flex-col gap-3 rounded-2xl border border-violet-100 bg-white/90 p-4 shadow-card sm:flex-row sm:items-center sm:justify-between sm:px-5">
      <div className="flex items-start gap-3">
        <span
          aria-hidden="true"
          className="grid size-10 shrink-0 place-items-center rounded-xl bg-violet-100 text-violet-700"
        >
          <svg fill="none" className="size-5" viewBox="0 0 24 24">
            <path
              d="m12 3 1.7 5.3L19 10l-5.3 1.7L12 17l-1.7-5.3L5 10l5.3-1.7L12 3Zm6 12 .9 2.1L21 18l-2.1.9L18 21l-.9-2.1L15 18l2.1-.9L18 15Z"
              fill="currentColor"
            />
          </svg>
        </span>
        <p className="pt-1 text-sm leading-6 text-slate-700 sm:text-base">
          {message}
          {matchedBy === 'semantic' && (
            <span className="ml-2 inline-flex items-center rounded-full bg-violet-100 px-2 py-0.5 align-middle text-[10px] font-extrabold uppercase tracking-wide text-violet-800">
              AI
            </span>
          )}
        </p>
      </div>
      <span className="shrink-0 pl-[3.25rem] text-sm font-bold text-violet-900 sm:pl-0">
        {count} {count === 1 ? 'gift' : 'gifts'} found
      </span>
    </div>
  )
}

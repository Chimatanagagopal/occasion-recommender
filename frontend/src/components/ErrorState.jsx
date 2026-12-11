/** @param {{ error: Error & { code?: string, status?: number }, onRetry: () => void }} props */
export function ErrorState({ error, onRetry }) {
  const isNetworkError = error?.code === 'network_error' || error?.status === 0
  const isServerError = Number(error?.status) >= 500
  const heading = isNetworkError
    ? 'We could not reach the recommendation service.'
    : isServerError
      ? 'The recommendation service had a problem.'
      : 'We could not complete that search.'

  return (
    <div
      className="rounded-2xl border border-rose-200 bg-rose-50 p-6 text-center"
      role="alert"
    >
      <h2 className="text-lg font-semibold text-rose-950">{heading}</h2>
      <p className="mt-2 text-sm leading-6 text-rose-900">
        {error?.message || 'Please try your search again.'}
      </p>
      <button
        className="mt-5 rounded-lg bg-rose-800 px-4 py-2 font-semibold text-white hover:bg-rose-900 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-rose-800 focus-visible:ring-offset-2"
        onClick={onRetry}
        type="button"
      >
        Retry
      </button>
    </div>
  )
}

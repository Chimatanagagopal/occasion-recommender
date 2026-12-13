/** Convert a normalized explanation score into a human-readable level. */
export function explanationLevel(value) {
  const score = Number(value)
  if (!Number.isFinite(score) || score <= 0) {
    return 'None'
  }
  if (score >= 0.66) {
    return 'High'
  }
  if (score >= 0.33) {
    return 'Medium'
  }
  return 'Low'
}

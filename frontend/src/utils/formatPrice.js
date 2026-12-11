const inrFormatter = new Intl.NumberFormat('en-IN', {
  style: 'currency',
  currency: 'INR',
})

export function formatPrice(amount) {
  return inrFormatter.format(amount)
}

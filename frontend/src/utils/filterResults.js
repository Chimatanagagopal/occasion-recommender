/** Return the normalized identifier for a recommendation result. */
export function getProductId(result) {
  const id = result?.product?.product_id ?? result?.product?.id
  return id === null || id === undefined ? null : String(id)
}

/** Return a finite final price, or null when the result has no usable price. */
export function getFinalPrice(result) {
  const price = result?.product?.final_price
  if (price === null || price === undefined || price === '') {
    return null
  }

  const numericPrice = Number(price)
  return Number.isFinite(numericPrice) ? numericPrice : null
}

/** Get the lowest and highest final prices from a result set. */
export function getPriceRange(results) {
  const prices = results.map(getFinalPrice).filter((price) => price !== null)

  return {
    min: prices.length > 0 ? Math.min(...prices) : null,
    max: prices.length > 0 ? Math.max(...prices) : null,
  }
}

/** Filter API-ordered recommendation results without mutating the input. */
export function filterResults(results, filters, savedIds = new Set()) {
  const saved = savedIds instanceof Set ? savedIds : new Set(savedIds)
  const categories = new Set(filters.categories ?? [])
  const minPrice =
    filters.minPrice === '' || filters.minPrice === undefined
      ? null
      : Number(filters.minPrice)
  const maxPrice =
    filters.maxPrice === '' || filters.maxPrice === undefined
      ? null
      : Number(filters.maxPrice)

  return results.filter((result) => {
    const { product, explanation } = result
    const strength = explanation?.strength ?? 'weak'
    const category = product.vendor_category_desc || 'General'
    const price = getFinalPrice(result)
    const stock = product.stock
    const productId = getProductId(result)

    if (filters.quality === 'good' && !['good', 'strong'].includes(strength)) {
      return false
    }
    if (filters.quality === 'strong' && strength !== 'strong') {
      return false
    }
    if (categories.size > 0 && !categories.has(category)) {
      return false
    }
    if (
      minPrice !== null &&
      (!Number.isFinite(minPrice) || price === null || price < minPrice)
    ) {
      return false
    }
    if (
      maxPrice !== null &&
      (!Number.isFinite(maxPrice) || price === null || price > maxPrice)
    ) {
      return false
    }
    const stockIsKnown =
      stock !== null &&
      stock !== undefined &&
      stock !== '' &&
      Number.isFinite(Number(stock))
    if (filters.inStockOnly && stockIsKnown && Number(stock) <= 0) {
      return false
    }
    if (filters.savedOnly && (productId === null || !saved.has(productId))) {
      return false
    }

    return true
  })
}

/** Sort results while keeping the API order for ties and missing prices. */
export function sortResults(results, sortOrder = 'best-match') {
  if (sortOrder === 'best-match') {
    return [...results]
  }

  const direction = sortOrder === 'price-high' ? -1 : 1
  return results
    .map((result, index) => ({ result, index, price: getFinalPrice(result) }))
    .sort((left, right) => {
      if (left.price === null && right.price !== null) {
        return 1
      }
      if (right.price === null && left.price !== null) {
        return -1
      }
      if (left.price !== right.price) {
        return (left.price - right.price) * direction
      }
      return left.index - right.index
    })
    .map(({ result }) => result)
}

import { useCallback, useEffect, useState } from 'react'

const STORAGE_KEY = 'giftwise-saved-product-ids'

function readSavedProductIds() {
  try {
    if (typeof window === 'undefined') {
      return new Set()
    }

    const stored = window.localStorage.getItem(STORAGE_KEY)
    if (!stored) {
      return new Set()
    }

    const ids = JSON.parse(stored)
    if (!Array.isArray(ids)) {
      return new Set()
    }

    return new Set(
      ids
        .filter((id) => typeof id === 'string' || typeof id === 'number')
        .map(String)
        .filter(Boolean),
    )
  } catch {
    return new Set()
  }
}

/** Persist saved product IDs locally and expose a toggle for each ID. */
export function useFavourites() {
  const [savedIds, setSavedIds] = useState(readSavedProductIds)

  useEffect(() => {
    if (typeof window === 'undefined') {
      return
    }

    try {
      window.localStorage.setItem(STORAGE_KEY, JSON.stringify([...savedIds]))
    } catch {
      // Saving remains usable for this page session when storage is unavailable.
    }
  }, [savedIds])

  const toggleSaved = useCallback((productId) => {
    if (productId === null || productId === undefined || productId === '') {
      return
    }

    const normalizedId = String(productId)
    setSavedIds((currentIds) => {
      const nextIds = new Set(currentIds)
      if (nextIds.has(normalizedId)) {
        nextIds.delete(normalizedId)
      } else {
        nextIds.add(normalizedId)
      }
      return nextIds
    })
  }, [])

  return { savedIds, toggleSaved }
}

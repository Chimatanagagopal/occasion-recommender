import {
  useCallback,
  useEffect,
  useLayoutEffect,
  useRef,
  useState,
} from 'react'
import { recommend } from '../api/client.js'
import { useDebouncedValue } from './useDebouncedValue.js'

const idleState = {
  status: 'idle',
  results: [],
  total: 0,
  error: null,
}

export function useRecommendations(occasion) {
  const normalizedOccasion = typeof occasion === 'string' ? occasion.trim() : ''
  const debouncedOccasion = useDebouncedValue(normalizedOccasion)
  const [state, setState] = useState({
    ...idleState,
    occasion: null,
    attempt: null,
  })
  const [attempt, setAttempt] = useState(0)
  const controllerRef = useRef(null)
  const requestIdRef = useRef(0)
  const latestOccasionRef = useRef(normalizedOccasion)

  const refetch = useCallback(() => {
    setAttempt((currentAttempt) => currentAttempt + 1)
  }, [])

  useLayoutEffect(() => {
    latestOccasionRef.current = normalizedOccasion
    controllerRef.current?.abort()
  }, [normalizedOccasion])

  useEffect(() => {
    controllerRef.current?.abort()
    controllerRef.current = null

    if (
      normalizedOccasion.length < 2 ||
      normalizedOccasion !== debouncedOccasion
    ) {
      requestIdRef.current += 1
      return
    }

    const controller = new AbortController()
    controllerRef.current = controller
    const requestId = ++requestIdRef.current
    const isCurrentRequest = () =>
      requestIdRef.current === requestId &&
      latestOccasionRef.current === debouncedOccasion

    Promise.resolve().then(() => {
      if (isCurrentRequest()) {
        setState({
          ...idleState,
          status: 'loading',
          occasion: debouncedOccasion,
          attempt,
        })
      }
    })

    recommend(
      { occasion: debouncedOccasion, limit: 12 },
      { signal: controller.signal },
    )
      .then((response) => {
        if (!isCurrentRequest()) {
          return
        }
        setState({
          status: response.results.length === 0 ? 'empty' : 'success',
          results: response.results,
          total: response.total,
          error: null,
          occasion: debouncedOccasion,
          attempt,
        })
      })
      .catch((error) => {
        if (error?.name === 'AbortError' || !isCurrentRequest()) {
          return
        }
        setState({
          status: 'error',
          results: [],
          total: 0,
          error,
          occasion: debouncedOccasion,
          attempt,
        })
      })

    return () => {
      if (controllerRef.current === controller) {
        controllerRef.current = null
      }
      if (requestIdRef.current === requestId) {
        requestIdRef.current += 1
      }
      controller.abort()
    }
  }, [normalizedOccasion, debouncedOccasion, attempt])

  const hasCurrentState =
    normalizedOccasion.length >= 2 &&
    normalizedOccasion === debouncedOccasion &&
    state.occasion === normalizedOccasion &&
    state.attempt === attempt
  const visibleState = hasCurrentState ? state : idleState

  return {
    status: visibleState.status,
    results: visibleState.results,
    total: visibleState.total,
    error: visibleState.error,
    refetch,
  }
}

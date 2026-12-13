import {
  useCallback,
  useEffect,
  useLayoutEffect,
  useRef,
  useState,
} from 'react'
import { recommend } from '../api/client.js'

const idleState = {
  status: 'idle',
  results: [],
  total: 0,
  understood: null,
  error: null,
}

export function useRecommendations(
  occasion,
  { immediate = false, delay = 400 } = {},
) {
  const normalizedOccasion = typeof occasion === 'string' ? occasion.trim() : ''
  const [state, setState] = useState({
    ...idleState,
    occasion: null,
    attempt: null,
  })
  const [attempt, setAttempt] = useState(0)
  const controllerRef = useRef(null)
  const requestIdRef = useRef(0)
  const latestOccasionRef = useRef(normalizedOccasion)
  const forceImmediateRef = useRef(false)

  const refetch = useCallback(() => {
    forceImmediateRef.current = true
    setAttempt((currentAttempt) => currentAttempt + 1)
  }, [])

  useLayoutEffect(() => {
    latestOccasionRef.current = normalizedOccasion
    controllerRef.current?.controller.abort()
  }, [normalizedOccasion])

  useEffect(() => {
    const previousRequest = controllerRef.current
    previousRequest?.controller.abort()
    controllerRef.current = null
    const requestId = ++requestIdRef.current

    if (normalizedOccasion.length < 2) {
      forceImmediateRef.current = false
      return
    }

    const isCurrentRequest = () =>
      requestIdRef.current === requestId &&
      latestOccasionRef.current === normalizedOccasion

    const startRequest = () => {
      if (!isCurrentRequest()) {
        return
      }

      const controller = new AbortController()
      controllerRef.current = { controller, requestId }
      Promise.resolve().then(() => {
        if (isCurrentRequest()) {
          setState({
            ...idleState,
            status: 'loading',
            occasion: normalizedOccasion,
            attempt,
          })
        }
      })

      recommend(
        { occasion: normalizedOccasion, limit: 12 },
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
            understood: response.understood,
            error: null,
            occasion: normalizedOccasion,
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
            occasion: normalizedOccasion,
            attempt,
          })
        })
    }

    const runImmediately = immediate || forceImmediateRef.current
    forceImmediateRef.current = false
    const timeoutId = runImmediately ? null : setTimeout(startRequest, delay)
    if (runImmediately) {
      startRequest()
    }
    return () => {
      if (timeoutId !== null) {
        clearTimeout(timeoutId)
      }
      if (requestIdRef.current === requestId) {
        requestIdRef.current += 1
      }
      if (controllerRef.current?.requestId === requestId) {
        controllerRef.current.controller.abort()
        controllerRef.current = null
      }
    }
  }, [normalizedOccasion, immediate, delay, attempt])

  const hasCurrentState =
    normalizedOccasion.length >= 2 &&
    state.occasion === normalizedOccasion &&
    state.attempt === attempt
  const visibleState = hasCurrentState ? state : idleState

  return {
    status: visibleState.status,
    results: visibleState.results,
    total: visibleState.total,
    understood: visibleState.understood,
    error: visibleState.error,
    refetch,
  }
}

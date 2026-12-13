const configuredBaseUrl = import.meta.env.VITE_API_BASE_URL ?? ''
const baseUrl = configuredBaseUrl.replace(/\/+$/, '')
const apiUrl = `${baseUrl}/api`

export class ApiError extends Error {
  constructor(code, message, status) {
    super(message)
    this.name = 'ApiError'
    this.code = code
    this.status = status
  }
}

async function request(path, { method = 'GET', body, signal } = {}) {
  let response
  try {
    response = await fetch(`${apiUrl}${path}`, {
      method,
      signal,
      headers: {
        Accept: 'application/json',
        ...(body === undefined ? {} : { 'Content-Type': 'application/json' }),
      },
      ...(body === undefined ? {} : { body: JSON.stringify(body) }),
    })
  } catch (error) {
    if (error.name === 'AbortError') {
      throw error
    }
    throw new ApiError('network_error', 'Unable to reach the API.', 0)
  }

  let payload
  try {
    payload = await response.json()
  } catch (error) {
    if (error.name === 'AbortError') {
      throw error
    }
    payload = null
  }

  if (!response.ok) {
    const apiError = payload?.error
    throw new ApiError(
      apiError?.code ?? 'request_failed',
      apiError?.message ?? `The API request failed (${response.status}).`,
      response.status,
    )
  }
  if (payload === null) {
    throw new ApiError(
      'invalid_response',
      'The API returned an invalid response.',
      response.status,
    )
  }

  return payload
}

export function getOccasions() {
  return request('/occasions')
}

export function getCategories() {
  return request('/categories')
}

/**
 * @param {{ occasion: string, limit?: number }} requestBody
 * @param {{ signal?: AbortSignal }} options
 * @returns {Promise<{
 *   occasion: string,
 *   total: number,
 *   understood: {
 *     name: string | null,
 *     matched_by: string,
 *     confidence: number,
 *     matched_text: string,
 *     alternatives: string[],
 *     known: boolean
 *   },
 *   results: Array<{
 *     product: object,
 *     score: number,
 *     reasons: string[],
 *     explanation: {
 *       lexical: number,
 *       dense: number,
 *       category_fit: number,
 *       title_match: number,
 *       strength: 'strong' | 'good' | 'weak'
 *     }
 *   }>
 * }>}
 */
export function recommend({ occasion, limit = 12 }, { signal } = {}) {
  return request('/recommend', {
    method: 'POST',
    body: { occasion, limit },
    signal,
  })
}

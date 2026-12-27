import type { AuthorizeParams } from '../api/aiAccess'

/** The OAuth parameters from /oauth/authorize's query string, nothing else. */
const PARAM_KEYS: (keyof AuthorizeParams)[] = [
  'response_type', 'client_id', 'redirect_uri', 'code_challenge', 'code_challenge_method', 'scope', 'state', 'resource',
]

export function paramsFromSearch(search: string): AuthorizeParams {
  const query = new URLSearchParams(search)
  const params: AuthorizeParams = {}
  for (const key of PARAM_KEYS) {
    const value = query.get(key)
    if (value !== null) params[key] = value
  }
  return params
}

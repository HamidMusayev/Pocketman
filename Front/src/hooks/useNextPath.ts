import { useLocation } from 'react-router-dom'
import { safeNextPath } from '../lib/aiClients'

/** Where to go after signing in: `?next=` (same-site paths only) or Overview. */
export function useNextPath(): string {
  const { search } = useLocation()
  return safeNextPath(new URLSearchParams(search).get('next')) ?? '/overview'
}

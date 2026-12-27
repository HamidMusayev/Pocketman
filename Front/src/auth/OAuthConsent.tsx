import { useMemo, useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Navigate, useLocation } from 'react-router-dom'
import { decideAuthorize, previewAuthorize, type AuthorizeParams } from '../api/aiAccess'
import { paramsFromSearch } from '../lib/oauthParams'
import { apiErrorMessage } from '../api/client'
import { AuthLayout } from './AuthLayout'
import { useAuth } from './AuthContext'
import '../components/aiConnect.css'
import './auth.css'

/** /oauth/authorize: an AI app (Claude, ChatGPT, ...) asks to connect to the
 * signed-in user's Pocketman. Shows who asks and where it will send you back;
 * Allow issues a one-time code to that app. */
export function OAuthConsent() {
  const { isAuthenticated } = useAuth()
  const location = useLocation()
  const params = useMemo(() => paramsFromSearch(location.search), [location.search])

  if (!isAuthenticated) {
    const next = location.pathname + location.search
    return <Navigate to={`/login?next=${encodeURIComponent(next)}`} replace />
  }
  return <ConsentCard params={params} />
}

function ConsentCard({ params }: { params: AuthorizeParams }) {
  const { data, error, isLoading } = useQuery({
    queryKey: ['oauth-authorize', params],
    queryFn: () => previewAuthorize(params),
    retry: false,
  })
  const [allowChanges, setAllowChanges] = useState(true)
  const [busy, setBusy] = useState(false)
  const [decisionError, setDecisionError] = useState<string | null>(null)

  async function decide(approve: boolean) {
    setBusy(true)
    setDecisionError(null)
    try {
      const scope = allowChanges && data?.scopes.includes('write') ? 'read write' : 'read'
      const target = await decideAuthorize(params, approve, scope)
      window.location.assign(target)
    } catch (err) {
      setDecisionError(apiErrorMessage(err))
      setBusy(false)
    }
  }

  return (
    <AuthLayout>
      <h1 className="auth-title">Connect an AI assistant</h1>
      {isLoading && <p className="auth-subtitle">Checking the request…</p>}
      {error && (
        <div className="auth-error" role="alert">
          {apiErrorMessage(error, 'This connection request is not valid.')} Start again from your AI app.
        </div>
      )}
      {data && (
        <>
          <p className="consent-app">{data.client_name} wants to use your Pocketman</p>
          {!data.verified_domain && (
            <p className="ai-note" data-testid="unverified-app">
              The app chose this name itself, so Pocketman can't confirm who made it. Check the
              return address below.
            </p>
          )}
          <ul className="consent-facts">
            <li>
              Signed in as <strong>{data.username}</strong>
            </li>
            <li>
              After you answer you go back to <strong>{data.redirect_host}</strong>
              {data.verified_domain && data.verified_domain !== data.redirect_host && (
                <> (app published by {data.verified_domain})</>
              )}
              . Only continue if that is the app you are connecting.
            </li>
            <li>It can see your transactions, accounts, budgets, planned items and goals.</li>
          </ul>
          {data.scopes.includes('write') && (
            <label className="auth-check">
              <input type="checkbox" checked={allowChanges} onChange={(e) => setAllowChanges(e.target.checked)} />
              <span>Also let it add, edit and delete transactions</span>
            </label>
          )}
          {decisionError && (
            <div className="auth-error" role="alert">
              {decisionError}
            </div>
          )}
          <div className="consent-actions">
            <button type="button" className="ai-btn" disabled={busy} onClick={() => void decide(false)}>
              Cancel
            </button>
            <button type="button" className="ai-btn ai-btn-primary" disabled={busy} onClick={() => void decide(true)}>
              Allow
            </button>
          </div>
          <p className="ai-note" style={{ marginTop: 12 }}>
            You can disconnect it any time in Settings → AI assistants.
          </p>
        </>
      )}
    </AuthLayout>
  )
}

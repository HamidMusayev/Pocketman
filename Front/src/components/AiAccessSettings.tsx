import { useEffect, useState, type FormEvent } from 'react'
import { useLocation } from 'react-router-dom'
import { apiErrorMessage } from '../api/client'
import { useAiAccess, useCreateAiToken, useRevokeAiConnection, useRevokeAiToken } from '../hooks/useAiAccess'
import { mcpUrlFor } from '../lib/aiClients'
import { AiConnectGuide } from './AiConnectGuide'
import './aiConnect.css'

function when(iso: string | null): string {
  return iso ? new Date(iso).toLocaleDateString() : 'never'
}

function access(scopes: string[]): string {
  return scopes.includes('write') ? 'Can view and change' : 'View only'
}

/** Settings > AI assistants: how to connect, which apps are connected, and
 * personal tokens for apps that can't sign in by themselves. */
export function AiAccessSettings() {
  const { data, error } = useAiAccess()
  const createToken = useCreateAiToken()
  const revokeToken = useRevokeAiToken()
  const revokeConnection = useRevokeAiConnection()

  const [name, setName] = useState('')
  const [write, setWrite] = useState(false)
  const [password, setPassword] = useState('')
  const [newToken, setNewToken] = useState<string | null>(null)
  const [formError, setFormError] = useState<string | null>(null)
  const { hash } = useLocation()

  // /settings#ai (linked from the AI page and from MCP metadata) scrolls here
  useEffect(() => {
    if (hash === '#ai' && data) document.getElementById('ai')?.scrollIntoView({ block: 'start' })
  }, [hash, data])

  if (error) return <div className="ai-section settings-error">{apiErrorMessage(error)}</div>
  if (!data) return null
  if (!data.enabled) {
    return <div className="ai-section ai-note">AI assistant access is turned off on this server.</div>
  }
  const mcpUrl = data.mcp_url || mcpUrlFor(window.location.origin)

  async function onCreate(e: FormEvent) {
    e.preventDefault()
    setFormError(null)
    if (!name.trim()) {
      setFormError('Give the token a name, e.g. "Cursor on my laptop".')
      return
    }
    if (!password) {
      setFormError('Enter your password to create a token.')
      return
    }
    try {
      const res = await createToken.mutateAsync({ name: name.trim(), password, write, expires_in_days: 90 })
      setNewToken(res.token)
      setName('')
      setPassword('')
    } catch (err) {
      setFormError(apiErrorMessage(err))
    }
  }

  return (
    <div className="ai-section">
      <AiConnectGuide mcpUrl={mcpUrl} />

      <div>
        <h3 className="ai-subtitle">Connected apps</h3>
        {data.connections.length === 0 ? (
          <p className="ai-note">No AI assistant is connected yet.</p>
        ) : (
          <ul className="ai-list">
            {data.connections.map((c) => (
              <li key={c.client_id} className="ai-item">
                <div className="ai-item-main">
                  <strong>{c.name}</strong>
                  <span>
                    {access(c.scopes)} · connected {when(c.connected_at)} · last used {when(c.last_used_at)}
                  </span>
                </div>
                <button
                  type="button"
                  className="ai-btn ai-btn-danger"
                  disabled={revokeConnection.isPending}
                  onClick={() => revokeConnection.mutate(c.client_id)}
                >
                  Disconnect
                </button>
              </li>
            ))}
          </ul>
        )}
      </div>

      <div>
        <h3 className="ai-subtitle">Personal tokens</h3>
        <p className="ai-note">
          Most apps sign in on their own. For one that asks for a token or an API key, create one
          here and paste it into the app. It is shown once and works for 90 days, or until you
          change your password or sign out everywhere.
        </p>
        {data.tokens.length > 0 && (
          <ul className="ai-list" style={{ marginBottom: 10 }}>
            {data.tokens.map((t) => (
              <li key={t.id} className="ai-item">
                <div className="ai-item-main">
                  <strong>{t.name}</strong>
                  <span>
                    {t.prefix}… · {access(t.scopes)} · last used {when(t.last_used_at)}
                    {t.expires_at ? ` · expires ${when(t.expires_at)}` : ''}
                  </span>
                </div>
                <button
                  type="button"
                  className="ai-btn ai-btn-danger"
                  disabled={revokeToken.isPending}
                  onClick={() => revokeToken.mutate(t.id)}
                >
                  Revoke
                </button>
              </li>
            ))}
          </ul>
        )}
        <form className="ai-token-form" onSubmit={onCreate}>
          <input
            type="text"
            className="settings-input"
            placeholder="Token name"
            aria-label="Token name"
            maxLength={100}
            value={name}
            onChange={(e) => setName(e.target.value)}
          />
          <input
            type="password"
            className="settings-input"
            placeholder="Your password"
            aria-label="Your password"
            autoComplete="current-password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
          />
          <label>
            <input type="checkbox" checked={write} onChange={(e) => setWrite(e.target.checked)} /> Allow changes
          </label>
          <button type="submit" className="ai-btn" disabled={createToken.isPending}>
            Create token
          </button>
        </form>
        {formError && <div className="settings-error">{formError}</div>}
        {newToken && (
          <div className="ai-new-token" role="status">
            <p className="ai-note" style={{ marginBottom: 6 }}>
              Copy this token now. You won’t see it again.
            </p>
            <div className="ai-url-row">
              <code className="ai-url-value">{newToken}</code>
              <button type="button" className="ai-btn ai-btn-primary" onClick={() => void navigator.clipboard?.writeText(newToken)}>
                Copy
              </button>
            </div>
          </div>
        )}
      </div>
    </div>
  )
}

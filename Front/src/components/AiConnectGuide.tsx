import { useState } from 'react'
import { AI_CLIENTS, type AiClientId } from '../lib/aiClients'
import './aiConnect.css'

function useCopy(): [string | null, (key: string, text: string) => void] {
  const [copied, setCopied] = useState<string | null>(null)
  const copy = (key: string, text: string) => {
    void navigator.clipboard?.writeText(text).then(() => {
      setCopied(key)
      window.setTimeout(() => setCopied((k) => (k === key ? null : k)), 1600)
    })
  }
  return [copied, copy]
}

/** The MCP address with a copy button, then step-by-step instructions (and a
 * button that goes straight to the right screen) for each AI assistant. */
export function AiConnectGuide({ mcpUrl }: { mcpUrl: string }) {
  const [clientId, setClientId] = useState<AiClientId>('claude')
  const [copied, copy] = useCopy()
  const guide = AI_CLIENTS.find((c) => c.id === clientId) ?? AI_CLIENTS[0]
  const snippet = guide.snippet?.(mcpUrl)

  return (
    <div className="ai-guide">
      <div className="ai-url">
        <span className="ai-url-label">Pocketman address for AI assistants</span>
        <div className="ai-url-row">
          <code className="ai-url-value" data-testid="mcp-url">{mcpUrl}</code>
          <button type="button" className="ai-btn ai-btn-primary" onClick={() => copy('url', mcpUrl)}>
            {copied === 'url' ? 'Copied' : 'Copy'}
          </button>
        </div>
      </div>

      <div className="ai-tabs" role="tablist" aria-label="AI assistant">
        {AI_CLIENTS.map((c) => (
          <button
            key={c.id}
            type="button"
            role="tab"
            aria-selected={c.id === clientId}
            className={'ai-tab' + (c.id === clientId ? ' active' : '')}
            onClick={() => setClientId(c.id)}
          >
            {c.name}
          </button>
        ))}
      </div>

      <div className="ai-steps" role="tabpanel">
        <ol>
          {guide.steps.map((s) => (
            <li key={s}>{s}</li>
          ))}
        </ol>
        {snippet && (
          <div className="ai-snippet">
            <pre>{snippet}</pre>
            <button type="button" className="ai-btn" onClick={() => copy('snippet', snippet)}>
              {copied === 'snippet' ? 'Copied' : 'Copy'}
            </button>
          </div>
        )}
        {guide.action && (
          <a className="ai-btn ai-btn-primary ai-action" href={guide.action.href(mcpUrl)} target="_blank" rel="noreferrer">
            {guide.action.label} ↗
          </a>
        )}
      </div>
    </div>
  )
}

import { Link } from 'react-router-dom'
import { useAuth } from '../auth/AuthContext'
import { AuthCardHeader } from '../auth/AuthCardHeader'
import { AiConnectGuide } from '../components/AiConnectGuide'
import { mcpUrlFor } from '../lib/aiClients'
import '../components/aiConnect.css'

const EXAMPLES = [
  '“I paid 12.50 for lunch”',
  '“How much did I spend on food this month?”',
  '“Am I over any budget?”',
  '“Move last week’s Other expenses to Groceries”',
  '“What will my balance be at month end?”',
]

/** Public page (/ai): what connecting an AI assistant gives you and how to do it. */
export function AiAssistants() {
  const { isAuthenticated } = useAuth()
  const mcpUrl = mcpUrlFor(window.location.origin)

  return (
    <div className="ai-page">
      <AuthCardHeader />
      <h1>Use Pocketman from your AI assistant</h1>
      <p className="ai-page-lead">
        Connect Claude, ChatGPT, Gemini, Cursor or any app that supports MCP, then add expenses and check your
        budget from a chat. You sign in to Pocketman and choose whether the assistant can only look or
        also make changes. You can disconnect it any time in Settings.
      </p>
      <ul className="ai-examples">
        {EXAMPLES.map((e) => (
          <li key={e}>{e}</li>
        ))}
      </ul>
      <div className="ai-card">
        <AiConnectGuide mcpUrl={mcpUrl} />
      </div>
      <p className="ai-note">
        {isAuthenticated ? (
          <>
            See connected apps and create tokens in <Link to="/settings#ai">Settings → AI assistants</Link>.
          </>
        ) : (
          <>
            You need a Pocketman account to connect. <Link to="/login">Sign in</Link> or{' '}
            <Link to="/register">create one</Link>.
          </>
        )}
      </p>
      <p className="ai-note">
        <Link to="/privacy">Privacy policy</Link> · <Link to="/terms">Terms of use</Link>
      </p>
    </div>
  )
}

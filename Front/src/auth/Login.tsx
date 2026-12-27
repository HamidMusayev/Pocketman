import { useState, type FormEvent } from 'react'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import { login } from '../api/auth'
import { apiErrorMessage } from '../api/client'
import { useAuthStatus } from '../hooks/useAuthStatus'
import { AuthLayout } from './AuthLayout'
import { useAuth } from './AuthContext'
import { useNextPath } from '../hooks/useNextPath'
import './auth.css'

export function Login() {
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [loading, setLoading] = useState(false)
  const { setSession } = useAuth()
  const { data: status } = useAuthStatus()
  const navigate = useNavigate()
  const next = useNextPath()
  const { search } = useLocation()

  async function onSubmit(e: FormEvent) {
    e.preventDefault()
    setError(null)
    if (!username.trim() || !password) {
      setError('Enter your username and password.')
      return
    }
    setLoading(true)
    try {
      const res = await login(username.trim().toLowerCase(), password)
      setSession(res.token, res.username)
      navigate(next, { replace: true })
    } catch (err) {
      setError(apiErrorMessage(err, 'Incorrect username or password.'))
    } finally {
      setLoading(false)
    }
  }

  return (
    <AuthLayout>
        <h1 className="auth-title">Welcome back</h1>
        <p className="auth-subtitle">Sign in to your Pocketman account.</p>
        <form onSubmit={onSubmit} noValidate>
          <div className="auth-field">
            <label className="auth-label" htmlFor="username">
              Username
            </label>
            <input
              id="username"
              className="auth-input"
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              autoComplete="username"
              autoCapitalize="none"
              autoCorrect="off"
              spellCheck={false}
              autoFocus
            />
          </div>
          <div className="auth-field">
            <label className="auth-label" htmlFor="password">
              Password
            </label>
            <input
              id="password"
              className="auth-input"
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              autoComplete="current-password"
            />
          </div>
          {error && (
            <div className="auth-error" role="alert">
              {error}
            </div>
          )}
          <button className="auth-submit" type="submit" disabled={loading}>
            {loading ? 'Signing in…' : 'Sign in'}
          </button>
        </form>
        {status?.registration_enabled && (
          <p className="auth-switch">
            No account yet? <Link to={{ pathname: '/register', search }}>Create one</Link>
          </p>
        )}
    </AuthLayout>
  )
}

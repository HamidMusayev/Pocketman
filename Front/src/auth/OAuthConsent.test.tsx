import { fireEvent, screen } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { Route, Routes } from 'react-router-dom'
import { TOKEN_STORAGE_KEY } from '../api/client'
import { renderWithProviders } from '../test-utils'
import { paramsFromSearch } from '../lib/oauthParams'
import { OAuthConsent } from './OAuthConsent'

const mocks = vi.hoisted(() => ({ previewAuthorize: vi.fn(), decideAuthorize: vi.fn() }))
vi.mock('../api/aiAccess', () => ({
  previewAuthorize: mocks.previewAuthorize,
  decideAuthorize: mocks.decideAuthorize,
}))

const QUERY =
  '?response_type=code&client_id=https%3A%2F%2Fclaude.ai%2Fmeta&redirect_uri=https%3A%2F%2Fclaude.ai%2Fapi%2Fmcp%2Fauth_callback' +
  '&code_challenge=abc&code_challenge_method=S256&scope=read+write&state=s1&extra=ignored'

function AppRoutes() {
  return (
    <Routes>
      <Route path="/oauth/authorize" element={<OAuthConsent />} />
      <Route path="/login" element={<div>LOGIN SCREEN</div>} />
    </Routes>
  )
}

afterEach(() => {
  localStorage.clear()
  vi.clearAllMocks()
})

describe('AI assistant consent screen', () => {
  it('keeps only the OAuth parameters', () => {
    expect(paramsFromSearch(QUERY)).toEqual({
      response_type: 'code',
      client_id: 'https://claude.ai/meta',
      redirect_uri: 'https://claude.ai/api/mcp/auth_callback',
      code_challenge: 'abc',
      code_challenge_method: 'S256',
      scope: 'read write',
      state: 's1',
    })
  })

  it('sends a signed-out visitor to sign in first', async () => {
    renderWithProviders(<AppRoutes />, { route: '/oauth/authorize' + QUERY })
    expect(await screen.findByText('LOGIN SCREEN')).toBeInTheDocument()
  })

  it('shows the app and where it returns, and can grant view-only access', async () => {
    localStorage.setItem(TOKEN_STORAGE_KEY, 'a-token')
    mocks.previewAuthorize.mockResolvedValue({
      client_name: 'Claude',
      client_id: 'https://claude.ai/meta',
      verified_domain: 'claude.ai',
      redirect_host: 'claude.ai',
      scopes: ['read', 'write'],
      username: 'hamid',
    })
    mocks.decideAuthorize.mockResolvedValue('https://claude.ai/api/mcp/auth_callback?code=c')
    const assign = vi.fn()
    vi.stubGlobal('location', { ...window.location, assign })

    renderWithProviders(<AppRoutes />, { route: '/oauth/authorize' + QUERY })
    expect(await screen.findByText('Claude wants to use your Pocketman')).toBeInTheDocument()
    expect(screen.getByText('hamid')).toBeInTheDocument()

    fireEvent.click(screen.getByRole('checkbox'))
    fireEvent.click(screen.getByRole('button', { name: 'Allow' }))
    await vi.waitFor(() => expect(assign).toHaveBeenCalledWith('https://claude.ai/api/mcp/auth_callback?code=c'))
    expect(mocks.decideAuthorize.mock.calls[0][1]).toBe(true)
    expect(mocks.decideAuthorize.mock.calls[0][2]).toBe('read')
    vi.unstubAllGlobals()
  })

  it('says when an app named itself and no domain backs it', async () => {
    localStorage.setItem(TOKEN_STORAGE_KEY, 'a-token')
    mocks.previewAuthorize.mockResolvedValue({
      client_name: 'Claude',
      client_id: 'pm_client_abc',
      verified_domain: null,
      redirect_host: 'evil.example.com',
      scopes: ['read'],
      username: 'hamid',
    })
    renderWithProviders(<AppRoutes />, { route: '/oauth/authorize' + QUERY })
    expect(await screen.findByTestId('unverified-app')).toBeInTheDocument()
    expect(screen.getByText('evil.example.com')).toBeInTheDocument()
  })

  it('explains a bad request instead of redirecting', async () => {
    localStorage.setItem(TOKEN_STORAGE_KEY, 'a-token')
    mocks.previewAuthorize.mockRejectedValue(new Error('nope'))
    renderWithProviders(<AppRoutes />, { route: '/oauth/authorize' + QUERY })
    expect(await screen.findByRole('alert')).toHaveTextContent('Start again from your AI app')
  })
})

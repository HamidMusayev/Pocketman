import { apiClient } from './client'

export interface AiToken {
  id: number
  name: string
  prefix: string
  scopes: string[]
  created_at: string
  expires_at: string | null
  last_used_at: string | null
}

export interface AiConnection {
  client_id: string
  name: string
  scopes: string[]
  connected_at: string
  last_used_at: string | null
}

export interface AiAccess {
  enabled: boolean
  mcp_url: string
  tokens: AiToken[]
  connections: AiConnection[]
}

export interface AiTokenCreate {
  name: string
  /** the account password, asked again before a long-lived token is made */
  password: string
  write: boolean
  expires_in_days: number | null
}

export async function getAiAccess(): Promise<AiAccess> {
  const res = await apiClient.get('/ai-access')
  return res.data
}

export async function createAiToken(body: AiTokenCreate): Promise<{ token: string; item: AiToken }> {
  const res = await apiClient.post('/ai-access/tokens', body)
  return res.data
}

export async function revokeAiToken(id: number): Promise<void> {
  await apiClient.delete(`/ai-access/tokens/${id}`)
}

export async function revokeAiConnection(clientId: string): Promise<void> {
  await apiClient.post('/ai-access/connections/revoke', { client_id: clientId })
}

/** The OAuth request an AI app sent the browser here with (query string of /oauth/authorize). */
export interface AuthorizeParams {
  response_type?: string
  client_id?: string
  redirect_uri?: string
  code_challenge?: string
  code_challenge_method?: string
  scope?: string
  state?: string
  resource?: string
}

export interface AuthorizePreview {
  client_name: string
  client_id: string
  verified_domain: string | null
  redirect_host: string
  scopes: string[]
  username: string
}

export async function previewAuthorize(params: AuthorizeParams): Promise<AuthorizePreview> {
  const res = await apiClient.get('/oauth/authorize', { params })
  return res.data
}

export async function decideAuthorize(
  params: AuthorizeParams,
  approve: boolean,
  grantedScope?: string,
): Promise<string> {
  const res = await apiClient.post('/oauth/authorize', { ...params, approve, granted_scope: grantedScope })
  return res.data.redirect_to
}

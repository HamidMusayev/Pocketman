import { describe, expect, it } from 'vitest'
import {
  AI_CLIENTS,
  claudeCodeCommand,
  cursorInstallLink,
  geminiCliCommand,
  genericJsonConfig,
  mcpUrlFor,
  safeNextPath,
  vscodeCommand,
} from './aiClients'

const URL = 'https://pocketman.example.com/mcp'

describe('AI assistant setup helpers', () => {
  it('builds the MCP address from the site origin', () => {
    expect(mcpUrlFor('https://pocketman.example.com')).toBe(URL)
    expect(mcpUrlFor('https://pocketman.example.com/')).toBe(URL)
  })

  it('makes a Cursor install link with the base64 config', () => {
    const link = cursorInstallLink(URL)
    expect(link.startsWith('cursor://anysphere.cursor-deeplink/mcp/install?name=pocketman&config=')).toBe(true)
    const config = decodeURIComponent(link.split('config=')[1])
    expect(JSON.parse(atob(config))).toEqual({ url: URL })
  })

  it('gives copyable commands and config', () => {
    expect(claudeCodeCommand(URL)).toBe(`claude mcp add --transport http pocketman ${URL}`)
    expect(geminiCliCommand(URL)).toBe(`gemini mcp add --transport http pocketman ${URL}`)
    expect(vscodeCommand(URL)).toBe(`code --add-mcp '{"name":"pocketman","type":"http","url":"${URL}"}'`)
    expect(JSON.parse(genericJsonConfig(URL, 'pm_pat_x'))).toEqual({
      mcpServers: { pocketman: { type: 'http', url: URL, headers: { Authorization: 'Bearer pm_pat_x' } } },
    })
  })

  it('has steps for every client, and each one has a button or a snippet', () => {
    expect(AI_CLIENTS.map((c) => c.id)).toEqual(['claude', 'chatgpt', 'gemini', 'gemini-cli', 'claude-code', 'cursor', 'vscode', 'other'])
    for (const c of AI_CLIENTS) {
      expect(c.steps.length).toBeGreaterThan(0)
      expect(c.action || c.snippet).toBeTruthy()
    }
  })

  it('only accepts same-site paths after sign-in', () => {
    expect(safeNextPath('/oauth/authorize?client_id=x')).toBe('/oauth/authorize?client_id=x')
    expect(safeNextPath('https://evil.example.com')).toBeNull()
    expect(safeNextPath('//evil.example.com')).toBeNull()
    expect(safeNextPath('/\\evil.example.com')).toBeNull()
    expect(safeNextPath(null)).toBeNull()
  })
})

/** How to connect Pocketman's MCP server to each AI assistant. Pure helpers,
 * so the links and commands are unit-tested. */

export const MCP_SERVER_NAME = 'pocketman'

export function mcpUrlFor(origin: string): string {
  return origin.replace(/\/+$/, '') + '/mcp'
}

/** Only same-site paths may be used as a post-login destination. */
export function safeNextPath(next: string | null | undefined): string | null {
  if (!next || !next.startsWith('/') || next.startsWith('//') || next.startsWith('/\\')) return null
  return next
}

function base64(text: string): string {
  // btoa needs latin-1; URLs are ASCII, but be safe
  return btoa(unescape(encodeURIComponent(text)))
}

/** One-click install in Cursor (opens the app and asks to add the server). */
export function cursorInstallLink(mcpUrl: string): string {
  const config = base64(JSON.stringify({ url: mcpUrl }))
  return `cursor://anysphere.cursor-deeplink/mcp/install?name=${MCP_SERVER_NAME}&config=${encodeURIComponent(config)}`
}

export function claudeCodeCommand(mcpUrl: string): string {
  return `claude mcp add --transport http ${MCP_SERVER_NAME} ${mcpUrl}`
}

export function geminiCliCommand(mcpUrl: string): string {
  return `gemini mcp add --transport http ${MCP_SERVER_NAME} ${mcpUrl}`
}

export function vscodeCommand(mcpUrl: string): string {
  return `code --add-mcp '${JSON.stringify({ name: MCP_SERVER_NAME, type: 'http', url: mcpUrl })}'`
}

/** The usual mcp.json / settings entry for clients configured by file. */
export function genericJsonConfig(mcpUrl: string, token?: string): string {
  const server: Record<string, unknown> = { type: 'http', url: mcpUrl }
  if (token) server.headers = { Authorization: `Bearer ${token}` }
  return JSON.stringify({ mcpServers: { [MCP_SERVER_NAME]: server } }, null, 2)
}

export type AiClientId = 'claude' | 'chatgpt' | 'gemini' | 'gemini-cli' | 'claude-code' | 'cursor' | 'vscode' | 'other'

export interface AiClientGuide {
  id: AiClientId
  name: string
  /** Steps in plain words; {url} is replaced by the MCP address in the UI. */
  steps: string[]
  /** A button that takes the user straight to the right place. */
  action?: { label: string; href: (mcpUrl: string) => string }
  /** A command or config to copy. */
  snippet?: (mcpUrl: string) => string
}

export const AI_CLIENTS: AiClientGuide[] = [
  {
    id: 'claude',
    name: 'Claude',
    steps: [
      'Open Claude’s Connectors settings (button below) and choose “Add custom connector”.',
      'Name it Pocketman and paste the address above.',
      'Press Connect, sign in to Pocketman and press Allow.',
    ],
    action: { label: 'Open Claude connectors', href: () => 'https://claude.ai/settings/connectors' },
  },
  {
    id: 'chatgpt',
    name: 'ChatGPT',
    steps: [
      'In ChatGPT open Settings → Apps & Connectors → Advanced and turn on Developer mode.',
      'Create a new connector, name it Pocketman, paste the address above and pick OAuth.',
      'Sign in to Pocketman when asked and press Allow.',
    ],
    action: { label: 'Open ChatGPT settings', href: () => 'https://chatgpt.com/#settings/Connectors' },
  },
  {
    id: 'gemini',
    name: 'Gemini',
    steps: [
      'On a computer, open Gemini (button below) and go to Settings → Connected Apps.',
      'Under Custom apps, paste the address above and press Next.',
      'Sign in to Pocketman and press Allow. It then works in the Gemini phone app too.',
      'For now Google offers custom apps only to personal accounts of people 18+ in the US, in English.',
    ],
    action: { label: 'Open Gemini', href: () => 'https://gemini.google.com/' },
  },
  {
    id: 'gemini-cli',
    name: 'Gemini CLI',
    steps: ['Run this command in a terminal.', 'In Gemini CLI type /mcp auth pocketman and sign in.'],
    snippet: geminiCliCommand,
  },
  {
    id: 'claude-code',
    name: 'Claude Code',
    steps: ['Run this command in a terminal.', 'In Claude Code type /mcp, choose pocketman and sign in.'],
    snippet: claudeCodeCommand,
  },
  {
    id: 'cursor',
    name: 'Cursor',
    steps: ['Press the button: Cursor opens and asks to add Pocketman.', 'Press Install, then sign in when Cursor asks.'],
    action: { label: 'Add to Cursor', href: cursorInstallLink },
  },
  {
    id: 'vscode',
    name: 'VS Code',
    steps: [
      'Run this command, or use “MCP: Add Server” → HTTP and paste the address above.',
      'Start the server from the MCP list and sign in when asked.',
    ],
    snippet: vscodeCommand,
  },
  {
    id: 'other',
    name: 'Other apps',
    steps: [
      'Any app that supports MCP works: add a remote (HTTP) server with the address above.',
      'If the app can’t sign in by itself, create a personal token below and send it as a Bearer token.',
    ],
    snippet: (url) => genericJsonConfig(url),
  },
]

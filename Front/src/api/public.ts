import { apiClient } from './client'

export interface Contact {
  email: string | null
  support_url: string | null
}

/** Where /privacy and /terms send people (no sign-in needed). */
export async function getContact(): Promise<Contact> {
  const res = await apiClient.get('/public/contact')
  return res.data
}

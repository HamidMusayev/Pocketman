import { fireEvent, screen, waitFor } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { renderWithProviders } from '../test-utils'
import { AccountSecurity } from './AccountSecurity'
import { PrivacyPolicy, TermsOfUse } from './Legal'

const mocks = vi.hoisted(() => ({
  getContact: vi.fn(),
  deleteAccount: vi.fn(),
}))

vi.mock('../api/public', () => ({ getContact: mocks.getContact }))
vi.mock('../api/auth', () => ({
  changePassword: vi.fn(),
  changeUsername: vi.fn(),
  logoutAll: vi.fn(),
  deleteAccount: mocks.deleteAccount,
}))

beforeEach(() => {
  mocks.getContact.mockReset()
  mocks.deleteAccount.mockReset()
})

describe('legal pages', () => {
  it('privacy policy shows the contact email when one is set', async () => {
    mocks.getContact.mockResolvedValue({ email: 'help@example.com', support_url: 'https://example.com/issues' })
    renderWithProviders(<PrivacyPolicy />, { route: '/privacy' })
    expect(screen.getByRole('heading', { name: 'Privacy policy' })).toBeInTheDocument()
    expect(screen.getByRole('heading', { name: 'Who else sees it' })).toBeInTheDocument()
    expect(await screen.findByRole('link', { name: 'help@example.com' })).toHaveAttribute(
      'href',
      'mailto:help@example.com',
    )
  })

  it('terms fall back to the support link without an email', async () => {
    mocks.getContact.mockResolvedValue({ email: null, support_url: 'https://example.com/issues' })
    renderWithProviders(<TermsOfUse />, { route: '/terms' })
    expect(screen.getByRole('heading', { name: 'Terms of use' })).toBeInTheDocument()
    expect(await screen.findByRole('link', { name: 'https://example.com/issues' })).toBeInTheDocument()
  })
})

describe('delete account', () => {
  it('asks for DELETE and the password before deleting', async () => {
    mocks.deleteAccount.mockResolvedValue(undefined)
    renderWithProviders(<AccountSecurity />)
    fireEvent.click(screen.getByRole('button', { name: /Delete account/ }))
    fireEvent.click(screen.getByRole('button', { name: 'Delete my account' }))
    expect(await screen.findByText('Type DELETE to confirm.')).toBeInTheDocument()
    expect(mocks.deleteAccount).not.toHaveBeenCalled()

    fireEvent.change(screen.getByLabelText('Type DELETE to confirm'), { target: { value: 'delete' } })
    fireEvent.change(screen.getByLabelText('Password'), { target: { value: 'secret123' } })
    fireEvent.click(screen.getByRole('button', { name: 'Delete my account' }))
    await waitFor(() => expect(mocks.deleteAccount).toHaveBeenCalledWith('secret123'))
  })
})

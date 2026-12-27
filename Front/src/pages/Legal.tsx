import { useEffect, useState, type ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { getContact, type Contact } from '../api/public'
import { AuthCardHeader } from '../auth/AuthCardHeader'
import '../components/aiConnect.css'
import './legal.css'

export const LEGAL_UPDATED = '27 December 2026'

function useContact(): Contact | null {
  const [contact, setContact] = useState<Contact | null>(null)
  useEffect(() => {
    let live = true
    getContact()
      .then((c) => live && setContact(c))
      .catch(() => live && setContact(null))
    return () => {
      live = false
    }
  }, [])
  return contact
}

function ContactLine({ contact }: { contact: Contact | null }) {
  if (contact?.email) {
    return (
      <>
        email <a href={`mailto:${contact.email}`}>{contact.email}</a>
        {contact.support_url && (
          <>
            {' '}
            or open an issue at <a href={contact.support_url}>{contact.support_url}</a>
          </>
        )}
      </>
    )
  }
  if (contact?.support_url) {
    return (
      <>
        open an issue at <a href={contact.support_url}>{contact.support_url}</a>
      </>
    )
  }
  return <>use the contact details on the project page</>
}

function LegalPage({ title, children }: { title: string; children: ReactNode }) {
  return (
    <div className="ai-page legal-page">
      <AuthCardHeader />
      <h1>{title}</h1>
      <p className="legal-updated">Last updated: {LEGAL_UPDATED}</p>
      {children}
      <p className="ai-note legal-links">
        <Link to="/privacy">Privacy policy</Link> · <Link to="/terms">Terms of use</Link> ·{' '}
        <Link to="/ai">AI assistants</Link> · <Link to="/">Pocketman</Link>
      </p>
    </div>
  )
}

/** Public page (/privacy). */
export function PrivacyPolicy() {
  const contact = useContact()
  const host = window.location.host
  return (
    <LegalPage title="Privacy policy">
      <p>
        Pocketman is a personal finance tracker. This policy explains what the Pocketman service at{' '}
        <strong>{host}</strong> keeps about you, why, who else sees it, and how to remove it. Pocketman only keeps
        records that you enter; it never connects to your bank and never moves real money.
      </p>

      <h2>What we keep</h2>
      <ul>
        <li>
          <strong>Your account:</strong> your username and a one-way hash of your password (we can't read the
          password).
        </li>
        <li>
          <strong>What you enter:</strong> transactions (amount, date, description, note, tags), categories and
          budgets, accounts and their balances, planned and recurring items, savings goals, and your settings
          (theme, accent colour, currency symbol). Files you import (CSV or Money Manager backups) are read into
          these records; the files themselves are not kept.
        </li>
        <li>
          <strong>AI assistant connections:</strong> when you connect Claude, ChatGPT, Gemini or another app, we
          keep the app's name, the address it returns you to, the access you chose (view-only or full), when it
          was created, last used and expires, and a hash of its access token. Personal tokens you create are kept the
          same way.
        </li>
        <li>
          <strong>In your browser:</strong> your sign-in token and username are saved in the browser's local
          storage so you stay signed in. We use no tracking cookies, no analytics and no advertising.
        </li>
        <li>
          <strong>Technical data:</strong> to stop password guessing, the server briefly keeps a count of sign-in
          attempts per username and per IP address in memory. The web server may also log requests (time,
          address requested, IP address) for security and troubleshooting.
        </li>
      </ul>

      <h2>Why we use it</h2>
      <p>
        Only to run Pocketman for you: to sign you in, show and calculate your finances, and answer the AI
        assistants you connect. We don't sell your data, use it for advertising, or build profiles of you.
      </p>

      <h2>Who else sees it</h2>
      <ul>
        <li>
          <strong>AI assistants you connect.</strong> When you ask an assistant such as Claude, ChatGPT or Gemini
          about your money, Pocketman sends it the data its request needs (for example this month's totals or a
          list of transactions). That provider then handles it under its own privacy policy. You choose view-only
          or full access when you connect, and you can disconnect any app in Settings → AI assistants.
        </li>
        <li>
          <strong>Fonts.</strong> The app loads its fonts from Google Fonts, so Google receives your IP address
          when a page loads.
        </li>
        <li>
          <strong>Hosting.</strong> Your data is stored on the server that runs this Pocketman service.
        </li>
        <li>
          <strong>The law.</strong> We would disclose data only if legally required to.
        </li>
      </ul>

      <h2>How long we keep it</h2>
      <p>
        Your records stay until you delete them or your account. AI assistant access expires on its own (access
        tokens after an hour, sign-ins after 30 days without use) and stops at once when you disconnect. Deleting
        your account in <strong>Settings → Security → Delete account</strong> removes your account and every record
        in it straight away. If the server keeps backups, deleted data can remain in them until they are replaced.
      </p>

      <h2>Your choices</h2>
      <ul>
        <li>See and edit everything you entered in the app.</li>
        <li>Export your transactions as CSV in Settings.</li>
        <li>Disconnect AI assistants and revoke tokens in Settings → AI assistants.</li>
        <li>Delete your account and all its data in Settings → Security.</li>
      </ul>

      <h2>Security</h2>
      <p>
        Traffic is encrypted with HTTPS, passwords and tokens are stored only as hashes, every request is checked
        against the signed-in account, and AI assistants sign in with OAuth so they never see your password.
      </p>

      <h2>Children</h2>
      <p>Pocketman is not meant for children under 13, and we don't knowingly keep data about them.</p>

      <h2>Changes and contact</h2>
      <p>
        If this policy changes, we'll update the date at the top. For questions or requests about your data,{' '}
        <ContactLine contact={contact} />.
      </p>
    </LegalPage>
  )
}

/** Public page (/terms). */
export function TermsOfUse() {
  const contact = useContact()
  return (
    <LegalPage title="Terms of use">
      <p>By creating an account or using Pocketman, including through an AI assistant, you agree to these terms.</p>

      <h2>What Pocketman is</h2>
      <p>
        A tool for keeping your own records of income, expenses, budgets, planned payments and savings goals.
        Pocketman doesn't connect to banks, doesn't move money and doesn't give financial, tax or legal advice.
        Figures, forecasts and anything an AI assistant tells you from your data are only as accurate as the
        records you keep, so check them before you rely on them.
      </p>

      <h2>Your account</h2>
      <ul>
        <li>Keep your password safe; you're responsible for what happens in your account.</li>
        <li>You own the records you enter. You can export them, and delete them or your whole account, at any time.</li>
        <li>
          AI assistants you connect act with the access you gave them. Read what an assistant is about to change
          before you approve it, and disconnect any app you no longer use.
        </li>
      </ul>

      <h2>Fair use</h2>
      <p>
        Don't try to get into other people's accounts, break or overload the service, get around its limits, or use
        it for anything unlawful. We may suspend accounts that do.
      </p>

      <h2>The service</h2>
      <p>
        Pocketman is provided free of charge and "as is", without warranties. We work to keep it running and your
        data safe, but we can't promise it will always be available or error-free, and we aren't liable for losses
        that come from using it, to the extent the law allows. Keep your own export if the records matter to you.
        We may change or stop the service; if we plan to stop it, we'll try to give you time to export your data.
      </p>

      <h2>Changes and contact</h2>
      <p>
        If these terms change, we'll update the date at the top; using Pocketman after that means you accept the
        new terms. Questions: <ContactLine contact={contact} />.
      </p>
    </LegalPage>
  )
}

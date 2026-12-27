import { Navigate, Route, Routes } from 'react-router-dom'
import { LoginRoute, ProtectedRoute, RegisterRoute, RootRedirect } from './auth/guards'
import { Login } from './auth/Login'
import { OAuthConsent } from './auth/OAuthConsent'
import { Register } from './auth/Register'
import { Layout } from './components/Layout'
import { Accounts } from './pages/Accounts'
import { AiAssistants } from './pages/AiAssistants'
import { Budget } from './pages/Budget'
import { Charts } from './pages/Charts'
import { PrivacyPolicy, TermsOfUse } from './pages/Legal'
import { Overview } from './pages/Overview'
import { Report } from './pages/Report'
import { SettingsPage } from './pages/Settings'

function App() {
  return (
    <Routes>
      <Route path="/" element={<RootRedirect />} />
      <Route
        path="/register"
        element={
          <RegisterRoute>
            <Register />
          </RegisterRoute>
        }
      />
      <Route
        path="/login"
        element={
          <LoginRoute>
            <Login />
          </LoginRoute>
        }
      />

      {/* AI assistants: public how-to page and the OAuth consent screen */}
      <Route path="/ai" element={<AiAssistants />} />
      <Route path="/privacy" element={<PrivacyPolicy />} />
      <Route path="/terms" element={<TermsOfUse />} />
      <Route path="/oauth/authorize" element={<OAuthConsent />} />

      <Route
        element={
          <ProtectedRoute>
            <Layout />
          </ProtectedRoute>
        }
      >
        <Route path="/overview" element={<Overview />} />
        <Route path="/charts" element={<Charts />} />
        <Route path="/budget" element={<Budget />} />
        <Route path="/accounts" element={<Accounts />} />
        <Route path="/report" element={<Report />} />
        <Route path="/settings" element={<SettingsPage />} />
        <Route path="/settings/ai" element={<Navigate to="/settings#ai" replace />} />
        {/* old addresses from before Budget absorbed these two tabs */}
        <Route path="/categories" element={<Navigate to="/budget" replace />} />
        <Route path="/recurring" element={<Navigate to="/budget" replace />} />
      </Route>

      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  )
}

export default App

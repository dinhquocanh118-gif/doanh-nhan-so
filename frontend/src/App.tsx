import { HashRouter, Navigate, Outlet, Route, Routes } from 'react-router-dom'
import { AuthProvider, useAuth } from './auth'
import { Layout } from './components/Layout'
import { AdminPage } from './pages/AdminPage'
import { ImportPage } from './pages/ImportPage'
import { LoginPage } from './pages/LoginPage'
import { OrgPage } from './pages/OrgPage'
import { ProfilePage } from './pages/ProfilePage'
import { PublicPage } from './pages/PublicPage'
import { SharePage } from './pages/SharePage'
import { ToastProvider } from './toast'

function Protected() {
  const { token } = useAuth()
  return token ? <Outlet /> : <Navigate to="/login" replace />
}

export default function App() {
  return (
    <HashRouter>
      <AuthProvider>
        <ToastProvider>
          <Routes>
            <Route path="/p/:shareId" element={<PublicPage />} />
            <Route path="/login" element={<LoginPage />} />
            <Route element={<Protected />}>
              <Route element={<Layout />}>
                <Route index element={<ProfilePage />} />
                <Route path="share" element={<SharePage />} />
                <Route path="import" element={<ImportPage />} />
                <Route path="org" element={<OrgPage />} />
                <Route path="admin" element={<AdminPage />} />
              </Route>
            </Route>
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </ToastProvider>
      </AuthProvider>
    </HashRouter>
  )
}

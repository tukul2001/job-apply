import { Suspense, lazy } from 'react'
import { Routes, Route, Navigate } from 'react-router-dom'
import { useAuth } from './hooks/useAuth'
import { AuthProvider } from './contexts/AuthContext'
import Layout from './components/Layout'
import Login from './pages/Login'
import Register from './pages/Register'
import ProtectedRoute from './components/ProtectedRoute'
import ErrorBoundary from './components/ErrorBoundary'

// Lazy-loaded pages using React.lazy() and Suspense
const Dashboard = lazy(() => import('./pages/Dashboard'))
const Profile = lazy(() => import('./pages/Profile'))
const Resumes = lazy(() => import('./pages/Resumes'))
const Jobs = lazy(() => import('./pages/Jobs'))
const JobDetail = lazy(() => import('./pages/JobDetail'))
const Applications = lazy(() => import('./pages/Applications'))
const Interview = lazy(() => import('./pages/Interview'))
const Assistant = lazy(() => import('./pages/Assistant'))
const Analytics = lazy(() => import('./pages/Analytics'))
const Settings = lazy(() => import('./pages/Settings'))
const CompanyIntelligence = lazy(() => import('./pages/CompanyIntelligence'))
const Companies = lazy(() => import('./pages/Companies'))
const CompanyDetail = lazy(() => import('./pages/CompanyDetail'))
const Contacts = lazy(() => import('./pages/Contacts'))
const ContactDetail = lazy(() => import('./pages/ContactDetail'))
const Outreach = lazy(() => import('./pages/Outreach'))
const ResearchJobs = lazy(() => import('./pages/ResearchJobs'))

// Loading fallback component
function LoadingSpinner() {
  return (
    <div className="min-h-screen flex items-center justify-center">
      <div className="animate-spin rounded-full h-12 w-12 border-4 border-primary-500 border-t-transparent" />
    </div>
  )
}

// Route wrapper: plain <Route> elements only — react-router requires
// Route elements (or Fragments) as direct children of <Routes>.
// Custom wrapper components break route matching. Lazy pages are
// covered by the <Suspense> that wraps <Routes> below.

function AppRoutes() {
  const { isAuthenticated, loading } = useAuth()

  if (loading) {
    return <LoadingSpinner />
  }

  return (
    <Routes>
      <Route path="/login" element={isAuthenticated ? <Navigate to="/" replace /> : <Login />} />
      <Route path="/register" element={isAuthenticated ? <Navigate to="/" replace /> : <Register />} />
      <Route
        path="/*"
        element={
          <ProtectedRoute>
            <ErrorBoundary>
              <Layout>
                <Suspense fallback={<LoadingSpinner />}>
                  <Routes>
                    <Route path="/" element={<Dashboard />} />
                    <Route path="/profile" element={<Profile />} />
                    <Route path="/resumes" element={<Resumes />} />
                    <Route path="/jobs" element={<Jobs />} />
                    <Route path="/jobs/:id" element={<JobDetail />} />
                    <Route path="/applications" element={<Applications />} />
                    <Route path="/interview" element={<Interview />} />
                    <Route path="/assistant" element={<Assistant />} />
                    <Route path="/analytics" element={<Analytics />} />
                    <Route path="/settings" element={<Settings />} />
                    {/* Company Intelligence Routes */}
                    <Route path="/company-intelligence" element={<CompanyIntelligence />} />
                    <Route path="/company-intelligence/companies" element={<Companies />} />
                    <Route path="/company-intelligence/companies/new" element={<CompanyDetail />} />
                    <Route path="/company-intelligence/companies/:id" element={<CompanyDetail />} />
                    <Route path="/company-intelligence/companies/:id/edit" element={<CompanyDetail />} />
                    <Route path="/company-intelligence/contacts" element={<Contacts />} />
                    <Route path="/company-intelligence/contacts/:id" element={<ContactDetail />} />
                    <Route path="/company-intelligence/outreach" element={<Outreach />} />
                    <Route path="/company-intelligence/research" element={<ResearchJobs />} />
                    <Route path="/company-intelligence/research/:id" element={<ResearchJobs />} />
                  </Routes>
                </Suspense>
              </Layout>
            </ErrorBoundary>
          </ProtectedRoute>
        }
      />
    </Routes>
  )
}

function App() {
  return (
    <AuthProvider>
      <AppRoutes />
    </AuthProvider>
  )
}

export default App
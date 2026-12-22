import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import { SessionProvider } from './state/session'
import { ToastProvider } from './state/toast'
import { ScrollToTop } from './components/layout/ScrollToTop'
import { PublicLayout } from './components/layout/PublicLayout'
import { CompanyLayout } from './components/layout/CompanyLayout'
import { HomePage } from './pages/HomePage'
import { EventsPage } from './pages/EventsPage'
import { EventDetailPage } from './pages/EventDetailPage'
import { AuthPage } from './pages/AuthPage'
import { AuthCallbackPage } from './pages/AuthCallbackPage'
import { ProfileCompletionPage } from './pages/ProfileCompletionPage'
import { ClientPage } from './pages/ClientPage'
import { TicketPage } from './pages/TicketPage'
import { AccountProfilePage } from './pages/AccountProfilePage'
import { PublicProfilePage } from './pages/PublicProfilePage'
import { NotFoundPage } from './pages/NotFoundPage'
import { CompanyDashboardPage } from './pages/company/CompanyDashboardPage'
import { CompanyEventsPage } from './pages/company/CompanyEventsPage'
import { CreateEventPage } from './pages/company/CreateEventPage'
import { CompanyEventPage } from './pages/company/CompanyEventPage'
import { CompanyBookingsPage } from './pages/company/CompanyBookingsPage'
import { CompanyFinancePage } from './pages/company/CompanyFinancePage'

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      retry: 1,
      refetchOnWindowFocus: false,
      staleTime: 20_000,
    },
    mutations: {
      retry: 0,
    },
  },
})

export default function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <SessionProvider>
        <ToastProvider>
          <BrowserRouter>
            <ScrollToTop />
            <Routes>
              <Route element={<PublicLayout />}>
                <Route index element={<HomePage />} />
                <Route path="eventos" element={<EventsPage />} />
                <Route path="eventos/:eventId" element={<EventDetailPage />} />
                <Route path="ingresar" element={<AuthPage />} />
                <Route path="auth/callback" element={<AuthCallbackPage />} />
                <Route path="completar-perfil" element={<ProfileCompletionPage />} />
                <Route path="panel" element={<ClientPage />} />
                <Route path="perfil" element={<AccountProfilePage />} />
                <Route path="perfiles/:userId" element={<PublicProfilePage />} />
                <Route path="tiquete/:bookingId" element={<TicketPage />} />
                <Route path="*" element={<NotFoundPage />} />
              </Route>
              <Route path="empresa" element={<CompanyLayout />}>
                <Route index element={<CompanyDashboardPage />} />
                <Route path="eventos" element={<CompanyEventsPage />} />
                <Route path="eventos/nuevo" element={<CreateEventPage />} />
                <Route path="eventos/:eventId" element={<CompanyEventPage />} />
                <Route path="reservas" element={<CompanyBookingsPage />} />
                <Route path="finanzas" element={<CompanyFinancePage />} />
                <Route path="perfil" element={<AccountProfilePage />} />
                <Route path="*" element={<Navigate to="/empresa" replace />} />
              </Route>
            </Routes>
          </BrowserRouter>
        </ToastProvider>
      </SessionProvider>
    </QueryClientProvider>
  )
}

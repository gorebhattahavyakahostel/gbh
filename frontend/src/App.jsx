import React, { Suspense, lazy } from 'react';
import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import { AuthProvider, useAuth } from './context/AuthContext';
import { ThemeProvider } from './context/ThemeContext';
import DashboardLayout from './layouts/DashboardLayout';
import SeoManager from './components/common/SeoManager';

// Eagerly loaded landing & login pages for instant first paint
import PublicHome from './pages/auth/PublicHome';
import Login from './pages/auth/Login';

// Lazy-loaded secondary auth pages
const ActivateAccount = lazy(() => import('./pages/auth/ActivateAccount'));
const StudentForgotPassword = lazy(() => import('./pages/auth/StudentForgotPassword'));
const MessRecovery = lazy(() => import('./pages/auth/MessRecovery'));

// Lazy-loaded Student Pages
const StudentDashboard = lazy(() => import('./pages/student/StudentDashboard'));
const StudentProfile = lazy(() => import('./pages/student/StudentProfile'));
const ApplyReduction = lazy(() => import('./pages/student/ApplyReduction'));
const ReductionHistory = lazy(() => import('./pages/student/ReductionHistory'));
const MyBill = lazy(() => import('./pages/student/MyBill'));
const StudentAdminInfo = lazy(() => import('./pages/student/StudentAdminInfo'));
const StudentFeedback = lazy(() => import('./pages/student/StudentFeedback'));

// Lazy-loaded Mess Representative Pages
const MessDashboard = lazy(() => import('./pages/mess/MessDashboard'));
const StudentManagement = lazy(() => import('./pages/mess/StudentManagement'));
const ReductionManagement = lazy(() => import('./pages/mess/ReductionManagement'));
const MonthlyExpenses = lazy(() => import('./pages/mess/MonthlyExpenses'));
const MessReports = lazy(() => import('./pages/mess/MessReports'));
const MessRotation = lazy(() => import('./pages/mess/MessRotation'));
const MessBillSplit = lazy(() => import('./pages/mess/MessBillSplit'));

// Lazy-loaded Admin Pages
const AdminDashboard = lazy(() => import('./pages/admin/AdminDashboard'));
const AdminStudents = lazy(() => import('./pages/admin/AdminStudents'));
const AdminRooms = lazy(() => import('./pages/admin/AdminRooms'));
const AdminMessAccounts = lazy(() => import('./pages/admin/AdminMessAccounts'));
const AdminRotation = lazy(() => import('./pages/admin/AdminRotation'));
const AdminReductions = lazy(() => import('./pages/admin/AdminReductions'));
const AdminExpenses = lazy(() => import('./pages/admin/AdminExpenses'));
const AdminReports = lazy(() => import('./pages/admin/AdminReports'));
const AdminBillSplit = lazy(() => import('./pages/admin/AdminBillSplit'));
const AdminAuditLogs = lazy(() => import('./pages/admin/AdminAuditLogs'));
const AdminSettings = lazy(() => import('./pages/admin/AdminSettings'));
const AdminManagement = lazy(() => import('./pages/admin/AdminManagement'));
const AdminStorage = lazy(() => import('./pages/admin/AdminStorage'));
const AdminFeedback = lazy(() => import('./pages/admin/AdminFeedback'));

// Lazy-loaded Common Pages
const NotificationsPage = lazy(() => import('./pages/common/NotificationsPage'));

const PageLoader = () => (
  <div className="min-h-[60vh] flex items-center justify-center">
    <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-blue-600"></div>
  </div>
);

function ProtectedRoute({ children, allowedRoles }) {
  const { user, loading } = useAuth();

  if (loading) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-slate-50 dark:bg-slate-950">
        <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-blue-600"></div>
      </div>
    );
  }

  if (!user) {
    return <Navigate to="/login" replace />;
  }

  if (allowedRoles && !allowedRoles.includes(user.role)) {
    if (user.role === 'admin') return <Navigate to="/admin/dashboard" replace />;
    if (user.role === 'mess_representative') return <Navigate to="/mess/dashboard" replace />;
    return <Navigate to="/student/dashboard" replace />;
  }

  return <DashboardLayout>{children}</DashboardLayout>;
}

function RootRedirect() {
  const { user, loading } = useAuth();
  if (loading) return null;
  if (!user) return <PublicHome />;
  if (user.role === 'admin') return <Navigate to="/admin/dashboard" replace />;
  if (user.role === 'mess_representative') return <Navigate to="/mess/dashboard" replace />;
  return <Navigate to="/student/dashboard" replace />;
}

export default function App() {
  return (
    <ThemeProvider>
      <AuthProvider>
        <BrowserRouter>
          <SeoManager />
          <Suspense fallback={<PageLoader />}>
            <Routes>
            {/* Public Home & Auth Routes */}
            <Route path="/" element={<RootRedirect />} />
            <Route path="/login" element={<Login />} />
            <Route path="/activate" element={<ActivateAccount />} />
            <Route path="/forgot-password" element={<StudentForgotPassword />} />
            <Route path="/mess-recovery" element={<MessRecovery />} />

            {/* Student Portal */}
            <Route
              path="/student/dashboard"
              element={
                <ProtectedRoute allowedRoles={['student']}>
                  <StudentDashboard />
                </ProtectedRoute>
              }
            />
            <Route
              path="/student/profile"
              element={
                <ProtectedRoute allowedRoles={['student']}>
                  <StudentProfile />
                </ProtectedRoute>
              }
            />
            <Route
              path="/student/apply-reduction"
              element={
                <ProtectedRoute allowedRoles={['student']}>
                  <ApplyReduction />
                </ProtectedRoute>
              }
            />
            <Route
              path="/student/reductions"
              element={
                <ProtectedRoute allowedRoles={['student']}>
                  <ReductionHistory />
                </ProtectedRoute>
              }
            />
            <Route
              path="/student/my-bills"
              element={
                <ProtectedRoute allowedRoles={['student']}>
                  <MyBill />
                </ProtectedRoute>
              }
            />
            <Route
              path="/student/admin-info"
              element={
                <ProtectedRoute allowedRoles={['student', 'mess_representative', 'admin']}>
                  <StudentAdminInfo />
                </ProtectedRoute>
              }
            />
            <Route
              path="/student/feedback"
              element={
                <ProtectedRoute allowedRoles={['student', 'mess_representative', 'admin']}>
                  <StudentFeedback />
                </ProtectedRoute>
              }
            />

            {/* Mess Portal */}
            <Route
              path="/mess/dashboard"
              element={
                <ProtectedRoute allowedRoles={['mess_representative', 'admin']}>
                  <MessDashboard />
                </ProtectedRoute>
              }
            />
            <Route
              path="/mess/students"
              element={
                <ProtectedRoute allowedRoles={['mess_representative', 'admin']}>
                  <StudentManagement />
                </ProtectedRoute>
              }
            />
            <Route
              path="/mess/reductions"
              element={
                <ProtectedRoute allowedRoles={['mess_representative', 'admin']}>
                  <ReductionManagement />
                </ProtectedRoute>
              }
            />
            <Route
              path="/mess/expenses"
              element={
                <ProtectedRoute allowedRoles={['mess_representative', 'admin']}>
                  <MonthlyExpenses />
                </ProtectedRoute>
              }
            />
            <Route
              path="/mess/expense-history"
              element={
                <ProtectedRoute allowedRoles={['mess_representative', 'admin']}>
                  <MonthlyExpenses initialTab="history" />
                </ProtectedRoute>
              }
            />
            <Route
              path="/mess/bill-split"
              element={
                <ProtectedRoute allowedRoles={['mess_representative', 'admin']}>
                  <MessBillSplit />
                </ProtectedRoute>
              }
            />
            <Route
              path="/mess/reports"
              element={
                <ProtectedRoute allowedRoles={['mess_representative', 'admin']}>
                  <MessReports />
                </ProtectedRoute>
              }
            />
            <Route
              path="/mess/rotation"
              element={
                <ProtectedRoute allowedRoles={['mess_representative', 'admin']}>
                  <MessRotation />
                </ProtectedRoute>
              }
            />

            {/* Admin Portal */}
            <Route
              path="/admin/dashboard"
              element={
                <ProtectedRoute allowedRoles={['admin']}>
                  <AdminDashboard />
                </ProtectedRoute>
              }
            />
            <Route
              path="/admin/students"
              element={
                <ProtectedRoute allowedRoles={['admin']}>
                  <AdminStudents />
                </ProtectedRoute>
              }
            />
            <Route
              path="/admin/rooms"
              element={
                <ProtectedRoute allowedRoles={['admin']}>
                  <AdminRooms />
                </ProtectedRoute>
              }
            />
            <Route
              path="/admin/mess-accounts"
              element={
                <ProtectedRoute allowedRoles={['admin']}>
                  <AdminMessAccounts />
                </ProtectedRoute>
              }
            />
            <Route
              path="/admin/rotation"
              element={
                <ProtectedRoute allowedRoles={['admin']}>
                  <AdminRotation />
                </ProtectedRoute>
              }
            />
            <Route
              path="/admin/reductions"
              element={
                <ProtectedRoute allowedRoles={['admin']}>
                  <AdminReductions />
                </ProtectedRoute>
              }
            />
            <Route
              path="/admin/expenses"
              element={
                <ProtectedRoute allowedRoles={['admin']}>
                  <AdminExpenses />
                </ProtectedRoute>
              }
            />
            <Route
              path="/admin/expense-history"
              element={
                <ProtectedRoute allowedRoles={['admin']}>
                  <AdminExpenses initialTab="history" />
                </ProtectedRoute>
              }
            />
            <Route
              path="/admin/bill-split"
              element={
                <ProtectedRoute allowedRoles={['admin']}>
                  <AdminBillSplit />
                </ProtectedRoute>
              }
            />
            <Route
              path="/admin/reports"
              element={
                <ProtectedRoute allowedRoles={['admin']}>
                  <AdminReports />
                </ProtectedRoute>
              }
            />
            <Route
              path="/admin/audit-logs"
              element={
                <ProtectedRoute allowedRoles={['admin']}>
                  <AdminAuditLogs />
                </ProtectedRoute>
              }
            />
            <Route
              path="/admin/settings"
              element={
                <ProtectedRoute allowedRoles={['admin']}>
                  <AdminSettings />
                </ProtectedRoute>
              }
            />
            <Route
              path="/admin/admins"
              element={
                <ProtectedRoute allowedRoles={['admin']}>
                  <AdminManagement />
                </ProtectedRoute>
              }
            />
            <Route
              path="/admin/storage"
              element={
                <ProtectedRoute allowedRoles={['admin']}>
                  <AdminStorage />
                </ProtectedRoute>
              }
            />
            <Route
              path="/admin/feedback"
              element={
                <ProtectedRoute allowedRoles={['admin']}>
                  <AdminFeedback />
                </ProtectedRoute>
              }
            />

            {/* Common Authenticated Routes */}
            <Route
              path="/notifications"
              element={
                <ProtectedRoute allowedRoles={['student', 'mess_representative', 'admin']}>
                  <NotificationsPage />
                </ProtectedRoute>
              }
            />

            {/* Fallback Root */}
            <Route path="*" element={<Navigate to="/" replace />} />
            </Routes>
          </Suspense>
        </BrowserRouter>
      </AuthProvider>
    </ThemeProvider>
  );
}

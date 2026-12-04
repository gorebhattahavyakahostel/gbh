import React from 'react';
import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import { AuthProvider, useAuth } from './context/AuthContext';
import { ThemeProvider } from './context/ThemeContext';
import DashboardLayout from './layouts/DashboardLayout';
import SeoManager from './components/common/SeoManager';

// Auth & Public Pages
import PublicHome from './pages/auth/PublicHome';
import Login from './pages/auth/Login';
import ActivateAccount from './pages/auth/ActivateAccount';
import StudentForgotPassword from './pages/auth/StudentForgotPassword';
import MessRecovery from './pages/auth/MessRecovery';

// Student Pages
import StudentDashboard from './pages/student/StudentDashboard';
import StudentProfile from './pages/student/StudentProfile';
import ApplyReduction from './pages/student/ApplyReduction';
import ReductionHistory from './pages/student/ReductionHistory';
import MyBill from './pages/student/MyBill';
import StudentAdminInfo from './pages/student/StudentAdminInfo';
import StudentFeedback from './pages/student/StudentFeedback';

// Mess Representative Pages
import MessDashboard from './pages/mess/MessDashboard';
import StudentManagement from './pages/mess/StudentManagement';
import ReductionManagement from './pages/mess/ReductionManagement';
import MonthlyExpenses from './pages/mess/MonthlyExpenses';
import MessReports from './pages/mess/MessReports';
import MessRotation from './pages/mess/MessRotation';
import MessBillSplit from './pages/mess/MessBillSplit';

// Admin Pages
import AdminDashboard from './pages/admin/AdminDashboard';
import AdminStudents from './pages/admin/AdminStudents';
import AdminRooms from './pages/admin/AdminRooms';
import AdminMessAccounts from './pages/admin/AdminMessAccounts';
import AdminRotation from './pages/admin/AdminRotation';
import AdminReductions from './pages/admin/AdminReductions';
import AdminExpenses from './pages/admin/AdminExpenses';
import AdminReports from './pages/admin/AdminReports';
import AdminBillSplit from './pages/admin/AdminBillSplit';
import AdminAuditLogs from './pages/admin/AdminAuditLogs';
import AdminSettings from './pages/admin/AdminSettings';
import AdminManagement from './pages/admin/AdminManagement';
import AdminStorage from './pages/admin/AdminStorage';
import AdminFeedback from './pages/admin/AdminFeedback';

// Common Pages
import NotificationsPage from './pages/common/NotificationsPage';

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
        </BrowserRouter>
      </AuthProvider>
    </ThemeProvider>
  );
}

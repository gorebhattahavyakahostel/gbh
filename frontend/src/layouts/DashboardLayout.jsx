import React, { useState, useEffect } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import { 
  Building2, Users, FileText, Receipt, ArrowLeftRight, Bell, Settings, 
  LogOut, Sun, Moon, Menu, X, Shield, Calendar, UserCheck, CheckCircle2, AlertTriangle, Calculator,
  Lock, Unlock, Send, Loader2, UserPlus, Database, MessageSquare, Sparkles, Phone, Mail, MapPin, Clock
} from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { useTheme } from '../context/ThemeContext';
import api from '../api/client';
import AdminInfoModal from '../components/AdminInfoModal';
import FeedbackModal from '../components/FeedbackModal';

export default function DashboardLayout({ children }) {
  const { user, logout } = useAuth();
  const { theme, toggleTheme } = useTheme();
  const location = useLocation();
  const navigate = useNavigate();
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  // Modals state
  const [showAdminInfoModal, setShowAdminInfoModal] = useState(false);
  const [showFeedbackModal, setShowFeedbackModal] = useState(false);

  // Admin Lock & Send Expenses State
  const [isLocked, setIsLocked] = useState(false);
  const [isTogglingLock, setIsTogglingLock] = useState(false);
  const [isSendingExpenses, setIsSendingExpenses] = useState(false);
  const [adminFeedback, setAdminFeedback] = useState(null);

  const fetchLockStatus = async () => {
    if (user?.role !== 'admin') return;
    try {
      const res = await api.get('/reductions/lock-status');
      if (res.data.success) {
        setIsLocked(Boolean(res.data.data.is_locked));
      }
    } catch (e) {
      // ignore
    }
  };

  useEffect(() => {
    fetchLockStatus();
  }, [user?.role]);

  const handleToggleLock = async () => {
    setIsTogglingLock(true);
    setAdminFeedback(null);
    try {
      const res = await api.post('/reductions/toggle-lock');
      if (res.data.success) {
        const newLocked = Boolean(res.data.data.is_locked);
        setIsLocked(newLocked);
        setAdminFeedback({
          type: 'success',
          msg: newLocked
            ? 'Portal Locked: Student reductions & mess room expenses entry are now locked.'
            : 'Portal Unlocked: Student reductions & mess room expenses entry are now open.'
        });
        setTimeout(() => setAdminFeedback(null), 6000);
      }
    } catch (err) {
      setAdminFeedback({
        type: 'error',
        msg: err.response?.data?.error || 'Failed to toggle portal lock status.'
      });
    } finally {
      setIsTogglingLock(false);
    }
  };

  const handleSendExpenses = async () => {
    if (!window.confirm('Send monthly expenses statement and PDF bills to all students for the active billing period?')) {
      return;
    }
    setIsSendingExpenses(true);
    setAdminFeedback(null);
    try {
      const res = await api.post('/bills/send-expenses');
      if (res.data.success) {
        setAdminFeedback({
          type: 'success',
          msg: res.data.message || `Monthly expenses and PDF bills sent to ${res.data.data?.sent_count} students.`
        });
        setTimeout(() => setAdminFeedback(null), 8000);
      }
    } catch (err) {
      setAdminFeedback({
        type: 'error',
        msg: err.response?.data?.error || 'Failed to dispatch monthly expenses bills.'
      });
    } finally {
      setIsSendingExpenses(false);
    }
  };

  const handleLogout = async () => {
    await logout();
    navigate('/login');
  };

  // Build navigation items based strictly on verified user role
  let navItems = [];
  if (user?.role === 'student') {
    navItems = [
      { name: 'Dashboard', path: '/student/dashboard', icon: Building2 },
      { name: 'My Profile', path: '/student/profile', icon: UserCheck },
      { name: 'Apply Reduction', path: '/student/apply-reduction', icon: Calendar },
      { name: 'Reduction History', path: '/student/reductions', icon: FileText },
      { name: 'My Monthly Bill', path: '/student/my-bills', icon: Receipt },
      { name: 'Admin Info', path: '/student/admin-info', icon: Shield },
      { name: 'Feedback & Reports', path: '/student/feedback', icon: MessageSquare },
      { name: 'Notifications', path: '/notifications', icon: Bell },
    ];
  } else if (user?.role === 'mess_representative') {
    navItems = [
      { name: 'Mess Dashboard', path: '/mess/dashboard', icon: Building2 },
      { name: 'Student Management', path: '/mess/students', icon: Users },
      { name: 'Reduction Management', path: '/mess/reductions', icon: FileText },
      { name: 'Monthly Expenses', path: '/mess/expenses', icon: Receipt },
      { name: 'Bill Split Sheet', path: '/mess/bill-split', icon: Calculator },
      { name: 'Expense & PDF Reports', path: '/mess/reports', icon: FileText },
      { name: 'Mess Rotation & Handover', path: '/mess/rotation', icon: ArrowLeftRight },
      { name: 'Notifications', path: '/notifications', icon: Bell },
    ];
  } else if (user?.role === 'admin') {
    navItems = [
      { name: 'Admin Dashboard', path: '/admin/dashboard', icon: Building2 },
      { name: 'Students', path: '/admin/students', icon: Users },
      { name: 'Mess Rooms (19)', path: '/admin/rooms', icon: Building2 },
      { name: 'Mess Accounts', path: '/admin/mess-accounts', icon: Shield },
      { name: 'Mess Rotation & Handovers', path: '/admin/rotation', icon: ArrowLeftRight },
      { name: 'Reductions', path: '/admin/reductions', icon: FileText },
      { name: 'Monthly Expenses', path: '/admin/expenses', icon: Receipt },
      { name: 'Bill Split Sheet', path: '/admin/bill-split', icon: Calculator },
      { name: 'Reports & Exports', path: '/admin/reports', icon: FileText },
      { name: 'Audit Logs', path: '/admin/audit-logs', icon: Shield },
      { name: 'Admins', path: '/admin/admins', icon: UserPlus },
      { name: 'Storage & Management', path: '/admin/storage', icon: Database },
      { name: 'Feedback & Reports', path: '/admin/feedback', icon: MessageSquare },
      { name: 'Settings', path: '/admin/settings', icon: Settings },
      { name: 'Notifications', path: '/notifications', icon: Bell },
    ];
  }

  return (
    <div className="min-h-screen bg-slate-50 dark:bg-slate-950 flex flex-col transition-colors">
      {/* Persistent Top Application Notice Banner */}
      <div className="w-full bg-gradient-to-r from-amber-500 via-orange-500 to-indigo-600 text-white px-3 sm:px-6 py-2 text-xs flex flex-wrap items-center justify-between gap-2 shadow-xs z-30">
        <div className="flex items-center gap-2 flex-1 min-w-[260px]">
          <span className="p-1 bg-white/20 rounded-md shrink-0">
            <Sparkles className="w-3.5 h-3.5 text-amber-200" />
          </span>
          <p className="text-[11px] sm:text-xs leading-snug font-medium">
            <strong className="font-bold underline decoration-amber-200">System Notice:</strong> This website is currently under development and expenses and calculations may occasionally experience issues. If you have any problem or suggestions, please submit them via the feedback box so we can fix them!
          </p>
        </div>
        <button
          type="button"
          onClick={() => setShowFeedbackModal(true)}
          className="px-3 py-1 bg-white/20 hover:bg-white/30 text-white font-bold rounded-lg text-[11px] flex items-center gap-1.5 transition-all cursor-pointer backdrop-blur-xs shrink-0"
        >
          <MessageSquare className="w-3.5 h-3.5 text-amber-200" />
          <span>Feedback & Report Box</span>
        </button>
      </div>

      <div className="flex-1 flex flex-col md:flex-row min-h-0">
        {/* Mobile Header */}
        <div className="md:hidden flex items-center justify-between p-4 bg-white dark:bg-slate-900 border-b border-slate-200 dark:border-slate-800">
        <div className="flex items-center gap-2">
          <div className="w-8 h-8 rounded-lg bg-blue-600 flex items-center justify-center text-white font-bold text-lg">
            G
          </div>
          <span className="font-bold text-lg text-slate-900 dark:text-white">GBH</span>
        </div>
        <div className="flex items-center gap-2">
          {user?.role === 'admin' && (
            <div className="flex items-center gap-1.5 mr-1">
              {isLocked && (
                <button
                  type="button"
                  onClick={handleSendExpenses}
                  disabled={isSendingExpenses}
                  className="px-2 py-1 rounded-lg bg-blue-600 text-white text-[11px] font-bold flex items-center gap-1 shadow-xs cursor-pointer disabled:opacity-50"
                  title="Send Expenses"
                >
                  <Send className="w-3 h-3" />
                  <span>Send</span>
                </button>
              )}
              <button
                type="button"
                onClick={handleToggleLock}
                disabled={isTogglingLock}
                className={`px-2 py-1 rounded-lg border text-[11px] font-bold flex items-center gap-1 cursor-pointer ${
                  isLocked ? 'bg-rose-50 text-rose-700 border-rose-300' : 'bg-emerald-50 text-emerald-700 border-emerald-300'
                }`}
              >
                {isLocked ? <Lock className="w-3 h-3" /> : <Unlock className="w-3 h-3" />}
                <span>{isLocked ? 'Locked' : 'Open'}</span>
              </button>
            </div>
          )}
          <button
            onClick={toggleTheme}
            className="p-2 rounded-lg text-slate-600 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-800"
            aria-label="Toggle Theme"
          >
            {theme === 'dark' ? <Sun className="w-5 h-5 text-amber-400" /> : <Moon className="w-5 h-5" />}
          </button>
          <button
            onClick={() => setMobileMenuOpen(!mobileMenuOpen)}
            className="p-2 rounded-lg text-slate-600 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-800"
          >
            {mobileMenuOpen ? <X className="w-6 h-6" /> : <Menu className="w-6 h-6" />}
          </button>
        </div>
      </div>

      {/* Sidebar for Desktop */}
      <aside className={`fixed inset-y-0 left-0 z-50 w-64 bg-white dark:bg-slate-900 border-r border-slate-200 dark:border-slate-800 flex flex-col transition-transform md:translate-x-0 ${mobileMenuOpen ? 'translate-x-0' : '-translate-x-full'} md:static`}>
        {/* Brand Header */}
        <div className="p-6 border-b border-slate-200 dark:border-slate-800 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-xl bg-blue-600 flex items-center justify-center text-white font-black text-xl shadow-xs">
              G
            </div>
            <div>
              <h1 className="font-bold text-lg tracking-tight text-slate-900 dark:text-white">GBH</h1>
              <p className="text-xs text-slate-500 dark:text-slate-400 font-medium">Mess Management</p>
            </div>
          </div>
        </div>

        {/* Role & Active Room Banner */}
        <div className="px-4 py-3 mx-4 my-3 bg-slate-100 dark:bg-slate-800/60 rounded-xl border border-slate-200/60 dark:border-slate-700/60 text-xs">
          <div className="flex items-center justify-between font-semibold text-slate-700 dark:text-slate-300">
            <span className="capitalize">{user?.role?.replace('_', ' ')}</span>
            {user?.role === 'mess_representative' && (
              <span className={`px-2 py-0.5 rounded text-[11px] ${user?.is_active_room ? 'bg-emerald-100 text-emerald-800 dark:bg-emerald-900/60 dark:text-emerald-300' : 'bg-rose-100 text-rose-800'}`}>
                {user?.is_active_room ? `Room ${user?.assigned_room} (Active)` : `Room ${user?.assigned_room} (Inactive)`}
              </span>
            )}
          </div>
          {user?.active_room_number && (
            <p className="text-[11px] text-slate-500 dark:text-slate-400 mt-1">
              Active Mess: <strong>Room {user.active_room_number}</strong>
            </p>
          )}
        </div>

        {/* Navigation Links */}
        <nav className="flex-1 px-3 py-2 space-y-1 overflow-y-auto">
          {navItems.map((item) => {
            const Icon = item.icon;
            const isActive = location.pathname === item.path;
            return (
              <Link
                key={item.path}
                to={item.path}
                onClick={() => setMobileMenuOpen(false)}
                className={`flex items-center gap-3 px-3.5 py-2.5 rounded-xl text-sm font-medium transition-colors ${
                  isActive
                    ? 'bg-blue-600 text-white shadow-xs'
                    : 'text-slate-600 dark:text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800/60 hover:text-slate-900 dark:hover:text-white'
                }`}
              >
                <Icon className={`w-5 h-5 ${isActive ? 'text-white' : 'text-slate-400 dark:text-slate-500'}`} />
                <span>{item.name}</span>
              </Link>
            );
          })}
        </nav>

        {/* Footer Actions */}
        <div className="p-4 border-t border-slate-200 dark:border-slate-800 space-y-2">
          <div className="flex items-center justify-between px-2 text-xs text-slate-500 dark:text-slate-400">
            <span className="truncate max-w-[130px]">{user?.email}</span>
            <button
              onClick={toggleTheme}
              className="p-1.5 rounded-lg text-slate-600 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-800"
              title="Toggle Theme"
            >
              {theme === 'dark' ? <Sun className="w-4 h-4 text-amber-400" /> : <Moon className="w-4 h-4" />}
            </button>
          </div>
          <button
            onClick={handleLogout}
            className="w-full flex items-center justify-center gap-2 px-3 py-2 rounded-xl text-sm font-medium text-rose-600 dark:text-rose-400 hover:bg-rose-50 dark:hover:bg-rose-950/40 transition-colors"
          >
            <LogOut className="w-4 h-4" />
            <span>Sign Out</span>
          </button>
        </div>
      </aside>

      {/* Main Content Area */}
      <main className="flex-1 flex flex-col min-w-0 overflow-y-auto">
        <header className="hidden md:flex items-center justify-between px-8 py-4 bg-white dark:bg-slate-900 border-b border-slate-200 dark:border-slate-800 sticky top-0 z-20">
          <div>
            <h2 className="text-xl font-bold text-slate-900 dark:text-white">
              {navItems.find((n) => n.path === location.pathname)?.name || 'GBH Portal'}
            </h2>
            <p className="text-xs text-slate-500 dark:text-slate-400">
              Hostel Mess Management System
            </p>
          </div>
          <div className="flex items-center gap-3">
            {user?.role === 'admin' && (
              <div className="flex items-center gap-2 mr-2">
                {/* Send Expenses button - unhidden ONLY when locked */}
                {isLocked && (
                  <button
                    type="button"
                    onClick={handleSendExpenses}
                    disabled={isSendingExpenses}
                    className="flex items-center gap-1.5 px-3 py-1.5 rounded-xl text-xs font-bold bg-blue-600 hover:bg-blue-700 text-white shadow-xs transition-colors cursor-pointer disabled:opacity-50"
                    title="Send monthly expenses statement and PDF bills to all students"
                  >
                    {isSendingExpenses ? (
                      <>
                        <Loader2 className="w-3.5 h-3.5 animate-spin" />
                        <span>Sending Expenses...</span>
                      </>
                    ) : (
                      <>
                        <Send className="w-3.5 h-3.5" />
                        <span>Send Expenses</span>
                      </>
                    )}
                  </button>
                )}

                {/* Lock / Unlock Toggle Button in Navbar */}
                <button
                  type="button"
                  onClick={handleToggleLock}
                  disabled={isTogglingLock}
                  className={`px-3 py-1.5 rounded-xl text-xs font-bold flex items-center gap-1.5 transition-all border shadow-xs cursor-pointer ${
                    isLocked
                      ? 'bg-rose-50 dark:bg-rose-950/60 text-rose-700 dark:text-rose-300 border-rose-300 dark:border-rose-800 hover:bg-rose-100 dark:hover:bg-rose-900/40'
                      : 'bg-emerald-50 dark:bg-emerald-950/60 text-emerald-700 dark:text-emerald-300 border-emerald-300 dark:border-emerald-800 hover:bg-emerald-100 dark:hover:bg-emerald-900/40'
                  }`}
                  title={isLocked ? 'Billing Portal is LOCKED: Click to Unlock' : 'Billing Portal is OPEN: Click to Lock'}
                >
                  {isTogglingLock ? (
                    <>
                      <Loader2 className="w-3.5 h-3.5 animate-spin" />
                      <span>Updating...</span>
                    </>
                  ) : isLocked ? (
                    <>
                      <Lock className="w-3.5 h-3.5 text-rose-600 dark:text-rose-400" />
                      <span>Locked (Click to Unlock)</span>
                    </>
                  ) : (
                    <>
                      <Unlock className="w-3.5 h-3.5 text-emerald-600 dark:text-emerald-400" />
                      <span>Open (Click to Lock)</span>
                    </>
                  )}
                </button>
              </div>
            )}

            <button
              onClick={toggleTheme}
              className="p-2 rounded-xl text-slate-600 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-800 transition-colors"
              title={theme === 'dark' ? 'Switch to Light Theme' : 'Switch to Dark Theme'}
              aria-label="Toggle Theme"
            >
              {theme === 'dark' ? <Sun className="w-5 h-5 text-amber-400" /> : <Moon className="w-5 h-5" />}
            </button>
            <Link
              to="/notifications"
              className="relative p-2 rounded-xl text-slate-600 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-800 transition-colors"
              title="Notifications"
            >
              <Bell className="w-5 h-5" />
            </Link>
            <div className="text-right">
              <p className="text-sm font-semibold text-slate-900 dark:text-white leading-tight">
                {user?.name || user?.email}
              </p>
              <p className="text-xs text-slate-500 dark:text-slate-400 capitalize">
                {user?.role?.replace('_', ' ')}
              </p>
            </div>
          </div>
        </header>

        {adminFeedback && (
          <div className={`mx-4 md:mx-8 mt-4 p-3 rounded-2xl text-xs font-semibold flex items-center justify-between shadow-xs ${
            adminFeedback.type === 'success'
              ? 'bg-emerald-50 dark:bg-emerald-950/60 text-emerald-700 dark:text-emerald-300 border border-emerald-200 dark:border-emerald-800'
              : 'bg-rose-50 dark:bg-rose-950/60 text-rose-700 dark:text-rose-300 border border-rose-200 dark:border-rose-800'
          }`}>
            <span>{adminFeedback.msg}</span>
            <button onClick={() => setAdminFeedback(null)} className="text-xs font-bold opacity-70 hover:opacity-100 ml-2">
              &times;
            </button>
          </div>
        )}

        <div className="flex-1 p-4 md:p-8">
          {children}
        </div>

        {/* Student Portal Footer */}
        {user?.role === 'student' && (
          <footer className="mt-auto px-4 md:px-8 py-6 border-t border-slate-200 dark:border-slate-800 bg-white/60 dark:bg-slate-900/60 backdrop-blur-xs text-xs space-y-4">
            <div className="flex flex-col sm:flex-row items-center justify-between gap-4">
              <div>
                <div className="flex items-center gap-2 font-bold text-slate-900 dark:text-white text-sm">
                  <div className="w-6 h-6 rounded-lg bg-blue-600 flex items-center justify-center text-white font-black text-xs">
                    G
                  </div>
                  <span>Gorebhatta Havyaka Hostel (GBH)</span>
                </div>
                <p className="text-[11px] text-slate-500 dark:text-slate-400 mt-0.5">
                  Institutional Mess Management & Resident Services Portal • Ground Floor Office
                </p>
              </div>

              <div className="flex flex-wrap items-center gap-2.5">
                <button
                  type="button"
                  onClick={() => setShowAdminInfoModal(true)}
                  className="px-3.5 py-1.5 rounded-xl bg-blue-50 dark:bg-blue-950/60 hover:bg-blue-100 dark:hover:bg-blue-900/40 text-blue-700 dark:text-blue-300 font-bold flex items-center gap-1.5 transition-colors cursor-pointer border border-blue-200 dark:border-blue-800 text-xs shadow-xs"
                >
                  <Shield className="w-3.5 h-3.5 text-blue-600" />
                  <span>Hostel Admin Info</span>
                </button>

                <button
                  type="button"
                  onClick={() => setShowFeedbackModal(true)}
                  className="px-3.5 py-1.5 rounded-xl bg-amber-50 dark:bg-amber-950/60 hover:bg-amber-100 dark:hover:bg-amber-900/40 text-amber-700 dark:text-amber-300 font-bold flex items-center gap-1.5 transition-colors cursor-pointer border border-amber-200 dark:border-amber-800 text-xs shadow-xs"
                >
                  <MessageSquare className="w-3.5 h-3.5 text-amber-600" />
                  <span>Feedback & Report</span>
                </button>
              </div>
            </div>

            <div className="pt-3 border-t border-slate-100 dark:border-slate-800/60 flex flex-col sm:flex-row items-center justify-between text-[11px] text-slate-400 gap-2">
              <span>© 2026 Gorebhatta Havyaka Hostel (GBH). All rights reserved.</span>
              <div className="flex items-center gap-4">
                <Link to="/student/admin-info" className="hover:text-blue-600 dark:hover:text-blue-400 font-medium">
                  Admin Directory
                </Link>
                <span>•</span>
                <Link to="/student/feedback" className="hover:text-amber-600 dark:hover:text-amber-400 font-medium">
                  Submit Feedback
                </Link>
                <span>•</span>
                <span>Office: 08:30 AM - 08:00 PM</span>
              </div>
            </div>
          </footer>
        )}
      </main>
    </div>

    {/* Modals */}
    <AdminInfoModal isOpen={showAdminInfoModal} onClose={() => setShowAdminInfoModal(false)} />
    <FeedbackModal isOpen={showFeedbackModal} onClose={() => setShowFeedbackModal(false)} />
  </div>
  );
}

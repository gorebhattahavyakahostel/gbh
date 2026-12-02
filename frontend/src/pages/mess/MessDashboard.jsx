import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { 
  Building2, Users, FileText, Receipt, ArrowLeftRight, CheckCircle2, Clock, AlertTriangle, ArrowRight 
} from 'lucide-react';
import api from '../../api/client';
import StatCard from '../../components/common/StatCard';
import StatusBadge from '../../components/common/StatusBadge';
import { formatMonthYear } from '../../utils/dateFormat';

export default function MessDashboard() {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    const fetchDashboard = async () => {
      try {
        const res = await api.get('/mess/dashboard');
        if (res.data.success) {
          setData(res.data.data);
        }
      } catch (err) {
        setError(err.response?.data?.error || 'Failed to load mess portal.');
      } finally {
        setLoading(false);
      }
    };
    fetchDashboard();
  }, []);

  if (loading) {
    return (
      <div className="flex items-center justify-center min-h-[400px]">
        <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-blue-600"></div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="p-6 bg-rose-50 dark:bg-rose-950/60 border border-rose-200 dark:border-rose-900 rounded-3xl text-rose-700 dark:text-rose-300 max-w-xl mx-auto my-12 text-center space-y-3">
        <AlertTriangle className="w-12 h-12 mx-auto text-rose-500" />
        <h2 className="text-xl font-bold">Access Restricted</h2>
        <p className="text-sm">{error}</p>
        <p className="text-xs text-rose-500">
          Only the currently active mess room representative is authorized to access operational mess records.
        </p>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* Banner */}
      <div className="bg-linear-to-r from-slate-900 to-slate-800 rounded-3xl p-6 md:p-8 text-white shadow-lg flex flex-col md:flex-row md:items-center justify-between gap-4 border border-slate-700">
        <div>
          <span className="inline-block px-3 py-1 bg-emerald-500/20 text-emerald-300 border border-emerald-500/40 rounded-full text-xs font-semibold uppercase tracking-wider mb-2">
            Active Mess Room {data.current_active_room} &bull; {data.active_session?.assignment_type === 'manual' ? 'Manual Session' : 'Monthly Session'}
          </span>
          <h1 className="text-2xl md:text-3xl font-bold">Active Mess Operations Portal</h1>
          <p className="text-slate-300 text-sm mt-1">
            Billing Period: <strong>{formatMonthYear(data.active_billing_period)}</strong> &bull; Next in Sequence: <strong>{data.next_scheduled_room ? `Room ${data.next_scheduled_room}` : 'Not Set'}</strong>
          </p>
          {data.active_session?.session_id && (
            <p className="text-[11px] font-mono text-slate-400 mt-1">
              Session ID: {data.active_session.session_id}
            </p>
          )}
        </div>
        <div className="flex gap-2">
          <Link
            to="/mess/expenses"
            className="px-4 py-2.5 bg-blue-600 hover:bg-blue-700 font-semibold text-xs rounded-xl shadow-md transition-all text-white"
          >
            + Add Expense
          </Link>
          <Link
            to="/mess/rotation"
            className="px-4 py-2.5 bg-slate-700 hover:bg-slate-600 font-semibold text-xs rounded-xl transition-all text-white"
          >
            Rotation / Handover
          </Link>
        </div>
      </div>

      {/* KPI Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <StatCard
          title="Active Students"
          value={data.total_active_students}
          subtitle="Hostel residents"
          icon={Users}
          color="blue"
        />
        <StatCard
          title="Pending Reductions"
          value={data.pending_reductions}
          subtitle="Awaiting review"
          icon={Clock}
          color="amber"
        />
        <StatCard
          title="Approved Reductions"
          value={data.approved_reductions}
          subtitle={`${data.approved_reduction_days || 0} days sanctioned`}
          icon={CheckCircle2}
          color="emerald"
        />
        <StatCard
          title="Monthly Expenses"
          value={`₹ ${data.formatted_total_monthly_expenses}`}
          subtitle={`${data.total_expense_entries} entries, ${data.total_uploaded_bills} bills`}
          icon={Receipt}
          color="indigo"
        />
      </div>

      {/* Overview Sections */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Recent Reductions */}
        <div className="bg-white dark:bg-slate-900 rounded-3xl p-6 border border-slate-200 dark:border-slate-800 shadow-xs">
          <div className="flex items-center justify-between mb-4">
            <h3 className="text-base font-bold text-slate-900 dark:text-white">
              Recent Reductions
            </h3>
            <Link
              to="/mess/reductions"
              className="text-xs font-semibold text-blue-600 dark:text-blue-400 hover:underline flex items-center gap-1"
            >
              Manage <ArrowRight className="w-3.5 h-3.5" />
            </Link>
          </div>
          {data.recent_reductions.length === 0 ? (
            <p className="text-xs text-slate-500 py-6 text-center">No recent reduction requests.</p>
          ) : (
            <div className="space-y-3">
              {data.recent_reductions.map((r) => (
                <div key={r.id} className="p-3 bg-slate-50 dark:bg-slate-800/40 rounded-xl flex items-center justify-between text-xs">
                  <div>
                    <p className="font-semibold text-slate-900 dark:text-white">
                      {r.student_name} ({r.student_id})
                    </p>
                    <p className="text-slate-500">
                      {r.from_date} &rarr; {r.to_date} ({r.total_days} days)
                    </p>
                  </div>
                  <StatusBadge status={r.status} />
                </div>
              ))}
            </div>
          )}
        </div>

        {/* Recent Expenses */}
        <div className="bg-white dark:bg-slate-900 rounded-3xl p-6 border border-slate-200 dark:border-slate-800 shadow-xs">
          <div className="flex items-center justify-between mb-4">
            <h3 className="text-base font-bold text-slate-900 dark:text-white">
              Recent Expenses
            </h3>
            <Link
              to="/mess/expenses"
              className="text-xs font-semibold text-blue-600 dark:text-blue-400 hover:underline flex items-center gap-1"
            >
              View All <ArrowRight className="w-3.5 h-3.5" />
            </Link>
          </div>
          {data.recent_expenses.length === 0 ? (
            <p className="text-xs text-slate-500 py-6 text-center">No expenses recorded yet.</p>
          ) : (
            <div className="space-y-3">
              {data.recent_expenses.map((e) => (
                <div key={e.id} className="p-3 bg-slate-50 dark:bg-slate-800/40 rounded-xl flex items-center justify-between text-xs">
                  <div>
                    <p className="font-semibold text-slate-900 dark:text-white">{e.category}</p>
                    <p className="text-slate-500">{e.expense_date} &bull; {e.description}</p>
                  </div>
                  <span className="font-bold text-slate-900 dark:text-white">
                    ₹ {Number(e.amount).toLocaleString('en-IN', { minimumFractionDigits: 2 })}
                  </span>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

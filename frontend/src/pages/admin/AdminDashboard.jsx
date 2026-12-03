import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { 
  Building2, Users, Receipt, FileText, ArrowLeftRight, Shield, CheckCircle2, Clock, XCircle, ArrowRight 
} from 'lucide-react';
import api from '../../api/client';
import StatCard from '../../components/common/StatCard';
import StatusBadge from '../../components/common/StatusBadge';
import MonthlyArchivesSection from '../../components/MonthlyArchivesSection';
import { formatMonthYear, formatDateTime } from '../../utils/dateFormat';

export default function AdminDashboard() {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const fetchDashboard = async () => {
      try {
        const res = await api.get('/admin/dashboard');
        if (res.data.success) {
          setData(res.data.data);
        }
      } catch (e) {
        // ignore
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

  if (!data) {
    return <p className="text-slate-500">Failed to load admin metrics.</p>;
  }

  return (
    <div className="space-y-6">
      {/* Alert if No Next Room Configured */}
      {data.rotation_alert && (
        <div className="p-4 bg-amber-50 dark:bg-amber-950/50 border border-amber-300 dark:border-amber-800 rounded-2xl text-xs text-amber-800 dark:text-amber-200 flex items-center justify-between gap-3">
          <span>
            <strong>Automatic Rotation Alert:</strong> {data.rotation_alert.message}
          </span>
          <Link
            to="/admin/rotation"
            className="px-3 py-1.5 bg-amber-600 hover:bg-amber-700 text-white font-semibold rounded-lg shrink-0"
          >
            Configure Rotation
          </Link>
        </div>
      )}

      {/* Admin Master Header */}
      <div className="bg-linear-to-r from-blue-900 to-indigo-900 rounded-3xl p-6 md:p-8 text-white shadow-lg flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <span className="inline-block px-3 py-1 bg-white/20 rounded-full text-xs font-semibold uppercase tracking-wider mb-2">
            Hostel Warden Administration &bull; {data.active_session?.assignment_type === 'manual' ? 'Manual Session' : 'Automatic Rotation'}
          </span>
          <h1 className="text-2xl md:text-3xl font-bold">GBH Control & Governance Center</h1>
          <p className="text-blue-200 text-sm mt-1">
            Month: <strong>{formatMonthYear(data.active_billing_period)}</strong> &bull; Active Mess: <strong>Room {data.current_active_room}</strong> &bull; Next Room: <strong>{data.next_scheduled_room ? `Room ${data.next_scheduled_room}` : 'Not Set'}</strong>
          </p>
          {data.active_session?.session_id && (
            <p className="text-[11px] font-mono text-blue-300/90 mt-1">
              Active Session ID: {data.active_session.session_id}
            </p>
          )}
        </div>
        <div className="flex flex-wrap gap-2">
          <Link
            to="/admin/rotation"
            className="px-4 py-2.5 bg-emerald-600 hover:bg-emerald-500 font-semibold text-xs rounded-xl shadow-md transition-all text-white flex items-center gap-1.5"
          >
            <ArrowLeftRight className="w-4 h-4" />
            <span>Assign / Rotate ({data.pending_handovers})</span>
          </Link>
          <Link
            to="/admin/expenses"
            className="px-4 py-2.5 bg-white/10 hover:bg-white/20 font-semibold text-xs rounded-xl transition-all text-white flex items-center gap-1.5"
          >
            <Receipt className="w-4 h-4" />
            <span>Expenses & History</span>
          </Link>
          <Link
            to="/admin/reports"
            className="px-4 py-2.5 bg-white/10 hover:bg-white/20 font-semibold text-xs rounded-xl transition-all text-white flex items-center gap-1.5"
          >
            <FileText className="w-4 h-4" />
            <span>PDF Reports</span>
          </Link>
        </div>
      </div>

      {/* Rotation Timeline Strip */}
      {data.sessions_calendar && data.sessions_calendar.length > 0 && (
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          {data.sessions_calendar.map((card, i) => (
            <div
              key={`${card.stage}-${i}`}
              className={`rounded-2xl p-4 border text-xs flex items-center justify-between ${
                card.stage === 'active'
                  ? 'bg-emerald-50/70 dark:bg-emerald-950/30 border-emerald-300 dark:border-emerald-800'
                  : card.stage === 'upcoming'
                  ? 'bg-blue-50/60 dark:bg-blue-950/20 border-blue-200 dark:border-blue-800'
                  : 'bg-white dark:bg-slate-900 border-slate-200 dark:border-slate-800'
              }`}
            >
              <div>
                <p className="text-[11px] font-semibold text-slate-400 uppercase">{card.month_label}</p>
                <p className="text-lg font-black text-slate-900 dark:text-white mt-0.5">
                  {card.room_number ? `Room ${card.room_number}` : 'Unassigned'}
                </p>
                <p className="text-[11px] text-slate-500">{card.subtitle}</p>
              </div>
              <span
                className={`px-2.5 py-0.5 rounded-full text-[10px] font-bold uppercase ${
                  card.stage === 'active'
                    ? 'bg-emerald-600 text-white'
                    : card.stage === 'upcoming'
                    ? 'bg-blue-600 text-white'
                    : 'bg-slate-200 dark:bg-slate-800 text-slate-600 dark:text-slate-300'
                }`}
              >
                {card.stage}
              </span>
            </div>
          ))}
        </div>
      )}

      {/* KPI Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <StatCard
          title="Total Students"
          value={data.total_students}
          subtitle={`${data.active_students} active accounts`}
          icon={Users}
          color="blue"
        />
        <StatCard
          title="Mess Rooms"
          value="19 Rooms"
          subtitle={`Active: Room ${data.current_active_room}`}
          icon={Building2}
          color="emerald"
        />
        <StatCard
          title="Monthly Expenses"
          value={`₹ ${data.formatted_monthly_expenses}`}
          subtitle={`${data.expense_count} recorded expenses`}
          icon={Receipt}
          color="indigo"
        />
        <StatCard
          title="Pending Handovers"
          value={data.pending_handovers}
          subtitle="Awaiting Warden approval"
          icon={ArrowLeftRight}
          color="amber"
        />
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        <StatCard
          title="Pending Reductions"
          value={data.pending_reductions}
          subtitle={`${data.pending_reduction_days || 0} days awaiting`}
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
          title="Rejected Reductions"
          value={data.rejected_reductions}
          subtitle={`${data.rejected_reduction_days || 0} days declined`}
          icon={XCircle}
          color="rose"
        />
      </div>

      {/* Monthly Reports & Google Drive Archives */}
      <MonthlyArchivesSection compact={true} />

      {/* Recent Audit Activities */}
      <div className="bg-white dark:bg-slate-900 rounded-3xl p-6 border border-slate-200 dark:border-slate-800 shadow-xs space-y-4">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <Shield className="w-5 h-5 text-blue-600" />
            <h3 className="text-base font-bold text-slate-900 dark:text-white">Recent System Audit Trail</h3>
          </div>
          <Link
            to="/admin/audit-logs"
            className="text-xs font-semibold text-blue-600 dark:text-blue-400 hover:underline flex items-center gap-1"
          >
            All Logs <ArrowRight className="w-3.5 h-3.5" />
          </Link>
        </div>

        <div className="divide-y divide-slate-100 dark:divide-slate-800 text-xs">
          {data.recent_activities?.map((a) => (
            <div key={a.id} className="py-2.5 flex items-center justify-between gap-2">
              <div>
                <span className="font-semibold text-slate-800 dark:text-slate-200">{a.action}</span>
                <span className="text-slate-400 ml-2">by {a.actor} ({a.actor_role})</span>
                {a.remarks && <p className="text-slate-500 italic mt-0.5">{a.remarks}</p>}
              </div>
              <span className="text-slate-400 shrink-0">
                {formatDateTime(a.timestamp)}
              </span>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}

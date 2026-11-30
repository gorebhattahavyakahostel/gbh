import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Calendar, CheckCircle2, Clock, XCircle, ArrowRight, UserCheck, AlertCircle, Filter } from 'lucide-react';
import api from '../../api/client';
import StatCard from '../../components/common/StatCard';
import StatusBadge from '../../components/common/StatusBadge';
import { formatDate, formatDateRange } from '../../utils/date';
import { formatMonthYear } from '../../utils/dateFormat';

export default function StudentDashboard() {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [selectedPeriod, setSelectedPeriod] = useState('');

  const fetchDashboard = async (period = selectedPeriod) => {
    try {
      setLoading(true);
      const url = period ? `/students/me/dashboard?period=${period}` : '/students/me/dashboard';
      const res = await api.get(url);
      if (res.data.success) {
        setData(res.data.data);
        if (!selectedPeriod && res.data.data.metrics.billing_period) {
          setSelectedPeriod(res.data.data.metrics.billing_period);
        }
      }
    } catch (err) {
      setError(err.response?.data?.error || 'Failed to load dashboard.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchDashboard();
  }, []);

  const handlePeriodChange = (e) => {
    const newPeriod = e.target.value;
    setSelectedPeriod(newPeriod);
    fetchDashboard(newPeriod);
  };

  if (loading && !data) {
    return (
      <div className="flex items-center justify-center min-h-[400px]">
        <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-blue-600"></div>
      </div>
    );
  }

  if (error && !data) {
    return (
      <div className="p-4 bg-rose-50 border border-rose-200 rounded-2xl text-rose-700">
        {error}
      </div>
    );
  }

  const { profile, metrics, recent_reductions, recent_notifications } = data;

  return (
    <div className="space-y-6">
      {/* Welcome Banner */}
      <div className="bg-linear-to-r from-blue-600 to-indigo-700 rounded-3xl p-6 md:p-8 text-white shadow-lg flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <span className="inline-block px-3 py-1 bg-white/20 rounded-full text-xs font-semibold uppercase tracking-wider mb-2">
            Hostel Room {profile.hostel_room_number}
          </span>
          <h1 className="text-2xl md:text-3xl font-bold">Welcome, {profile.name}</h1>
          <p className="text-blue-100 text-sm mt-1">
            Student ID: <strong>{profile.student_id}</strong> | Selected Period: <strong>{formatMonthYear(metrics.billing_period)}</strong>
            {metrics.billing_period === metrics.active_billing_period && (
              <span className="ml-2 inline-block px-2 py-0.5 rounded-full bg-emerald-500 text-white text-[10px] font-bold">
                CURRENT ACTIVE
              </span>
            )}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          {/* Period Selector Dropdown */}
          <div className="flex items-center gap-2 bg-white/10 backdrop-blur-xs px-3 py-2 rounded-2xl border border-white/20 text-xs">
            <Filter className="w-4 h-4 text-blue-200 shrink-0" />
            <span className="text-blue-100 font-medium">Month:</span>
            <select
              value={selectedPeriod || metrics.billing_period}
              onChange={handlePeriodChange}
              className="bg-blue-800 text-white font-bold rounded-xl px-2.5 py-1 text-xs focus:outline-none cursor-pointer border border-blue-500/50"
            >
              {(metrics.available_periods || [metrics.active_billing_period]).map((p) => (
                <option key={p} value={p}>
                  {formatMonthYear(p)} {p === metrics.active_billing_period ? '(Active)' : ''}
                </option>
              ))}
            </select>
          </div>

          <Link
            to="/student/apply-reduction"
            className="inline-flex items-center gap-2 px-5 py-3 bg-white text-blue-600 hover:bg-blue-50 font-bold text-sm rounded-2xl shadow-md transition-all self-start md:self-auto"
          >
            <Calendar className="w-4 h-4" />
            <span>Apply for Reduction</span>
          </Link>
        </div>
      </div>

      {/* Pending Reduction Modification Banner */}
      {recent_reductions?.some((r) => r.modification_status === 'pending_student_approval') && (
        <div className="p-4 bg-amber-50 dark:bg-amber-950/40 border border-amber-300 dark:border-amber-700/60 rounded-3xl flex flex-col sm:flex-row sm:items-center justify-between gap-3 shadow-xs">
          <div className="flex items-center gap-3">
            <div className="p-2.5 bg-amber-100 dark:bg-amber-900/60 text-amber-700 dark:text-amber-300 rounded-2xl shrink-0">
              <AlertCircle className="w-5 h-5" />
            </div>
            <div>
              <h4 className="text-sm font-bold text-slate-900 dark:text-white">
                Reduction Modification Pending Your Approval
              </h4>
              <p className="text-xs text-slate-600 dark:text-slate-300">
                The hostel administration proposed an adjustment to your leave dates. Review and approve or decline.
              </p>
            </div>
          </div>
          <Link
            to="/notifications"
            className="px-4 py-2 bg-amber-600 hover:bg-amber-700 text-white font-semibold text-xs rounded-xl text-center shrink-0 shadow-xs transition-colors"
          >
            Review in Notifications &rarr;
          </Link>
        </div>
      )}

      {/* Date Summary Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-4">
        <StatCard
          title="Days in Month"
          value={metrics.total_calendar_days}
          subtitle={`Calendar duration`}
          icon={Calendar}
          color="blue"
        />
        <StatCard
          title="Approved Days"
          value={`${metrics.approved_reduction_days} Days`}
          subtitle={`${metrics.approved_reduction_requests || 0} approved request(s)`}
          icon={CheckCircle2}
          color="emerald"
        />
        <StatCard
          title="Remaining Days"
          value={`${metrics.remaining_billable_days} Days`}
          subtitle="Net billable days"
          icon={Clock}
          color="indigo"
        />
        <StatCard
          title="Pending Requests"
          value={`${metrics.pending_reduction_requests} Req`}
          subtitle={`${metrics.pending_reduction_days || 0} days awaiting`}
          icon={Clock}
          color="amber"
        />
        <StatCard
          title="Rejected Requests"
          value={`${metrics.rejected_reduction_requests} Req`}
          subtitle={`${metrics.rejected_reduction_days || 0} days rejected`}
          icon={XCircle}
          color="rose"
        />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Recent Reduction Requests */}
        <div className="lg:col-span-2 bg-white dark:bg-slate-900 rounded-3xl p-6 border border-slate-200 dark:border-slate-800 shadow-xs">
          <div className="flex items-center justify-between mb-4">
            <div>
              <h3 className="text-base font-bold text-slate-900 dark:text-white">
                Reduction Requests ({formatMonthYear(metrics.billing_period)})
              </h3>
              <p className="text-xs text-slate-400">
                Approved days reduce your monthly food bill share
              </p>
            </div>
            <Link
              to="/student/reductions"
              className="text-xs font-semibold text-blue-600 dark:text-blue-400 hover:underline flex items-center gap-1"
            >
              View All <ArrowRight className="w-3.5 h-3.5" />
            </Link>
          </div>

          {recent_reductions.length === 0 ? (
            <p className="text-sm text-slate-500 dark:text-slate-400 py-6 text-center">
              No reduction requests recorded for billing period {formatMonthYear(metrics.billing_period)}.
            </p>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left border-collapse">
                <thead>
                  <tr className="border-b border-slate-200 dark:border-slate-800 text-xs font-semibold text-slate-400 uppercase tracking-wider">
                    <th className="py-3 px-3">Date Range (DD/MM/YYYY)</th>
                    <th className="py-3 px-3 text-center">In-Between Days</th>
                    <th className="py-3 px-3">Period</th>
                    <th className="py-3 px-3">Reason</th>
                    <th className="py-3 px-3 text-center">Status</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 dark:divide-slate-800/60 text-sm">
                  {recent_reductions.map((r) => (
                    <tr key={r.id || r._id} className="hover:bg-slate-50 dark:hover:bg-slate-800/40">
                      <td className="py-3 px-3 font-medium text-slate-900 dark:text-white">
                        {formatDateRange(r.from_date, r.to_date)}
                      </td>
                      <td className="py-3 px-3 text-center font-bold text-slate-700 dark:text-slate-300">
                        {r.total_days}d
                      </td>
                      <td className="py-3 px-3 font-mono text-xs text-slate-500">
                        {formatMonthYear(r.billing_period)}
                      </td>
                      <td className="py-3 px-3 text-slate-500 dark:text-slate-400 truncate max-w-[150px]">
                        {r.reason}
                      </td>
                      <td className="py-3 px-3 text-center">
                        <StatusBadge status={r.status} />
                        {r.modification_status === 'pending_student_approval' && (
                          <span className="block mt-1 text-[10px] text-amber-600 dark:text-amber-400 font-bold">
                            Action Req.
                          </span>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>

        {/* Profile Overview */}
        <div className="bg-white dark:bg-slate-900 rounded-3xl p-6 border border-slate-200 dark:border-slate-800 shadow-xs space-y-4">
          <div className="flex items-center gap-2 mb-2">
            <UserCheck className="w-5 h-5 text-blue-600" />
            <h3 className="text-base font-bold text-slate-900 dark:text-white">Profile Overview</h3>
          </div>

          <div className="space-y-3 text-sm">
            <div className="flex justify-between py-1.5 border-b border-slate-100 dark:border-slate-800">
              <span className="text-slate-500">Student ID</span>
              <span className="font-semibold text-slate-900 dark:text-white">{profile.student_id}</span>
            </div>
            <div className="flex justify-between py-1.5 border-b border-slate-100 dark:border-slate-800">
              <span className="text-slate-500">Hostel Room</span>
              <span className="font-semibold text-slate-900 dark:text-white">{profile.hostel_room_number}</span>
            </div>
            <div className="flex justify-between py-1.5 border-b border-slate-100 dark:border-slate-800">
              <span className="text-slate-500">Email</span>
              <span className="font-medium text-slate-700 dark:text-slate-300 text-xs">{profile.email}</span>
            </div>
            <div className="flex justify-between py-1.5 border-b border-slate-100 dark:border-slate-800">
              <span className="text-slate-500">Mobile</span>
              <span className="font-semibold text-slate-900 dark:text-white">{profile.mobile}</span>
            </div>
            <div className="flex justify-between py-1.5">
              <span className="text-slate-500">Status</span>
              <StatusBadge status={profile.account_status} />
            </div>
          </div>

          <div className="pt-2">
            <Link
              to="/student/profile"
              className="block text-center py-2 px-4 rounded-xl bg-slate-100 dark:bg-slate-800 text-slate-700 dark:text-slate-200 text-xs font-semibold hover:bg-slate-200 dark:hover:bg-slate-700 transition-colors"
            >
              View Full Profile
            </Link>
          </div>
        </div>
      </div>
    </div>
  );
}

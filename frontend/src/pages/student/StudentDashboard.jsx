import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Calendar, CheckCircle2, Clock, XCircle, ArrowRight, UserCheck, AlertCircle } from 'lucide-react';
import api from '../../api/client';
import StatCard from '../../components/common/StatCard';
import StatusBadge from '../../components/common/StatusBadge';

export default function StudentDashboard() {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    const fetchDashboard = async () => {
      try {
        const res = await api.get('/students/me/dashboard');
        if (res.data.success) {
          setData(res.data.data);
        }
      } catch (err) {
        setError(err.response?.data?.error || 'Failed to load dashboard.');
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
            Student ID: <strong>{profile.student_id}</strong> | Billing Month: <strong>{metrics.billing_period}</strong>
          </p>
        </div>
        <Link
          to="/student/apply-reduction"
          className="inline-flex items-center gap-2 px-5 py-3 bg-white text-blue-600 hover:bg-blue-50 font-bold text-sm rounded-2xl shadow-md transition-all self-start md:self-auto"
        >
          <Calendar className="w-4 h-4" />
          <span>Apply for Reduction</span>
        </Link>
      </div>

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
          value={metrics.approved_reduction_days}
          subtitle="Total days absent"
          icon={CheckCircle2}
          color="emerald"
        />
        <StatCard
          title="Remaining Days"
          value={metrics.remaining_billable_days}
          subtitle="Date-based summary only"
          icon={Clock}
          color="indigo"
        />
        <StatCard
          title="Pending Requests"
          value={metrics.pending_reduction_requests}
          subtitle="Awaiting Mess approval"
          icon={Clock}
          color="amber"
        />
        <StatCard
          title="Rejected Requests"
          value={metrics.rejected_reduction_requests}
          subtitle="Current month"
          icon={XCircle}
          color="rose"
        />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Recent Reduction Requests */}
        <div className="lg:col-span-2 bg-white dark:bg-slate-900 rounded-3xl p-6 border border-slate-200 dark:border-slate-800 shadow-xs">
          <div className="flex items-center justify-between mb-4">
            <h3 className="text-base font-bold text-slate-900 dark:text-white">
              Recent Reductions
            </h3>
            <Link
              to="/student/reductions"
              className="text-xs font-semibold text-blue-600 dark:text-blue-400 hover:underline flex items-center gap-1"
            >
              View All <ArrowRight className="w-3.5 h-3.5" />
            </Link>
          </div>

          {recent_reductions.length === 0 ? (
            <p className="text-sm text-slate-500 dark:text-slate-400 py-6 text-center">
              No reduction requests submitted this month.
            </p>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left border-collapse">
                <thead>
                  <tr className="border-b border-slate-200 dark:border-slate-800 text-xs font-semibold text-slate-400 uppercase tracking-wider">
                    <th className="py-3 px-3">Date Range</th>
                    <th className="py-3 px-3">Days</th>
                    <th className="py-3 px-3">Reason</th>
                    <th className="py-3 px-3">Status</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 dark:divide-slate-800/60 text-sm">
                  {recent_reductions.map((r) => (
                    <tr key={r.id} className="hover:bg-slate-50 dark:hover:bg-slate-800/40">
                      <td className="py-3 px-3 font-medium text-slate-900 dark:text-white">
                        {r.from_date} to {r.to_date}
                      </td>
                      <td className="py-3 px-3 font-bold text-slate-700 dark:text-slate-300">
                        {r.total_days}
                      </td>
                      <td className="py-3 px-3 text-slate-500 dark:text-slate-400 truncate max-w-[150px]">
                        {r.reason}
                      </td>
                      <td className="py-3 px-3">
                        <StatusBadge status={r.status} />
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

import React, { useEffect, useState } from 'react';
import {
  Lock, Calendar, Building2, ChevronDown, ChevronUp, FileText, Receipt,
  Clock, CheckCircle2, Filter, Loader2, ShieldCheck
} from 'lucide-react';
import api from '../api/client';
import { formatDate, formatDateTime, formatMonthYear } from '../utils/dateFormat';

export default function ExpenseHistorySection({ isAdmin = false }) {
  const [sessions, setSessions] = useState([]);
  const [filterOptions, setFilterOptions] = useState({ years: [], rooms: [], periods: [] });
  const [loading, setLoading] = useState(true);
  const [monthFilter, setMonthFilter] = useState('all');
  const [yearFilter, setYearFilter] = useState('all');
  const [roomFilter, setRoomFilter] = useState('all');

  const [expandedSessionId, setExpandedSessionId] = useState(null);
  const [sessionExpensesMap, setSessionExpensesMap] = useState({});
  const [loadingDetailId, setLoadingDetailId] = useState(null);

  const fetchClosedSessions = async () => {
    setLoading(true);
    try {
      const params = new URLSearchParams({ status: 'closed' });
      if (monthFilter !== 'all') params.append('month', monthFilter);
      if (yearFilter !== 'all') params.append('year', yearFilter);
      if (isAdmin && roomFilter !== 'all') params.append('room_number', roomFilter);

      const res = await api.get(`/rotations/sessions?${params.toString()}`);
      if (res.data.success) {
        setSessions(res.data.data.sessions || []);
        if (res.data.data.filters) {
          setFilterOptions(res.data.data.filters);
        }
      }
    } catch (e) {
      // ignore
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchClosedSessions();
  }, [monthFilter, yearFilter, roomFilter, isAdmin]);

  const toggleExpand = async (sessionId) => {
    if (expandedSessionId === sessionId) {
      setExpandedSessionId(null);
      return;
    }
    setExpandedSessionId(sessionId);
    if (!sessionExpensesMap[sessionId]) {
      setLoadingDetailId(sessionId);
      try {
        const res = await api.get(`/rotations/sessions/${sessionId}`);
        if (res.data.success) {
          setSessionExpensesMap((prev) => ({
            ...prev,
            [sessionId]: res.data.data.expenses || [],
          }));
        }
      } catch (e) {
        // ignore
      } finally {
        setLoadingDetailId(null);
      }
    }
  };

  const downloadAttachment = async (expenseId, filename) => {
    try {
      const res = await api.get(`/expenses/${expenseId}/attachment`, { responseType: 'blob' });
      const url = window.URL.createObjectURL(new Blob([res.data]));
      const link = document.createElement('a');
      link.href = url;
      link.setAttribute('download', filename || 'bill_attachment');
      document.body.appendChild(link);
      link.click();
      link.remove();
    } catch {
      alert('Failed to download attachment.');
    }
  };

  const downloadReceipt = async (expenseId) => {
    try {
      const res = await api.get(`/reports/expenses/${expenseId}/receipt.pdf`, { responseType: 'blob' });
      const url = window.URL.createObjectURL(new Blob([res.data], { type: 'application/pdf' }));
      const link = document.createElement('a');
      link.href = url;
      link.setAttribute('download', `GBH_Receipt_${expenseId.slice(0, 8).toUpperCase()}.pdf`);
      document.body.appendChild(link);
      link.click();
      link.remove();
    } catch {
      alert('Failed to generate receipt PDF.');
    }
  };

  const monthNames = [
    'January', 'February', 'March', 'April', 'May', 'June',
    'July', 'August', 'September', 'October', 'November', 'December',
  ];

  return (
    <div className="space-y-5">
      {/* Permanent Read-Only Notice */}
      <div className="p-4 bg-slate-100 dark:bg-slate-800/80 border border-slate-300 dark:border-slate-700 rounded-2xl flex items-start gap-3 text-xs text-slate-700 dark:text-slate-300">
        <Lock className="w-4 h-4 shrink-0 text-amber-600 dark:text-amber-400 mt-0.5" />
        <div>
          <p className="font-bold text-slate-900 dark:text-white">
            Permanent Read-Only Historical Records
          </p>
          <p className="text-[11px] text-slate-600 dark:text-slate-400 mt-0.5">
            Every closed mess room session is permanently locked and preserved for auditing. Neither administrators nor mess representatives can edit, delete, or overwrite expenses inside a closed session.
          </p>
        </div>
      </div>

      {/* Filters: Month, Year, Mess Room Number */}
      <div className="flex flex-wrap items-center gap-2.5">
        <div className="flex items-center gap-1.5 text-xs text-slate-500 font-semibold mr-1">
          <Filter className="w-3.5 h-3.5" />
          <span>Filter History:</span>
        </div>

        <div className="flex items-center gap-1.5 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl px-2.5 py-1.5 text-xs shadow-xs">
          <Calendar className="w-3.5 h-3.5 text-blue-500" />
          <select
            value={monthFilter}
            onChange={(e) => setMonthFilter(e.target.value)}
            className="bg-transparent font-semibold text-slate-800 dark:text-slate-200 focus:outline-none cursor-pointer"
          >
            <option value="all">All Months</option>
            {monthNames.map((name, idx) => (
              <option key={idx + 1} value={idx + 1}>{name}</option>
            ))}
          </select>
        </div>

        <div className="flex items-center gap-1.5 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl px-2.5 py-1.5 text-xs shadow-xs">
          <Calendar className="w-3.5 h-3.5 text-indigo-500" />
          <select
            value={yearFilter}
            onChange={(e) => setYearFilter(e.target.value)}
            className="bg-transparent font-semibold text-slate-800 dark:text-slate-200 focus:outline-none cursor-pointer"
          >
            <option value="all">All Years</option>
            {filterOptions.years?.map((y) => (
              <option key={y} value={y}>{y}</option>
            ))}
          </select>
        </div>

        {isAdmin && (
          <div className="flex items-center gap-1.5 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl px-2.5 py-1.5 text-xs shadow-xs">
            <Building2 className="w-3.5 h-3.5 text-emerald-500" />
            <select
              value={roomFilter}
              onChange={(e) => setRoomFilter(e.target.value)}
              className="bg-transparent font-semibold text-slate-800 dark:text-slate-200 focus:outline-none cursor-pointer"
            >
              <option value="all">All Mess Rooms</option>
              {filterOptions.rooms?.map((r) => (
                <option key={r} value={r}>Room {r}</option>
              ))}
            </select>
          </div>
        )}
      </div>

      {/* Closed Sessions List */}
      {loading ? (
        <div className="flex items-center justify-center py-12 text-slate-500 gap-2 text-xs">
          <Loader2 className="w-5 h-5 animate-spin text-blue-600" />
          <span>Loading historical sessions...</span>
        </div>
      ) : sessions.length === 0 ? (
        <div className="bg-white dark:bg-slate-900 rounded-3xl p-8 border border-slate-200 dark:border-slate-800 text-center text-xs text-slate-500">
          No closed historical mess sessions found matching the selected filters.
        </div>
      ) : (
        <div className="space-y-4">
          {sessions.map((sess) => {
            const isExpanded = expandedSessionId === sess.session_id;
            const detailExpenses = sessionExpensesMap[sess.session_id] || [];
            const isLoadingDetail = loadingDetailId === sess.session_id;

            return (
              <div
                key={sess.session_id}
                className="bg-white dark:bg-slate-900 rounded-3xl border border-slate-200 dark:border-slate-800 shadow-xs overflow-hidden"
              >
                <div className="p-5 flex flex-col lg:flex-row lg:items-center justify-between gap-4">
                  <div className="space-y-1.5">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-[11px] font-bold bg-slate-100 dark:bg-slate-800 text-slate-700 dark:text-slate-300 border border-slate-300 dark:border-slate-700">
                        <Lock className="w-3 h-3 text-amber-500" />
                        <span>CLOSED · READ-ONLY</span>
                      </span>
                      <span className="px-2.5 py-0.5 rounded-full text-[11px] font-semibold bg-blue-50 dark:bg-blue-950/60 text-blue-700 dark:text-blue-300 border border-blue-200 dark:border-blue-800">
                        {sess.month_label || formatMonthYear(sess.billing_period)}
                      </span>
                      <span className="px-2.5 py-0.5 rounded-full text-[11px] font-bold bg-indigo-50 dark:bg-indigo-950/60 text-indigo-700 dark:text-indigo-300 border border-indigo-200 dark:border-indigo-800">
                        Room {sess.room_number}
                      </span>
                      <span className={`px-2.5 py-0.5 rounded-full text-[11px] font-semibold capitalize border ${
                        sess.assignment_type === 'automatic'
                          ? 'bg-emerald-50 text-emerald-700 border-emerald-200 dark:bg-emerald-950/50 dark:text-emerald-300 dark:border-emerald-800'
                          : 'bg-purple-50 text-purple-700 border-purple-200 dark:bg-purple-950/50 dark:text-purple-300 dark:border-purple-800'
                      }`}>
                        {sess.assignment_type || 'automatic'} assignment
                      </span>
                    </div>

                    <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-[11px] text-slate-500 dark:text-slate-400 pt-1">
                      <span>
                        <strong>Session ID:</strong> <code className="font-mono text-slate-800 dark:text-slate-200">{sess.session_id}</code>
                      </span>
                      <span className="flex items-center gap-1">
                        <Clock className="w-3 h-3" />
                        <strong>Started:</strong> {formatDateTime(sess.started_at)}
                      </span>
                      <span className="flex items-center gap-1">
                        <ShieldCheck className="w-3 h-3" />
                        <strong>Ended:</strong> {formatDateTime(sess.ended_at)}
                      </span>
                    </div>
                  </div>

                  <div className="flex items-center justify-between lg:justify-end gap-4 pt-2 lg:pt-0 border-t lg:border-t-0 border-slate-100 dark:border-slate-800">
                    <div className="text-left lg:text-right">
                      <p className="text-[11px] text-slate-400 uppercase font-semibold">Total Session Expenses</p>
                      <p className="text-lg font-black text-slate-900 dark:text-white">
                        ₹ {sess.formatted_total_amount || Number(sess.total_amount || 0).toLocaleString('en-IN', { minimumFractionDigits: 2 })}
                      </p>
                      <p className="text-[11px] text-slate-500">{sess.expense_count} recorded items</p>
                    </div>

                    <button
                      type="button"
                      onClick={() => toggleExpand(sess.session_id)}
                      className="px-3.5 py-2 bg-slate-100 hover:bg-slate-200 dark:bg-slate-800 dark:hover:bg-slate-700 text-slate-800 dark:text-slate-200 rounded-xl text-xs font-semibold flex items-center gap-1.5 transition-colors cursor-pointer shrink-0"
                    >
                      <span>{isExpanded ? 'Hide Details' : 'View Expenses'}</span>
                      {isExpanded ? <ChevronUp className="w-4 h-4" /> : <ChevronDown className="w-4 h-4" />}
                    </button>
                  </div>
                </div>

                {/* Expanded Read-Only Individual Expenses Table */}
                {isExpanded && (
                  <div className="border-t border-slate-200 dark:border-slate-800 bg-slate-50/50 dark:bg-slate-950/30">
                    {isLoadingDetail ? (
                      <div className="py-8 flex items-center justify-center gap-2 text-xs text-slate-500">
                        <Loader2 className="w-4 h-4 animate-spin text-blue-600" />
                        <span>Loading read-only expenses for {sess.session_id}...</span>
                      </div>
                    ) : detailExpenses.length === 0 ? (
                      <p className="py-6 text-center text-xs text-slate-400 italic">
                        No expenses were recorded during this closed session (₹ 0.00).
                      </p>
                    ) : (
                      <div className="overflow-x-auto">
                        <table className="w-full text-left border-collapse text-xs">
                          <thead>
                            <tr className="border-b border-slate-200 dark:border-slate-800 text-slate-400 uppercase tracking-wider font-semibold bg-slate-100/70 dark:bg-slate-800/40">
                              <th className="py-2.5 px-4">Date</th>
                              <th className="py-2.5 px-4">Category</th>
                              <th className="py-2.5 px-4">Description</th>
                              <th className="py-2.5 px-4">Added By</th>
                              <th className="py-2.5 px-4">Amount (INR)</th>
                              <th className="py-2.5 px-4">Bill / Voucher</th>
                              <th className="py-2.5 px-4 text-right">Status</th>
                            </tr>
                          </thead>
                          <tbody className="divide-y divide-slate-200/70 dark:divide-slate-800/60">
                            {detailExpenses.map((e) => (
                              <tr key={e.id}>
                                <td className="py-2.5 px-4 font-semibold text-slate-800 dark:text-slate-200">
                                  {formatDate(e.expense_date)}
                                </td>
                                <td className="py-2.5 px-4 text-blue-600 dark:text-blue-400 font-medium">
                                  {e.category}
                                </td>
                                <td className="py-2.5 px-4 text-slate-600 dark:text-slate-300 max-w-[220px] truncate">
                                  {e.description}
                                </td>
                                <td className="py-2.5 px-4 text-slate-500">{e.created_by}</td>
                                <td className="py-2.5 px-4 font-bold text-slate-900 dark:text-white">
                                  ₹ {Number(e.amount).toLocaleString('en-IN', { minimumFractionDigits: 2 })}
                                </td>
                                <td className="py-2.5 px-4 flex items-center gap-1.5">
                                  {e.attachment && (
                                    <button
                                      type="button"
                                      onClick={() => downloadAttachment(e.id, e.attachment.original_filename)}
                                      className="inline-flex items-center gap-1 px-2 py-1 bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-md text-[11px] text-slate-700 dark:text-slate-200 hover:bg-slate-50 cursor-pointer"
                                    >
                                      <FileText className="w-3 h-3 text-blue-500" />
                                      <span>Bill</span>
                                    </button>
                                  )}
                                  <button
                                    type="button"
                                    onClick={() => downloadReceipt(e.id)}
                                    className="inline-flex items-center gap-1 px-2 py-1 bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-md text-[11px] text-slate-700 dark:text-slate-200 hover:bg-slate-50 cursor-pointer"
                                    title="Download Official Receipt PDF"
                                  >
                                    <Receipt className="w-3 h-3 text-emerald-500" />
                                    <span>PDF</span>
                                  </button>
                                </td>
                                <td className="py-2.5 px-4 text-right">
                                  <span className="inline-flex items-center gap-1 text-[11px] font-semibold text-slate-400">
                                    <Lock className="w-3 h-3" /> Read-Only
                                  </span>
                                </td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                    )}
                  </div>
                )}
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}

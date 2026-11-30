import React, { useState, useEffect } from 'react';
import { 
  MessageSquare, Bug, Lightbulb, Receipt, AlertCircle, CheckCircle2, 
  Search, Filter, Clock, User, Phone, Mail, Home, Trash2, Reply, 
  Send, Loader2, Sparkles, Check, ChevronDown 
} from 'lucide-react';
import api from '../../api/client';
import { formatDateTime } from '../../utils/dateFormat';

export default function AdminFeedback() {
  const [reports, setReports] = useState([]);
  const [counts, setCounts] = useState({ total: 0, pending: 0, resolved: 0, bugs: 0, suggestions: 0 });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');

  // Filters & Search
  const [categoryFilter, setCategoryFilter] = useState('all');
  const [statusFilter, setStatusFilter] = useState('all');
  const [search, setSearch] = useState('');

  // Reply modal / inline state
  const [replyingId, setReplyingId] = useState(null);
  const [replyText, setReplyText] = useState('');
  const [submittingReply, setSubmittingReply] = useState(false);

  const fetchReports = async () => {
    setLoading(true);
    try {
      const params = {};
      if (categoryFilter !== 'all') params.category = categoryFilter;
      if (statusFilter !== 'all') params.status = statusFilter;
      if (search.trim()) params.search = search.trim();

      const res = await api.get('/feedback/admin', { params });
      if (res.data.success) {
        setReports(res.data.data.reports || []);
        setCounts(res.data.data.counts || {});
      }
    } catch (err) {
      setError(err.response?.data?.error || 'Failed to load feedback reports.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchReports();
  }, [categoryFilter, statusFilter]);

  const handleSearchSubmit = (e) => {
    e.preventDefault();
    fetchReports();
  };

  const handleUpdateStatus = async (reportId, newStatus) => {
    try {
      const res = await api.put(`/feedback/admin/${reportId}/status`, { status: newStatus });
      if (res.data.success) {
        setSuccess(`Report status updated to ${newStatus}.`);
        setTimeout(() => setSuccess(''), 4000);
        fetchReports();
      }
    } catch (err) {
      setError('Failed to update status.');
    }
  };

  const handleSendReply = async (reportId) => {
    if (!replyText.trim()) return;
    setSubmittingReply(true);
    try {
      const res = await api.put(`/feedback/admin/${reportId}/status`, {
        admin_reply: replyText.trim(),
        status: 'reviewed'
      });
      if (res.data.success) {
        setSuccess('Response sent to student successfully.');
        setTimeout(() => setSuccess(''), 4000);
        setReplyingId(null);
        setReplyText('');
        fetchReports();
      }
    } catch (err) {
      setError('Failed to send response.');
    } finally {
      setSubmittingReply(false);
    }
  };

  const handleDelete = async (reportId) => {
    if (!window.confirm('Are you sure you want to delete this report?')) return;
    try {
      const res = await api.delete(`/feedback/admin/${reportId}`);
      if (res.data.success) {
        setSuccess('Report removed successfully.');
        setTimeout(() => setSuccess(''), 4000);
        fetchReports();
      }
    } catch (err) {
      setError('Failed to delete report.');
    }
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-black text-slate-900 dark:text-white tracking-tight flex items-center gap-2.5">
            <MessageSquare className="w-7 h-7 text-amber-500" />
            Student Feedback & Bug Reports
          </h1>
          <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">
            Review bug reports, calculation discrepancies, and feature suggestions submitted by students
          </p>
        </div>
      </div>

      {error && (
        <div className="p-4 bg-rose-50 text-rose-600 rounded-2xl flex items-center gap-2 text-xs">
          <AlertCircle className="w-4 h-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}
      {success && (
        <div className="p-4 bg-emerald-50 text-emerald-600 rounded-2xl flex items-center gap-2 text-xs">
          <CheckCircle2 className="w-4 h-4 shrink-0" />
          <span>{success}</span>
        </div>
      )}

      {/* Metric Cards */}
      <div className="grid grid-cols-2 sm:grid-cols-5 gap-3">
        <div className="p-4 rounded-3xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 shadow-xs">
          <p className="text-[11px] font-bold text-slate-500 dark:text-slate-400 uppercase tracking-wider">Total Reports</p>
          <p className="text-2xl font-black text-slate-900 dark:text-white mt-1">{counts.total}</p>
        </div>
        <div className="p-4 rounded-3xl bg-white dark:bg-slate-900 border border-amber-200 dark:border-amber-900/60 shadow-xs">
          <p className="text-[11px] font-bold text-amber-600 dark:text-amber-400 uppercase tracking-wider">Pending Review</p>
          <p className="text-2xl font-black text-amber-600 dark:text-amber-400 mt-1">{counts.pending}</p>
        </div>
        <div className="p-4 rounded-3xl bg-white dark:bg-slate-900 border border-rose-200 dark:border-rose-900/60 shadow-xs">
          <p className="text-[11px] font-bold text-rose-600 dark:text-rose-400 uppercase tracking-wider">Bugs & Issues</p>
          <p className="text-2xl font-black text-rose-600 dark:text-rose-400 mt-1">{counts.bugs}</p>
        </div>
        <div className="p-4 rounded-3xl bg-white dark:bg-slate-900 border border-blue-200 dark:border-blue-900/60 shadow-xs">
          <p className="text-[11px] font-bold text-blue-600 dark:text-blue-400 uppercase tracking-wider">Suggestions</p>
          <p className="text-2xl font-black text-blue-600 dark:text-blue-400 mt-1">{counts.suggestions}</p>
        </div>
        <div className="p-4 rounded-3xl bg-white dark:bg-slate-900 border border-emerald-200 dark:border-emerald-900/60 shadow-xs">
          <p className="text-[11px] font-bold text-emerald-600 dark:text-emerald-400 uppercase tracking-wider">Resolved</p>
          <p className="text-2xl font-black text-emerald-600 dark:text-emerald-400 mt-1">{counts.resolved}</p>
        </div>
      </div>

      {/* Filter and Search Bar */}
      <div className="bg-white dark:bg-slate-900 p-4 rounded-3xl border border-slate-200 dark:border-slate-800 shadow-xs flex flex-col md:flex-row gap-3 items-center justify-between text-xs">
        <form onSubmit={handleSearchSubmit} className="flex-1 w-full flex items-center gap-2">
          <div className="relative flex-1">
            <Search className="w-4 h-4 absolute left-3.5 top-1/2 -translate-y-1/2 text-slate-400" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search by student name, roll ID, room, or problem keywords..."
              className="w-full pl-10 pr-4 py-2 rounded-xl border border-slate-300 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-slate-900 dark:text-white placeholder:text-slate-400 focus:outline-hidden focus:ring-2 focus:ring-amber-500"
            />
          </div>
          <button
            type="submit"
            className="px-4 py-2 bg-slate-900 dark:bg-slate-700 hover:bg-slate-800 text-white rounded-xl font-bold cursor-pointer transition-colors"
          >
            Search
          </button>
        </form>

        <div className="flex items-center gap-2 w-full md:w-auto">
          {/* Category Filter */}
          <select
            value={categoryFilter}
            onChange={(e) => setCategoryFilter(e.target.value)}
            className="px-3 py-2 rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 text-slate-800 dark:text-slate-200 font-semibold cursor-pointer"
          >
            <option value="all">All Categories</option>
            <option value="bug_report">Bugs & Issues</option>
            <option value="expense_issue">Expense Discrepancies</option>
            <option value="suggestion">Suggestions</option>
            <option value="general_feedback">General Feedback</option>
          </select>

          {/* Status Filter */}
          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="px-3 py-2 rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 text-slate-800 dark:text-slate-200 font-semibold cursor-pointer"
          >
            <option value="all">All Statuses</option>
            <option value="pending">Pending</option>
            <option value="reviewed">Reviewed</option>
            <option value="resolved">Resolved</option>
          </select>
        </div>
      </div>

      {/* Reports List */}
      {loading ? (
        <div className="py-20 flex flex-col items-center justify-center gap-2">
          <Loader2 className="w-8 h-8 animate-spin text-amber-500" />
          <p className="text-xs text-slate-500">Loading student reports...</p>
        </div>
      ) : reports.length === 0 ? (
        <div className="p-16 text-center bg-white dark:bg-slate-900 rounded-3xl border border-slate-200 dark:border-slate-800 space-y-3">
          <MessageSquare className="w-12 h-12 mx-auto text-slate-400 stroke-1" />
          <h3 className="font-bold text-slate-900 dark:text-white text-base">No Reports Found</h3>
          <p className="text-xs text-slate-500 max-w-sm mx-auto">
            No feedback or bug reports match your current filter criteria.
          </p>
        </div>
      ) : (
        <div className="space-y-4">
          {reports.map((item) => {
            const itemId = item.id || item._id;
            return (
              <div
                key={itemId}
                className="p-6 rounded-3xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 shadow-xs space-y-4 text-xs transition-all hover:border-slate-300 dark:hover:border-slate-700"
              >
                {/* Header: Student badge + category + status + timestamp */}
                <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 pb-3 border-b border-slate-100 dark:border-slate-800">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className={`px-2.5 py-0.5 rounded-full text-[10px] font-bold uppercase tracking-wider ${
                      item.category === 'bug_report'
                        ? 'bg-rose-100 text-rose-700 dark:bg-rose-900/50 dark:text-rose-300'
                        : item.category === 'expense_issue'
                        ? 'bg-amber-100 text-amber-700 dark:bg-amber-900/50 dark:text-amber-300'
                        : item.category === 'suggestion'
                        ? 'bg-blue-100 text-blue-700 dark:bg-blue-900/50 dark:text-blue-300'
                        : 'bg-purple-100 text-purple-700 dark:bg-purple-900/50 dark:text-purple-300'
                    }`}>
                      {item.category?.replace('_', ' ')}
                    </span>

                    <span className={`px-2.5 py-0.5 rounded-full text-[10px] font-bold capitalize ${
                      item.status === 'resolved'
                        ? 'bg-emerald-100 text-emerald-800 dark:bg-emerald-900/50 dark:text-emerald-300'
                        : item.status === 'reviewed'
                        ? 'bg-blue-100 text-blue-800 dark:bg-blue-900/50 dark:text-blue-300'
                        : 'bg-amber-100 text-amber-800 dark:bg-amber-900/50 dark:text-amber-300'
                    }`}>
                      Status: {item.status}
                    </span>
                  </div>

                  <div className="flex items-center gap-1.5 text-[11px] text-slate-400">
                    <Clock className="w-3.5 h-3.5" />
                    <span>Submitted: {formatDateTime(item.created_at)}</span>
                  </div>
                </div>

                {/* Student Identity Card */}
                <div className="p-3 bg-slate-50 dark:bg-slate-800/60 rounded-2xl border border-slate-200 dark:border-slate-700/60 flex flex-wrap items-center justify-between gap-3 text-slate-700 dark:text-slate-300">
                  <div className="flex items-center gap-2">
                    <User className="w-4 h-4 text-blue-600" />
                    <span className="font-bold text-slate-900 dark:text-white text-sm">{item.student_name}</span>
                    {item.student_id && (
                      <span className="px-2 py-0.5 rounded bg-slate-200 dark:bg-slate-700 text-[10px] font-mono">
                        {item.student_id}
                      </span>
                    )}
                  </div>

                  <div className="flex flex-wrap items-center gap-4 text-[11px]">
                    {item.room_number && (
                      <div className="flex items-center gap-1 font-semibold text-blue-600 dark:text-blue-400">
                        <Home className="w-3.5 h-3.5" />
                        <span>Room {item.room_number}</span>
                      </div>
                    )}
                    {item.email && (
                      <div className="flex items-center gap-1">
                        <Mail className="w-3.5 h-3.5 text-slate-400" />
                        <a href={`mailto:${item.email}`} className="hover:underline">
                          {item.email}
                        </a>
                      </div>
                    )}
                    {item.phone && item.phone !== 'N/A' && (
                      <div className="flex items-center gap-1">
                        <Phone className="w-3.5 h-3.5 text-slate-400" />
                        <a href={`tel:${item.phone}`} className="hover:underline">
                          {item.phone}
                        </a>
                      </div>
                    )}
                  </div>
                </div>

                {/* Message Details */}
                <div className="space-y-2">
                  <h3 className="font-bold text-slate-900 dark:text-white text-base">
                    {item.subject}
                  </h3>
                  <p className="text-slate-700 dark:text-slate-300 whitespace-pre-wrap leading-relaxed text-xs">
                    {item.message}
                  </p>
                </div>

                {/* Existing Admin Response */}
                {item.admin_reply && (
                  <div className="p-3.5 bg-blue-50 dark:bg-blue-950/40 border border-blue-200 dark:border-blue-800 rounded-2xl text-xs text-blue-900 dark:text-blue-200 space-y-1">
                    <p className="font-bold flex items-center gap-1.5 text-blue-800 dark:text-blue-300 text-[11px]">
                      <CheckCircle2 className="w-3.5 h-3.5" />
                      Admin Response Sent to Resident:
                    </p>
                    <p>{item.admin_reply}</p>
                  </div>
                )}

                {/* Inline Reply Form */}
                {replyingId === itemId && (
                  <div className="p-4 bg-slate-50 dark:bg-slate-800 rounded-2xl border border-slate-200 dark:border-slate-700 space-y-3">
                    <label className="block font-bold text-slate-800 dark:text-slate-200 text-xs">
                      Reply to {item.student_name}:
                    </label>
                    <textarea
                      value={replyText}
                      onChange={(e) => setReplyText(e.target.value)}
                      rows={3}
                      placeholder="Enter your administrative response or resolution notes. The student will receive an in-app notification..."
                      className="w-full px-3 py-2 rounded-xl border border-slate-300 dark:border-slate-600 bg-white dark:bg-slate-900 text-slate-900 dark:text-white placeholder:text-slate-400 focus:ring-2 focus:ring-amber-500 text-xs"
                    ></textarea>
                    <div className="flex justify-end gap-2">
                      <button
                        type="button"
                        onClick={() => { setReplyingId(null); setReplyText(''); }}
                        className="px-3 py-1.5 rounded-lg text-slate-500 hover:text-slate-700 font-semibold cursor-pointer"
                      >
                        Cancel
                      </button>
                      <button
                        type="button"
                        onClick={() => handleSendReply(itemId)}
                        disabled={submittingReply}
                        className="px-4 py-1.5 bg-blue-600 hover:bg-blue-700 text-white rounded-lg font-bold flex items-center gap-1.5 cursor-pointer disabled:opacity-50"
                      >
                        {submittingReply ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Send className="w-3.5 h-3.5" />}
                        <span>Send Response</span>
                      </button>
                    </div>
                  </div>
                )}

                {/* Action Buttons */}
                <div className="pt-3 border-t border-slate-100 dark:border-slate-800 flex flex-wrap items-center justify-between gap-2">
                  <div className="flex flex-wrap items-center gap-1.5">
                    <button
                      onClick={() => handleUpdateStatus(itemId, 'pending')}
                      className={`px-2.5 py-1 rounded-lg font-bold text-[11px] border cursor-pointer ${
                        item.status === 'pending'
                          ? 'bg-amber-500 text-white border-amber-500'
                          : 'bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-400 border-slate-200 dark:border-slate-700 hover:bg-slate-200'
                      }`}
                    >
                      Pending
                    </button>
                    <button
                      onClick={() => handleUpdateStatus(itemId, 'reviewed')}
                      className={`px-2.5 py-1 rounded-lg font-bold text-[11px] border cursor-pointer ${
                        item.status === 'reviewed'
                          ? 'bg-blue-600 text-white border-blue-600'
                          : 'bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-400 border-slate-200 dark:border-slate-700 hover:bg-slate-200'
                      }`}
                    >
                      Reviewed
                    </button>
                    <button
                      onClick={() => handleUpdateStatus(itemId, 'resolved')}
                      className={`px-2.5 py-1 rounded-lg font-bold text-[11px] border cursor-pointer ${
                        item.status === 'resolved'
                          ? 'bg-emerald-600 text-white border-emerald-600'
                          : 'bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-400 border-slate-200 dark:border-slate-700 hover:bg-slate-200'
                      }`}
                    >
                      Resolved
                    </button>

                    <button
                      onClick={() => {
                        setReplyingId(replyingId === itemId ? null : itemId);
                        setReplyText(item.admin_reply || '');
                      }}
                      className="ml-2 px-3 py-1 rounded-lg font-bold text-[11px] bg-slate-100 hover:bg-slate-200 dark:bg-slate-800 dark:hover:bg-slate-700 text-slate-800 dark:text-slate-200 flex items-center gap-1 cursor-pointer transition-colors"
                    >
                      <Reply className="w-3.5 h-3.5" />
                      <span>{item.admin_reply ? 'Edit Reply' : 'Reply to Student'}</span>
                    </button>
                  </div>

                  <button
                    onClick={() => handleDelete(itemId)}
                    className="px-2.5 py-1 rounded-lg text-rose-600 dark:text-rose-400 hover:bg-rose-50 dark:hover:bg-rose-950/50 font-bold text-[11px] flex items-center gap-1 cursor-pointer transition-colors"
                    title="Delete report"
                  >
                    <Trash2 className="w-3.5 h-3.5" />
                    <span>Delete</span>
                  </button>
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}

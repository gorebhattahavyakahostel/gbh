import React, { useState, useEffect } from 'react';
import { 
  MessageSquare, Bug, Lightbulb, Receipt, AlertCircle, CheckCircle2, 
  Send, Loader2, X, Clock, HelpCircle, History, Sparkles 
} from 'lucide-react';
import api from '../api/client';
import { useAuth } from '../context/AuthContext';
import { formatDateTime } from '../utils/dateFormat';

export default function FeedbackModal({ isOpen, onClose }) {
  const { user } = useAuth();
  const [tab, setTab] = useState('new'); // 'new' | 'history'

  const [category, setCategory] = useState('bug_report');
  const [priority, setPriority] = useState('medium');
  const [subject, setSubject] = useState('');
  const [message, setMessage] = useState('');
  
  const [submitting, setSubmitting] = useState(false);
  const [feedbackMsg, setFeedbackMsg] = useState(null);

  // History state
  const [myHistory, setMyHistory] = useState([]);
  const [loadingHistory, setLoadingHistory] = useState(false);

  useEffect(() => {
    if (!isOpen) return;
    setFeedbackMsg(null);
    if (tab === 'history') {
      fetchHistory();
    }
  }, [isOpen, tab]);

  const fetchHistory = async () => {
    setLoadingHistory(true);
    try {
      const res = await api.get('/feedback/my');
      if (res.data.success) {
        setMyHistory(res.data.data || []);
      }
    } catch (e) {
      // ignore
    } finally {
      setLoadingHistory(false);
    }
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!subject.trim() || !message.trim()) {
      setFeedbackMsg({ type: 'error', text: 'Please fill in both the summary and detailed remarks.' });
      return;
    }

    setSubmitting(true);
    setFeedbackMsg(null);
    try {
      const res = await api.post('/feedback', {
        category,
        priority,
        subject: subject.trim(),
        message: message.trim()
      });
      if (res.data.success) {
        setFeedbackMsg({
          type: 'success',
          text: 'Report submitted successfully! The administration has been notified.'
        });
        setSubject('');
        setMessage('');
        setCategory('bug_report');
        // Refresh history
        fetchHistory();
      }
    } catch (err) {
      setFeedbackMsg({
        type: 'error',
        text: err.response?.data?.error || 'Failed to submit report. Please try again.'
      });
    } finally {
      setSubmitting(false);
    }
  };

  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-900/60 backdrop-blur-xs overflow-y-auto">
      <div className="bg-white dark:bg-slate-900 rounded-3xl max-w-xl w-full border border-slate-200 dark:border-slate-800 shadow-2xl overflow-hidden transition-all my-8">
        {/* Header */}
        <div className="px-6 py-5 bg-gradient-to-r from-amber-500 via-orange-500 to-indigo-600 text-white flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="p-2.5 bg-white/15 rounded-2xl backdrop-blur-xs">
              <MessageSquare className="w-5 h-5 text-white" />
            </div>
            <div>
              <h2 className="text-base font-bold tracking-tight">Hostel Feedback & Bug Reports</h2>
              <p className="text-xs text-amber-100">Help us improve the GBH portal and fix issues quickly</p>
            </div>
          </div>
          <button
            onClick={onClose}
            className="p-1.5 rounded-full hover:bg-white/20 text-white/80 hover:text-white transition-colors cursor-pointer"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* Tab Switcher */}
        <div className="flex border-b border-slate-200 dark:border-slate-800 px-6 pt-3 bg-slate-50/50 dark:bg-slate-900/50 text-xs font-semibold">
          <button
            onClick={() => setTab('new')}
            className={`pb-3 px-3 flex items-center gap-1.5 border-b-2 transition-colors cursor-pointer ${
              tab === 'new'
                ? 'border-amber-500 text-amber-600 dark:text-amber-400'
                : 'border-transparent text-slate-500 hover:text-slate-800 dark:hover:text-slate-200'
            }`}
          >
            <Send className="w-3.5 h-3.5" />
            <span>Submit Report / Suggestion</span>
          </button>
          <button
            onClick={() => setTab('history')}
            className={`pb-3 px-3 flex items-center gap-1.5 border-b-2 transition-colors cursor-pointer ${
              tab === 'history'
                ? 'border-amber-500 text-amber-600 dark:text-amber-400'
                : 'border-transparent text-slate-500 hover:text-slate-800 dark:hover:text-slate-200'
            }`}
          >
            <History className="w-3.5 h-3.5" />
            <span>My Submitted Reports ({myHistory.length})</span>
          </button>
        </div>

        {/* Content */}
        <div className="p-6 max-h-[72vh] overflow-y-auto text-xs space-y-4">
          {feedbackMsg && (
            <div className={`p-3.5 rounded-2xl flex items-center gap-2.5 text-xs font-medium ${
              feedbackMsg.type === 'success'
                ? 'bg-emerald-50 dark:bg-emerald-950/60 text-emerald-800 dark:text-emerald-300 border border-emerald-200 dark:border-emerald-800'
                : 'bg-rose-50 dark:bg-rose-950/60 text-rose-800 dark:text-rose-300 border border-rose-200 dark:border-rose-800'
            }`}>
              {feedbackMsg.type === 'success' ? (
                <CheckCircle2 className="w-4 h-4 text-emerald-600 shrink-0" />
              ) : (
                <AlertCircle className="w-4 h-4 text-rose-600 shrink-0" />
              )}
              <span>{feedbackMsg.text}</span>
            </div>
          )}

          {tab === 'new' ? (
            <form onSubmit={handleSubmit} className="space-y-4">
              {/* Notice Reminder */}
              <div className="p-3 bg-amber-50 dark:bg-amber-950/40 border border-amber-200 dark:border-amber-800/60 rounded-2xl text-[11px] text-amber-800 dark:text-amber-300 flex items-start gap-2">
                <Sparkles className="w-4 h-4 text-amber-600 shrink-0 mt-0.5" />
                <div className="font-bold leading-relaxed">
                  Hostel and mess bills displayed on this portal are currently under testing and may be inaccurate. Please verify your actual due amount with the official hostel mess bill before paying.
                </div>
              </div>

              {/* Student identity preview */}
              <div className="p-3 bg-slate-50 dark:bg-slate-800/60 rounded-2xl border border-slate-200 dark:border-slate-700/60 flex items-center justify-between text-[11px] text-slate-600 dark:text-slate-300">
                <span>Submitting as: <strong className="text-slate-900 dark:text-white">{user?.name || user?.email}</strong></span>
                <span className="bg-slate-200 dark:bg-slate-700 px-2 py-0.5 rounded text-[10px] font-bold">
                  {user?.role?.replace('_', ' ')}
                </span>
              </div>

              {/* Category selection */}
              <div>
                <label className="block font-bold text-slate-700 dark:text-slate-300 mb-1.5 uppercase tracking-wider text-[10px]">
                  Report Category
                </label>
                <div className="grid grid-cols-2 gap-2">
                  {[
                    { id: 'bug_report', label: 'Bug / Issue', icon: Bug, desc: 'Feature not working or error' },
                    { id: 'expense_issue', label: 'Bill / Expense Discrepancy', icon: Receipt, desc: 'Amounts or reductions issue' },
                    { id: 'suggestion', label: 'Suggestion / Feature', icon: Lightbulb, desc: 'Improvement or new idea' },
                    { id: 'general_feedback', label: 'General Feedback', icon: MessageSquare, desc: 'General hostel remarks' }
                  ].map((cat) => {
                    const Icon = cat.icon;
                    const isSelected = category === cat.id;
                    return (
                      <button
                        type="button"
                        key={cat.id}
                        onClick={() => setCategory(cat.id)}
                        className={`p-2.5 rounded-2xl border text-left flex flex-col justify-between transition-all cursor-pointer ${
                          isSelected
                            ? 'bg-amber-50 dark:bg-amber-950/40 border-amber-500 text-amber-900 dark:text-amber-200 ring-2 ring-amber-500/20'
                            : 'bg-white dark:bg-slate-800 border-slate-200 dark:border-slate-700 text-slate-700 dark:text-slate-300 hover:bg-slate-50'
                        }`}
                      >
                        <div className="flex items-center gap-1.5 font-bold text-xs mb-0.5">
                          <Icon className={`w-3.5 h-3.5 ${isSelected ? 'text-amber-600' : 'text-slate-400'}`} />
                          <span>{cat.label}</span>
                        </div>
                        <span className="text-[10px] text-slate-500 dark:text-slate-400">{cat.desc}</span>
                      </button>
                    );
                  })}
                </div>
              </div>

              {/* Subject */}
              <div>
                <label className="block font-bold text-slate-700 dark:text-slate-300 mb-1 uppercase tracking-wider text-[10px]">
                  Subject / Summary <span className="text-rose-500">*</span>
                </label>
                <input
                  type="text"
                  value={subject}
                  onChange={(e) => setSubject(e.target.value)}
                  placeholder="e.g. November mess bill food share mismatch or reduction override"
                  required
                  className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 text-slate-900 dark:text-white placeholder:text-slate-400 focus:outline-hidden focus:ring-2 focus:ring-amber-500"
                />
              </div>

              {/* Message */}
              <div>
                <label className="block font-bold text-slate-700 dark:text-slate-300 mb-1 uppercase tracking-wider text-[10px]">
                  Detailed Description <span className="text-rose-500">*</span>
                </label>
                <textarea
                  value={message}
                  onChange={(e) => setMessage(e.target.value)}
                  rows={4}
                  placeholder="Please describe the exact issue, dates, room numbers, steps to reproduce, or your feature idea..."
                  required
                  className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 text-slate-900 dark:text-white placeholder:text-slate-400 focus:outline-hidden focus:ring-2 focus:ring-amber-500"
                ></textarea>
              </div>

              <div className="flex items-center justify-between pt-2">
                <button
                  type="button"
                  onClick={onClose}
                  className="px-4 py-2 text-slate-500 hover:text-slate-700 dark:hover:text-slate-300 font-semibold cursor-pointer"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={submitting}
                  className="px-5 py-2.5 bg-gradient-to-r from-amber-500 to-orange-600 hover:from-amber-600 hover:to-orange-700 text-white rounded-xl font-bold flex items-center gap-2 shadow-sm transition-all cursor-pointer disabled:opacity-50"
                >
                  {submitting ? (
                    <>
                      <Loader2 className="w-4 h-4 animate-spin" />
                      <span>Submitting...</span>
                    </>
                  ) : (
                    <>
                      <Send className="w-4 h-4" />
                      <span>Submit to Admin</span>
                    </>
                  )}
                </button>
              </div>
            </form>
          ) : (
            <div className="space-y-3">
              {loadingHistory ? (
                <div className="py-12 flex flex-col items-center justify-center gap-2">
                  <Loader2 className="w-6 h-6 animate-spin text-amber-500" />
                  <p className="text-slate-500">Loading your submitted reports...</p>
                </div>
              ) : myHistory.length === 0 ? (
                <div className="py-12 text-center text-slate-500 space-y-2">
                  <MessageSquare className="w-8 h-8 mx-auto text-slate-400 stroke-1" />
                  <p className="font-semibold">No feedback or reports submitted yet.</p>
                  <p className="text-[11px]">Click "Submit Report / Suggestion" to submit a message to the administration.</p>
                </div>
              ) : (
                myHistory.map((item) => {
                  const itemId = item.id || item._id;
                  return (
                    <div
                      key={itemId}
                      className="p-4 rounded-2xl bg-slate-50 dark:bg-slate-800/70 border border-slate-200 dark:border-slate-700 space-y-2 text-xs"
                    >
                    <div className="flex items-start justify-between gap-2">
                      <div>
                        <span className={`inline-block px-2 py-0.5 rounded-full text-[10px] font-bold uppercase tracking-wider mb-1 ${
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
                        <h4 className="font-bold text-slate-900 dark:text-white text-sm">
                          {item.subject}
                        </h4>
                      </div>
                      <span className={`px-2.5 py-1 rounded-full text-[10px] font-bold capitalize ${
                        item.status === 'resolved'
                          ? 'bg-emerald-100 text-emerald-800 dark:bg-emerald-900/50 dark:text-emerald-300'
                          : item.status === 'reviewed'
                          ? 'bg-blue-100 text-blue-800 dark:bg-blue-900/50 dark:text-blue-300'
                          : 'bg-amber-100 text-amber-800 dark:bg-amber-900/50 dark:text-amber-300'
                      }`}>
                        {item.status}
                      </span>
                    </div>

                    <p className="text-slate-600 dark:text-slate-300 whitespace-pre-wrap">
                      {item.message}
                    </p>

                    {item.admin_reply && (
                      <div className="p-3 bg-blue-50 dark:bg-blue-950/40 border border-blue-200 dark:border-blue-800 rounded-xl text-[11px] text-blue-900 dark:text-blue-200 mt-2">
                        <span className="font-bold">Admin Response:</span> {item.admin_reply}
                      </div>
                    )}

                    <div className="flex items-center gap-1.5 text-[10px] text-slate-400 pt-1 border-t border-slate-200 dark:border-slate-700/60">
                      <Clock className="w-3 h-3" />
                      <span>Submitted: {formatDateTime(item.created_at)}</span>
                    </div>
                  </div>
                  );
                })
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

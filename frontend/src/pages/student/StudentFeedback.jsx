import React, { useState, useEffect } from 'react';
import { 
  MessageSquare, Bug, Lightbulb, Receipt, AlertCircle, CheckCircle2, 
  Send, Loader2, Clock, Sparkles, History, Filter 
} from 'lucide-react';
import api from '../../api/client';
import { useAuth } from '../../context/AuthContext';

export default function StudentFeedback() {
  const { user } = useAuth();
  const [activeTab, setActiveTab] = useState('submit'); // 'submit' | 'history'

  const [category, setCategory] = useState('bug_report');
  const [priority, setPriority] = useState('medium');
  const [subject, setSubject] = useState('');
  const [message, setMessage] = useState('');
  
  const [submitting, setSubmitting] = useState(false);
  const [feedbackMsg, setFeedbackMsg] = useState(null);

  // History state
  const [history, setHistory] = useState([]);
  const [loadingHistory, setLoadingHistory] = useState(false);

  const fetchHistory = async () => {
    setLoadingHistory(true);
    try {
      const res = await api.get('/feedback/my');
      if (res.data.success) {
        setHistory(res.data.data || []);
      }
    } catch (e) {
      // ignore
    } finally {
      setLoadingHistory(false);
    }
  };

  useEffect(() => {
    fetchHistory();
  }, []);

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
          text: 'Thank you! Your report has been submitted to the administration.'
        });
        setSubject('');
        setMessage('');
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

  return (
    <div className="max-w-4xl mx-auto space-y-6">
      {/* Page Title */}
      <div>
        <h1 className="text-2xl font-black text-slate-900 dark:text-white tracking-tight flex items-center gap-2.5">
          <MessageSquare className="w-7 h-7 text-amber-500" />
          Feedback & Bug Reports
        </h1>
        <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">
          Report calculation errors, system bugs, expense discrepancies, or submit suggestions directly to the hostel administration
        </p>
      </div>

      {/* Persistent Developer Notice Banner */}
      <div className="bg-gradient-to-r from-amber-500/15 via-orange-500/15 to-indigo-500/15 border border-amber-300 dark:border-amber-700/60 rounded-3xl p-5 text-xs text-amber-900 dark:text-amber-200 flex items-start gap-3 shadow-xs">
        <Sparkles className="w-5 h-5 text-amber-600 dark:text-amber-400 shrink-0 mt-0.5" />
        <div className="space-y-1">
          <p className="font-bold text-sm text-slate-900 dark:text-white">Notice: Active Development & Testing Phase</p>
          <p className="leading-relaxed">
            This website is under active development. Monthly mess expenses, bill calculations, and reductions may occasionally experience temporary discrepancies. If you notice any problem, date mismatch, or incorrect amount, please report it below. We review each ticket and implement fixes promptly.
          </p>
        </div>
      </div>

      {/* Tabs */}
      <div className="flex border-b border-slate-200 dark:border-slate-800 text-xs font-semibold">
        <button
          onClick={() => setActiveTab('submit')}
          className={`pb-3 px-4 flex items-center gap-2 border-b-2 transition-colors cursor-pointer ${
            activeTab === 'submit'
              ? 'border-amber-500 text-amber-600 dark:text-amber-400'
              : 'border-transparent text-slate-500 hover:text-slate-800 dark:hover:text-slate-200'
          }`}
        >
          <Send className="w-4 h-4" />
          <span>Submit New Report / Suggestion</span>
        </button>
        <button
          onClick={() => setActiveTab('history')}
          className={`pb-3 px-4 flex items-center gap-2 border-b-2 transition-colors cursor-pointer ${
            activeTab === 'history'
              ? 'border-amber-500 text-amber-600 dark:text-amber-400'
              : 'border-transparent text-slate-500 hover:text-slate-800 dark:hover:text-slate-200'
          }`}
        >
          <History className="w-4 h-4" />
          <span>My Reports History ({history.length})</span>
        </button>
      </div>

      {feedbackMsg && (
        <div className={`p-4 rounded-2xl flex items-center gap-2.5 text-xs font-medium ${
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

      {activeTab === 'submit' ? (
        <div className="bg-white dark:bg-slate-900 rounded-3xl p-6 sm:p-8 border border-slate-200 dark:border-slate-800 shadow-xs space-y-6">
          <form onSubmit={handleSubmit} className="space-y-5 text-xs">
            {/* Resident details banner */}
            <div className="p-3.5 bg-slate-50 dark:bg-slate-800/60 rounded-2xl border border-slate-200 dark:border-slate-700 flex flex-wrap items-center justify-between gap-2 text-slate-600 dark:text-slate-300">
              <div>
                Logged in as: <strong className="text-slate-900 dark:text-white">{user?.name || user?.email}</strong>
                {user?.student_id && <span className="ml-2 font-mono text-[11px] bg-slate-200 dark:bg-slate-700 px-1.5 py-0.5 rounded">ID: {user.student_id}</span>}
                {user?.assigned_room && <span className="ml-2 font-mono text-[11px] bg-blue-100 text-blue-700 dark:bg-blue-900/40 dark:text-blue-300 px-1.5 py-0.5 rounded">Room: {user.assigned_room}</span>}
              </div>
              <span className="text-[11px] text-slate-400">Your student info is automatically attached</span>
            </div>

            {/* Category selection */}
            <div>
              <label className="block font-bold text-slate-700 dark:text-slate-300 mb-2 uppercase tracking-wider text-[11px]">
                Choose Category <span className="text-rose-500">*</span>
              </label>
              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
                {[
                  { id: 'bug_report', label: 'Bug / Issue', icon: Bug, desc: 'Feature error or page breakdown' },
                  { id: 'expense_issue', label: 'Expense Discrepancy', icon: Receipt, desc: 'Mess bills or reduction errors' },
                  { id: 'suggestion', label: 'Feature Suggestion', icon: Lightbulb, desc: 'Suggestions & improvements' },
                  { id: 'general_feedback', label: 'General Feedback', icon: MessageSquare, desc: 'General hostel remarks' }
                ].map((cat) => {
                  const Icon = cat.icon;
                  const isSelected = category === cat.id;
                  return (
                    <button
                      type="button"
                      key={cat.id}
                      onClick={() => setCategory(cat.id)}
                      className={`p-3.5 rounded-2xl border text-left flex flex-col justify-between transition-all cursor-pointer ${
                        isSelected
                          ? 'bg-amber-50 dark:bg-amber-950/40 border-amber-500 text-amber-900 dark:text-amber-200 ring-2 ring-amber-500/20'
                          : 'bg-white dark:bg-slate-800/80 border-slate-200 dark:border-slate-700 text-slate-700 dark:text-slate-300 hover:bg-slate-50'
                      }`}
                    >
                      <div className="flex items-center gap-2 font-bold text-xs mb-1">
                        <Icon className={`w-4 h-4 ${isSelected ? 'text-amber-600' : 'text-slate-400'}`} />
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
              <label className="block font-bold text-slate-700 dark:text-slate-300 mb-1.5 uppercase tracking-wider text-[11px]">
                Report Subject / Summary <span className="text-rose-500">*</span>
              </label>
              <input
                type="text"
                value={subject}
                onChange={(e) => setSubject(e.target.value)}
                placeholder="e.g., Mess bill common charge calculation or reduction dates overlap"
                required
                className="w-full px-4 py-2.5 rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 text-slate-900 dark:text-white placeholder:text-slate-400 focus:outline-hidden focus:ring-2 focus:ring-amber-500"
              />
            </div>

            {/* Detailed Message */}
            <div>
              <label className="block font-bold text-slate-700 dark:text-slate-300 mb-1.5 uppercase tracking-wider text-[11px]">
                Detailed Remarks & Description <span className="text-rose-500">*</span>
              </label>
              <textarea
                value={message}
                onChange={(e) => setMessage(e.target.value)}
                rows={5}
                placeholder="Please describe the issue in detail, including dates, affected rooms, amounts, or what behavior you expected..."
                required
                className="w-full px-4 py-2.5 rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-800 text-slate-900 dark:text-white placeholder:text-slate-400 focus:outline-hidden focus:ring-2 focus:ring-amber-500"
              ></textarea>
            </div>

            <div className="flex justify-end pt-2">
              <button
                type="submit"
                disabled={submitting}
                className="px-6 py-3 bg-gradient-to-r from-amber-500 to-orange-600 hover:from-amber-600 hover:to-orange-700 text-white rounded-xl font-bold flex items-center gap-2 shadow-sm transition-all cursor-pointer disabled:opacity-50 text-xs"
              >
                {submitting ? (
                  <>
                    <Loader2 className="w-4 h-4 animate-spin" />
                    <span>Submitting to Admin...</span>
                  </>
                ) : (
                  <>
                    <Send className="w-4 h-4" />
                    <span>Submit Report to Admin</span>
                  </>
                )}
              </button>
            </div>
          </form>
        </div>
      ) : (
        <div className="space-y-4">
          {loadingHistory ? (
            <div className="py-16 flex flex-col items-center justify-center gap-2">
              <Loader2 className="w-8 h-8 animate-spin text-amber-500" />
              <p className="text-xs text-slate-500">Loading your submitted reports...</p>
            </div>
          ) : history.length === 0 ? (
            <div className="p-12 text-center bg-white dark:bg-slate-900 rounded-3xl border border-slate-200 dark:border-slate-800 space-y-3">
              <MessageSquare className="w-10 h-10 mx-auto text-slate-400 stroke-1" />
              <p className="font-bold text-slate-800 dark:text-slate-200 text-sm">No Reports Submitted Yet</p>
              <p className="text-xs text-slate-500">
                You haven't submitted any bug reports or suggestions yet. Click above to submit your first report.
              </p>
            </div>
          ) : (
            <div className="grid grid-cols-1 gap-4">
              {history.map((item) => {
                const itemId = item.id || item._id;
                return (
                  <div
                    key={itemId}
                    className="p-5 rounded-3xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 shadow-xs space-y-3 text-xs"
                  >
                  <div className="flex items-start justify-between gap-3">
                    <div>
                      <div className="flex items-center gap-2 mb-1">
                        <span className={`px-2 py-0.5 rounded-full text-[10px] font-bold uppercase tracking-wider ${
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
                        <span className="text-[11px] text-slate-400">
                          {new Date(item.created_at).toLocaleString('en-IN')}
                        </span>
                      </div>
                      <h3 className="font-bold text-slate-900 dark:text-white text-base">
                        {item.subject}
                      </h3>
                    </div>
                    <span className={`px-3 py-1 rounded-full text-xs font-bold capitalize ${
                      item.status === 'resolved'
                        ? 'bg-emerald-100 text-emerald-800 dark:bg-emerald-900/50 dark:text-emerald-300'
                        : item.status === 'reviewed'
                        ? 'bg-blue-100 text-blue-800 dark:bg-blue-900/50 dark:text-blue-300'
                        : 'bg-amber-100 text-amber-800 dark:bg-amber-900/50 dark:text-amber-300'
                    }`}>
                      {item.status}
                    </span>
                  </div>

                  <p className="text-slate-600 dark:text-slate-300 whitespace-pre-wrap leading-relaxed">
                    {item.message}
                  </p>

                  {item.admin_reply && (
                    <div className="p-4 bg-blue-50 dark:bg-blue-950/40 border border-blue-200 dark:border-blue-800/80 rounded-2xl text-xs text-blue-900 dark:text-blue-200">
                      <p className="font-bold flex items-center gap-1.5 mb-1 text-blue-800 dark:text-blue-300">
                        <CheckCircle2 className="w-3.5 h-3.5" />
                        Hostel Administrator Response:
                      </p>
                      <p>{item.admin_reply}</p>
                    </div>
                  )}
                </div>
              );
            })}
            </div>
          )}
        </div>
      )}
    </div>
  );
}

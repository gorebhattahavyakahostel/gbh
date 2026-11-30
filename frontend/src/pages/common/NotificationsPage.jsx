import React, { useEffect, useState } from 'react';
import { Bell, CheckCircle2, XCircle, AlertCircle, Clock, Check, X } from 'lucide-react';
import api from '../../api/client';
import { formatDate, formatDateRange, formatDateTime } from '../../utils/date';

export default function NotificationsPage() {
  const [notifications, setNotifications] = useState([]);
  const [loading, setLoading] = useState(true);
  const [actionLoadingId, setActionLoadingId] = useState(null);
  const [actionFeedback, setActionFeedback] = useState(null);

  const fetchNotifications = async () => {
    try {
      const res = await api.get('/notifications');
      if (res.data.success) {
        setNotifications(res.data.data);
      }
    } catch (e) {
      // ignore
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchNotifications();
  }, []);

  const markRead = async (id) => {
    try {
      await api.post(`/notifications/${id}/read`);
      setNotifications((prev) =>
        prev.map((n) => (n.id === id ? { ...n, is_read: true } : n))
      );
    } catch (e) {
      // ignore
    }
  };

  const handleModificationResponse = async (notification, action) => {
    if (!notification.reduction_id) return;
    setActionLoadingId(`${notification.id}-${action}`);
    setActionFeedback(null);
    try {
      const res = await api.post(`/reductions/${notification.reduction_id}/modification-response`, {
        action,
        remarks: action === 'approve' ? 'Approved by student via notifications' : 'Declined by student via notifications'
      });
      if (res.data.success) {
        setActionFeedback({
          type: 'success',
          msg: action === 'approve' ? 'Reduction modification approved! Dates updated.' : 'Reduction modification rejected.'
        });
        // Update notification state locally
        setNotifications((prev) =>
          prev.map((n) =>
            n.reduction_id === notification.reduction_id
              ? { ...n, is_read: true, responded: true, response: action }
              : n
          )
        );
      }
    } catch (err) {
      setActionFeedback({
        type: 'error',
        msg: err.response?.data?.error || `Failed to ${action} reduction modification.`
      });
    } finally {
      setActionLoadingId(null);
    }
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center min-h-[400px]">
        <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-blue-600"></div>
      </div>
    );
  }

  return (
    <div className="max-w-3xl mx-auto space-y-6">
      <div className="bg-white dark:bg-slate-900 rounded-3xl p-6 border border-slate-200 dark:border-slate-800 shadow-xs">
        <div className="flex items-center gap-3 mb-6">
          <div className="p-3 bg-blue-50 dark:bg-blue-950 text-blue-600 rounded-2xl">
            <Bell className="w-6 h-6" />
          </div>
          <div>
            <h1 className="text-xl font-bold text-slate-900 dark:text-white">Notifications</h1>
            <p className="text-xs text-slate-500 dark:text-slate-400">
              In-app alerts for reductions, administrative proposals, and account events
            </p>
          </div>
        </div>

        {actionFeedback && (
          <div
            className={`mb-4 p-3.5 rounded-2xl text-xs font-semibold flex items-center justify-between ${
              actionFeedback.type === 'success'
                ? 'bg-emerald-50 dark:bg-emerald-950/40 text-emerald-700 dark:text-emerald-300 border border-emerald-200 dark:border-emerald-800'
                : 'bg-rose-50 dark:bg-rose-950/40 text-rose-700 dark:text-rose-300 border border-rose-200 dark:border-rose-800'
            }`}
          >
            <span>{actionFeedback.msg}</span>
            <button
              onClick={() => setActionFeedback(null)}
              className="text-xs opacity-70 hover:opacity-100"
            >
              &times;
            </button>
          </div>
        )}

        {notifications.length === 0 ? (
          <p className="text-sm text-slate-500 py-8 text-center">No notifications available.</p>
        ) : (
          <div className="space-y-3">
            {notifications.map((n) => {
              const isReductionMod = n.category === 'reduction_modification' && n.reduction_id;
              const hasResponded = n.responded || n.response;

              return (
                <div
                  key={n.id}
                  className={`p-4 rounded-2xl border transition-all ${
                    n.is_read && !isReductionMod
                      ? 'bg-slate-50 dark:bg-slate-800/40 border-slate-200 dark:border-slate-800 text-slate-600 dark:text-slate-400'
                      : isReductionMod && !hasResponded
                      ? 'bg-amber-50/50 dark:bg-amber-950/20 border-amber-300 dark:border-amber-700/60 text-slate-900 dark:text-white shadow-xs'
                      : 'bg-white dark:bg-slate-800 border-blue-200 dark:border-blue-900 text-slate-900 dark:text-white shadow-xs'
                  }`}
                >
                  <div className="flex items-start justify-between gap-3">
                    <div className="flex-1">
                      <h4 className="text-sm font-bold flex items-center gap-2">
                        {!n.is_read && <span className="w-2 h-2 rounded-full bg-blue-600 shrink-0"></span>}
                        {n.title}
                      </h4>
                      <p className="text-xs text-slate-600 dark:text-slate-300 mt-1 leading-relaxed">
                        {n.message}
                      </p>

                      {/* If proposed modification details are present, show structured comparison */}
                      {n.proposed_modification && (
                        <div className="mt-3 p-3 bg-white dark:bg-slate-900/80 rounded-xl border border-slate-200 dark:border-slate-700/70 text-xs space-y-1.5">
                          <div className="font-semibold text-slate-700 dark:text-slate-300 flex items-center gap-1.5">
                            <Clock className="w-3.5 h-3.5 text-amber-500" />
                            <span>Proposed New Schedule:</span>
                          </div>
                          <div className="text-slate-800 dark:text-slate-200 font-medium">
                            {formatDateRange(n.proposed_modification.from_date, n.proposed_modification.to_date)}{' '}
                            <span className="font-bold text-amber-600 dark:text-amber-400">
                              ({n.proposed_modification.total_days} in-between days)
                            </span>
                          </div>
                          {n.proposed_modification.remarks && (
                            <p className="text-slate-500 dark:text-slate-400 text-[11px] italic">
                              Admin Note: "{n.proposed_modification.remarks}"
                            </p>
                          )}
                        </div>
                      )}

                      {/* Interactive Action Buttons for Reduction Modification */}
                      {isReductionMod && !hasResponded && (
                        <div className="mt-4 flex flex-wrap items-center gap-2 pt-2 border-t border-slate-200/60 dark:border-slate-700/60">
                          <button
                            type="button"
                            onClick={() => handleModificationResponse(n, 'approve')}
                            disabled={actionLoadingId !== null}
                            className="px-3.5 py-1.5 bg-emerald-600 hover:bg-emerald-700 active:bg-emerald-800 disabled:opacity-50 text-white text-xs font-semibold rounded-xl flex items-center gap-1.5 shadow-xs transition-colors"
                          >
                            <Check className="w-3.5 h-3.5" />
                            <span>
                              {actionLoadingId === `${n.id}-approve` ? 'Approving...' : 'Approve Modification'}
                            </span>
                          </button>
                          <button
                            type="button"
                            onClick={() => handleModificationResponse(n, 'reject')}
                            disabled={actionLoadingId !== null}
                            className="px-3.5 py-1.5 bg-rose-50 hover:bg-rose-100 dark:bg-rose-950/50 text-rose-600 dark:text-rose-400 border border-rose-200 dark:border-rose-800 disabled:opacity-50 text-xs font-semibold rounded-xl flex items-center gap-1.5 transition-colors"
                          >
                            <X className="w-3.5 h-3.5" />
                            <span>
                              {actionLoadingId === `${n.id}-reject` ? 'Rejecting...' : 'Reject Modification'}
                            </span>
                          </button>
                        </div>
                      )}

                      {/* Responded status badge */}
                      {hasResponded && (
                        <div className="mt-3 flex items-center gap-1.5 text-xs font-medium">
                          {n.response === 'approve' || n.response === 'approved' ? (
                            <span className="inline-flex items-center gap-1 text-emerald-600 dark:text-emerald-400">
                              <CheckCircle2 className="w-3.5 h-3.5" /> Approved by you
                            </span>
                          ) : (
                            <span className="inline-flex items-center gap-1 text-rose-500 dark:text-rose-400">
                              <XCircle className="w-3.5 h-3.5" /> Declined by you
                            </span>
                          )}
                        </div>
                      )}

                      <p className="text-[11px] text-slate-400 mt-2">
                        {formatDateTime(n.created_at)}
                      </p>
                    </div>

                    {!n.is_read && !isReductionMod && (
                      <button
                        onClick={() => markRead(n.id)}
                        className="text-xs font-semibold text-blue-600 hover:text-blue-700 shrink-0"
                      >
                        Mark as read
                      </button>
                    )}
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </div>
    </div>
  );
}

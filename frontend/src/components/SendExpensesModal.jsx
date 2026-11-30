import React, { useState, useMemo, useEffect } from 'react';
import { 
  Send, X, Calendar, CheckCircle2, AlertCircle, Loader2, FileText, Mail, ShieldCheck
} from 'lucide-react';
import api from '../api/client';
import { formatMonthYear } from '../utils/dateFormat';

export default function SendExpensesModal({ isOpen, onClose, onSent, isLocked }) {
  // Compute default current month period YYYY-MM
  const currentPeriod = useMemo(() => {
    const now = new Date();
    const y = now.getFullYear();
    const m = String(now.getMonth() + 1).padStart(2, '0');
    return `${y}-${m}`;
  }, []);

  const [selectedPeriod, setSelectedPeriod] = useState(currentPeriod);
  const [isSending, setIsSending] = useState(false);
  const [error, setError] = useState('');
  const [successMsg, setSuccessMsg] = useState('');

  // Generate month options (past 12 months + next month)
  const monthOptions = useMemo(() => {
    const list = [];
    const now = new Date();
    // 1 month ahead to 12 months back
    for (let i = 1; i >= -12; i--) {
      const d = new Date(now.getFullYear(), now.getMonth() + i, 1);
      const y = d.getFullYear();
      const m = String(d.getMonth() + 1).padStart(2, '0');
      const val = `${y}-${m}`;
      const isCur = val === currentPeriod;
      list.push({
        value: val,
        formatted: `${m}/${y}`,
        label: `${m}/${y}${isCur ? ' (Current Month)' : ''}`,
        isCurrent: isCur
      });
    }
    return list;
  }, [currentPeriod]);

  useEffect(() => {
    if (isOpen) {
      setSelectedPeriod(currentPeriod);
      setError('');
      setSuccessMsg('');
      setIsSending(false);
    }
  }, [isOpen, currentPeriod]);

  if (!isOpen) return null;

  const handleSend = async () => {
    setError('');
    setSuccessMsg('');
    setIsSending(true);

    try {
      const res = await api.post('/bills/send-expenses', {
        period: selectedPeriod
      });

      if (res.data.success) {
        const msg = res.data.message || `Monthly expenses and PDF bills successfully sent to ${res.data.data?.sent_count || 'all'} students for ${formatMonthYear(selectedPeriod)}.`;
        setSuccessMsg(msg);
        if (onSent) {
          onSent(msg);
        }
        setTimeout(() => {
          onClose();
        }, 1500);
      }
    } catch (err) {
      setError(err.response?.data?.error || 'Failed to dispatch monthly expenses bills. Please verify the billing portal is locked.');
    } finally {
      setIsSending(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-900/60 backdrop-blur-xs overflow-y-auto">
      <div className="bg-white dark:bg-slate-900 rounded-3xl max-w-md w-full border border-slate-200 dark:border-slate-800 shadow-2xl overflow-hidden transition-all my-8 animate-in fade-in duration-200">
        
        {/* Header */}
        <div className="px-6 py-5 bg-gradient-to-r from-blue-600 to-indigo-700 text-white flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="p-2.5 bg-white/15 rounded-2xl backdrop-blur-xs">
              <Send className="w-5 h-5 text-white" />
            </div>
            <div>
              <h2 className="text-base font-bold tracking-tight">Send Expenses & Bills</h2>
              <p className="text-xs text-blue-100">Dispatches itemized mail & PDF bills</p>
            </div>
          </div>
          <button
            onClick={onClose}
            disabled={isSending}
            className="p-1.5 rounded-full hover:bg-white/20 text-white/80 hover:text-white transition-colors cursor-pointer disabled:opacity-50"
            aria-label="Close modal"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* Content */}
        <div className="p-6 space-y-5 text-xs">
          {error && (
            <div className="p-3 bg-rose-50 dark:bg-rose-950/50 border border-rose-200 dark:border-rose-800 rounded-2xl text-rose-700 dark:text-rose-300 flex items-start gap-2">
              <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
              <span>{error}</span>
            </div>
          )}

          {successMsg && (
            <div className="p-3 bg-emerald-50 dark:bg-emerald-950/50 border border-emerald-200 dark:border-emerald-800 rounded-2xl text-emerald-700 dark:text-emerald-300 flex items-start gap-2">
              <CheckCircle2 className="w-4 h-4 shrink-0 mt-0.5" />
              <span>{successMsg}</span>
            </div>
          )}

          <p className="text-slate-600 dark:text-slate-400 leading-relaxed">
            Choose the month whose itemized expenses and personalized PDF bills will be calculated and emailed to each registered hostel student.
          </p>

          {/* Month / Billing Period Select Tag */}
          <div className="space-y-1.5">
            <label htmlFor="billing-period-select" className="block text-xs font-bold text-slate-700 dark:text-slate-300 uppercase tracking-wider">
              Select Month / Billing Period
            </label>
            <div className="relative">
              <select
                id="billing-period-select"
                value={selectedPeriod}
                onChange={(e) => setSelectedPeriod(e.target.value)}
                disabled={isSending}
                className="w-full pl-3.5 pr-8 py-2.5 bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-xl text-sm font-semibold text-slate-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-blue-500 transition-colors cursor-pointer disabled:opacity-60"
              >
                {monthOptions.map((opt) => (
                  <option key={opt.value} value={opt.value}>
                    {opt.label}
                  </option>
                ))}
              </select>
            </div>
            <p className="text-[11px] text-slate-400 mt-1">
              Default is automatically set to the current month ({formatMonthYear(currentPeriod)}).
            </p>
          </div>

          {/* Summary Card */}
          <div className="p-4 bg-blue-50/70 dark:bg-blue-950/30 border border-blue-200/80 dark:border-blue-800/60 rounded-2xl space-y-2">
            <div className="flex items-center justify-between text-slate-700 dark:text-slate-300">
              <span className="font-medium flex items-center gap-1.5">
                <Calendar className="w-3.5 h-3.5 text-blue-600" /> Target Period:
              </span>
              <span className="font-bold text-blue-700 dark:text-blue-300 text-sm">
                {formatMonthYear(selectedPeriod)}
              </span>
            </div>

            <div className="flex items-center justify-between text-slate-700 dark:text-slate-300">
              <span className="font-medium flex items-center gap-1.5">
                <Mail className="w-3.5 h-3.5 text-blue-600" /> Delivery:
              </span>
              <span className="font-semibold text-slate-800 dark:text-slate-200">
                Email + Itemized PDF attachment
              </span>
            </div>

            <div className="flex items-center justify-between text-slate-700 dark:text-slate-300">
              <span className="font-medium flex items-center gap-1.5">
                <ShieldCheck className="w-3.5 h-3.5 text-emerald-600" /> Portal Status:
              </span>
              <span className={`font-bold ${isLocked ? 'text-emerald-600 dark:text-emerald-400' : 'text-amber-600 dark:text-amber-400'}`}>
                {isLocked ? 'Locked (Ready to Send)' : 'Unlocked (Lock required)'}
              </span>
            </div>
          </div>

          <div className="text-[11px] text-slate-500 dark:text-slate-400 italic">
            * Note: Each resident receives their personal attendance count, daily food charge (M.P.D), common amenities share, room rent, and official PDF bill sheet.
          </div>
        </div>

        {/* Footer Actions */}
        <div className="px-6 py-4 bg-slate-50 dark:bg-slate-800/50 border-t border-slate-200 dark:border-slate-800 flex items-center justify-end gap-3">
          <button
            type="button"
            onClick={onClose}
            disabled={isSending}
            className="px-4 py-2.5 rounded-xl border border-slate-200 dark:border-slate-700 text-slate-700 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-800 font-semibold text-xs transition-colors cursor-pointer disabled:opacity-50"
          >
            Cancel
          </button>
          <button
            type="button"
            onClick={handleSend}
            disabled={isSending}
            className="flex items-center gap-2 px-5 py-2.5 rounded-xl bg-blue-600 hover:bg-blue-700 text-white font-bold text-xs shadow-md transition-all cursor-pointer disabled:opacity-50"
          >
            {isSending ? (
              <>
                <Loader2 className="w-4 h-4 animate-spin" />
                <span>Sending Bills...</span>
              </>
            ) : (
              <>
                <Send className="w-4 h-4" />
                <span>Send Expenses for {formatMonthYear(selectedPeriod)}</span>
              </>
            )}
          </button>
        </div>

      </div>
    </div>
  );
}

import React, { useState, useEffect } from 'react';
import { 
  Send, X, Calendar, CheckCircle2, AlertCircle, Loader2, FileText, Mail, ShieldCheck, Database, Receipt
} from 'lucide-react';
import api from '../api/client';
import { formatMonthYear } from '../utils/dateFormat';
import { currentMonthISO } from '../utils/date';

export default function SendExpensesModal({ isOpen, onClose, onSent, isLocked }) {
  const [dbPeriods, setDbPeriods] = useState([]);
  const [periodTotals, setPeriodTotals] = useState({});
  const [activePeriod, setActivePeriod] = useState('');
  const [selectedPeriod, setSelectedPeriod] = useState('');
  const [loadingPeriods, setLoadingPeriods] = useState(false);
  const [isSending, setIsSending] = useState(false);
  const [error, setError] = useState('');
  const [successMsg, setSuccessMsg] = useState('');

  // Fetch distinct billing periods and expense totals from recorded database expenses
  useEffect(() => {
    if (!isOpen) return;

    setError('');
    setSuccessMsg('');
    setIsSending(false);
    setLoadingPeriods(true);

    const fetchPeriods = async () => {
      try {
        const res = await api.get('/bills/periods');
        if (res.data.success) {
          const periods = res.data.data.periods || [];
          const actPeriod = res.data.data.active_period || '';
          const totals = res.data.data.period_totals || {};
          setDbPeriods(periods);
          setActivePeriod(actPeriod);
          setPeriodTotals(totals);

          // Default selection: active/current month if in database, otherwise the latest recorded expense period
          if (actPeriod && periods.includes(actPeriod)) {
            setSelectedPeriod(actPeriod);
          } else if (periods.length > 0) {
            setSelectedPeriod(periods[0]);
          } else {
            setSelectedPeriod(actPeriod || currentMonthISO());
          }
        }
      } catch (err) {
        setError('Failed to load expense billing periods from database.');
      } finally {
        setLoadingPeriods(false);
      }
    };

    fetchPeriods();
  }, [isOpen]);

  if (!isOpen) return null;

  const currentSummary = periodTotals[selectedPeriod] || null;

  const handleSend = async () => {
    if (!selectedPeriod) {
      setError('Please select a billing month with recorded expenses.');
      return;
    }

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
            Choose the month from the recorded expenses in the database to calculate verified student bill splits and email detailed statements with PDF bills.
          </p>
          <p className="text-[11px] text-amber-700 dark:text-amber-300 leading-relaxed">
            Sending makes the month's bills final: its expenses and absences can't change afterwards unless the Admin reopens the month.
          </p>

          {/* Month / Billing Period Select Tag */}
          <div className="space-y-1.5">
            <label htmlFor="billing-period-select" className="block text-xs font-bold text-slate-700 dark:text-slate-300 uppercase tracking-wider">
              Select Month (Recorded Expenses)
            </label>
            
            {loadingPeriods ? (
              <div className="py-2.5 px-3.5 bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-xl text-xs text-slate-500 flex items-center gap-2">
                <Loader2 className="w-4 h-4 animate-spin text-blue-600" />
                <span>Loading expense split periods from database...</span>
              </div>
            ) : dbPeriods.length === 0 ? (
              <div className="p-3 bg-amber-50 dark:bg-amber-950/40 border border-amber-200 dark:border-amber-800 rounded-xl text-xs text-amber-700 dark:text-amber-300 flex items-center gap-2">
                <AlertCircle className="w-4 h-4 shrink-0" />
                <span>No recorded expenses found in database.</span>
              </div>
            ) : (
              <div className="relative">
                <select
                  id="billing-period-select"
                  value={selectedPeriod}
                  onChange={(e) => setSelectedPeriod(e.target.value)}
                  disabled={isSending}
                  className="w-full pl-3.5 pr-8 py-2.5 bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-xl text-sm font-semibold text-slate-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-blue-500 transition-colors cursor-pointer disabled:opacity-60"
                >
                  {dbPeriods.map((p) => {
                    const info = periodTotals[p];
                    const roomsLabel = info?.rooms?.length ? ` (Room${info.rooms.length > 1 ? 's' : ''} ${info.rooms.join(', ')})` : '';
                    const amtStr = info ? ` — ₹ ${Number(info.total_amount).toLocaleString('en-IN', { minimumFractionDigits: 2 })}` : '';
                    return (
                      <option key={p} value={p}>
                        {formatMonthYear(p)}{roomsLabel} {p === activePeriod ? '[Current]' : ''}{amtStr}
                      </option>
                    );
                  })}
                </select>
              </div>
            )}

            <p className="text-[11px] text-slate-400 mt-1 flex items-center gap-1">
              <Database className="w-3 h-3 text-blue-600" />
              <span>Loaded directly from expense split records in the database. Default is set to current month ({formatMonthYear(activePeriod || '2026-11')}).</span>
            </p>
          </div>

          {/* Summary Card with Total Amount */}
          <div className="p-4 bg-blue-50/70 dark:bg-blue-950/30 border border-blue-200/80 dark:border-blue-800/60 rounded-2xl space-y-2.5">
            <div className="flex items-center justify-between text-slate-700 dark:text-slate-300">
              <span className="font-medium flex items-center gap-1.5">
                <Calendar className="w-3.5 h-3.5 text-blue-600" /> Target Period:
              </span>
              <span className="font-bold text-blue-700 dark:text-blue-300 text-sm">
                {formatMonthYear(selectedPeriod) || '—'}
              </span>
            </div>

            {/* Total Amount of Expenses for Selected Month */}
            <div className="flex items-center justify-between p-2.5 bg-white dark:bg-slate-900/80 rounded-xl border border-blue-200/60 dark:border-blue-800/40">
              <div>
                <span className="text-[11px] font-bold text-slate-700 dark:text-slate-300 flex items-center gap-1.5 uppercase tracking-wider">
                  <Receipt className="w-3.5 h-3.5 text-emerald-600" /> Total Month Expenses
                </span>
                <span className="text-[10px] text-slate-400 font-normal">
                  {currentSummary?.expense_count ? `${currentSummary.expense_count} recorded expenses in DB` : 'Recorded expenses in DB'}
                </span>
              </div>
              <span className="font-black text-emerald-600 dark:text-emerald-400 text-base">
                ₹ {Number(currentSummary?.total_amount || 0).toLocaleString('en-IN', { minimumFractionDigits: 2 })}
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
            disabled={isSending || loadingPeriods || dbPeriods.length === 0}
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

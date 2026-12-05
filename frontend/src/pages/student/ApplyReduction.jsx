import React, { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { Calendar, AlertCircle, CheckCircle2, Clock, Lock } from 'lucide-react';
import api from '../../api/client';

const ISO_DATE_RE = /^\d{4}-\d{2}-\d{2}$/;

function parseStrictIsoDate(str) {
  if (!ISO_DATE_RE.test(str || '')) return null;
  const [y, m, d] = str.split('-').map(Number);
  const dt = new Date(Date.UTC(y, m - 1, d));
  if (dt.getUTCFullYear() !== y || dt.getUTCMonth() !== m - 1 || dt.getUTCDate() !== d) return null;
  return dt;
}

function addIsoDays(isoStr, days) {
  const dt = parseStrictIsoDate(isoStr);
  if (!dt) return '';
  dt.setUTCDate(dt.getUTCDate() + days);
  return dt.toISOString().slice(0, 10);
}

function getPeriodFromBounds(period) {
  if (!/^\d{4}-\d{2}$/.test(period || '')) {
    const now = new Date();
    period = `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, '0')}`;
  }
  const [y, m] = period.split('-').map(Number);
  const firstDay = `${String(y).padStart(4, '0')}-${String(m).padStart(2, '0')}-01`;
  const lastDate = new Date(Date.UTC(y, m, 0)).toISOString().slice(0, 10);
  const prevY = m === 1 ? y - 1 : y;
  const prevM = m === 1 ? 12 : m - 1;
  const nextY = m === 12 ? y + 1 : y;
  const nextM = m === 12 ? 1 : m + 1;
  const prevMonthStart = `${String(prevY).padStart(4, '0')}-${String(prevM).padStart(2, '0')}-01`;
  const nextMonthEnd = new Date(Date.UTC(nextY, nextM, 0)).toISOString().slice(0, 10);
  // First day away (fromDate + 1) must fall in `period`, so fromDate can start 1 day before the 1st
  return { fromMin: addIsoDays(firstDay, -1), fromMax: lastDate, prevMonthStart, nextMonthEnd };
}

export default function ApplyReduction() {
  const [fromDate, setFromDate] = useState('');
  const [toDate, setToDate] = useState('');
  const [reason, setReason] = useState('');
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');
  const [loading, setLoading] = useState(false);
  const [isLocked, setIsLocked] = useState(false);
  // Minimum duration is an Admin setting; 4 days is only the fallback until it loads
  const [minDays, setMinDays] = useState(4);
  const [maxDays, setMaxDays] = useState(31);
  const [billingPeriod, setBillingPeriod] = useState('');
  const navigate = useNavigate();

  useEffect(() => {
    const checkLockStatus = async () => {
      try {
        const res = await api.get('/reductions/lock-status');
        if (res.data.success) {
          if (res.data.data.is_locked) setIsLocked(true);
          if (res.data.data.billing_period) setBillingPeriod(res.data.data.billing_period);
          if (res.data.data.max_reduction_days) setMaxDays(res.data.data.max_reduction_days);
        }
      } catch (e) {
        // ignore
      }
    };
    checkLockStatus();
    api.get('/students/me/dashboard')
      .then((res) => {
        const configured = res.data?.data?.metrics?.min_reduction_days;
        if (configured) setMinDays(configured);
      })
      .catch(() => {});
  }, []);

  const { fromMin, fromMax, prevMonthStart, nextMonthEnd } = getPeriodFromBounds(billingPeriod);
  const parsedFrom = parseStrictIsoDate(fromDate);
  const parsedTo = parseStrictIsoDate(toDate);
  const fromInBounds = Boolean(parsedFrom && fromDate >= fromMin && fromDate <= fromMax);
  const toMin = addIsoDays(fromInBounds ? fromDate : fromMin, minDays + 1);
  const maxByDuration = addIsoDays(fromInBounds ? fromDate : fromMax, maxDays + 1);
  const toMax = maxByDuration && maxByDuration < nextMonthEnd ? maxByDuration : nextMonthEnd;
  const toInBounds = Boolean(parsedTo && toDate >= prevMonthStart && toDate <= toMax && (!parsedFrom || parsedTo > parsedFrom));

  // Calculate in-between calendar days: exclusive of both start and end days
  // Example: 22/11/2026 to 29/11/2026 = 6 days
  let calculatedDays = 0;
  if (parsedFrom && parsedTo && parsedTo > parsedFrom) {
    const diffTime = parsedTo.getTime() - parsedFrom.getTime();
    const diffDays = Math.round(diffTime / (1000 * 3600 * 24));
    calculatedDays = Math.max(0, diffDays - 1);
  }
  const exceedsMaxDays = calculatedDays > maxDays;
  const outOfMonthWindow = Boolean(
    (fromDate && !fromInBounds) ||
    (toDate && (!parsedTo || toDate < prevMonthStart || toDate > nextMonthEnd))
  );
  const hasInvalidDates = Boolean(
    outOfMonthWindow ||
    (toDate && !toInBounds) ||
    exceedsMaxDays
  );

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    setSuccess('');

    if (isLocked) {
      setError('Reduction applications are currently locked by administration.');
      return;
    }

    if (!fromInBounds) {
      setError(`From Date must start within the current billing month (${fromMin} to ${fromMax}).`);
      return;
    }

    if (!parsedTo || parsedTo <= parsedFrom) {
      setError('Please enter a valid To Date strictly after From Date.');
      return;
    }

    if (outOfMonthWindow) {
      setError(`Only previous, current, and next month dates (${prevMonthStart} to ${nextMonthEnd}) are allowed.`);
      return;
    }

    if (calculatedDays < minDays) {
      setError(`Minimum reduction duration is ${minDays} continuous in-between days (travel dates are not counted).`);
      return;
    }

    if (exceedsMaxDays) {
      setError(`Invalid date range: reduction duration cannot exceed ${maxDays} days.`);
      return;
    }

    setLoading(true);
    try {
      const res = await api.post('/reductions/apply', {
        from_date: fromDate,
        to_date: toDate,
        reason
      });
      if (res.data.success) {
        setSuccess(`Reduction request submitted for ${res.data.data.total_days} in-between days. Status: Pending Mess approval.`);
        setTimeout(() => navigate('/student/reductions'), 2000);
      }
    } catch (err) {
      setError(err.response?.data?.error || 'Failed to submit reduction.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="max-w-2xl mx-auto space-y-6">
      <div className="bg-white dark:bg-slate-900 rounded-3xl p-8 border border-slate-200 dark:border-slate-800 shadow-xs">
        <div className="flex items-center gap-3 mb-6">
          <div className="p-3 bg-blue-50 dark:bg-blue-950 text-blue-600 rounded-2xl">
            <Calendar className="w-6 h-6" />
          </div>
          <div>
            <h1 className="text-xl font-bold text-slate-900 dark:text-white">Apply for Mess Reduction</h1>
            <p className="text-xs text-slate-500 dark:text-slate-400">
              Hostel Rule: Minimum {minDays} days, Maximum {maxDays} in-between days (exclusive of travel dates). Example: 22/11/2026 to 29/11/2026 = 6 days.
            </p>
            <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">
              Your first day away must be in the current month, but the absence may continue into later months.
              Each month's bill only counts that month's days away.
            </p>
          </div>
        </div>

        {isLocked && (
          <div className="mb-5 p-4 bg-rose-50 dark:bg-rose-950/60 border border-rose-300 dark:border-rose-800 rounded-2xl text-xs font-semibold text-rose-700 dark:text-rose-300 flex items-center gap-2.5">
            <Lock className="w-5 h-5 shrink-0 text-rose-600 dark:text-rose-400" />
            <div>
              <p className="font-bold">Reductions Applications Locked</p>
              <p className="text-[11px] font-normal text-rose-600 dark:text-rose-300 mt-0.5">
                The hostel administration has locked reduction applications for the current period. New submissions are currently disabled.
              </p>
            </div>
          </div>
        )}

        {error && (
          <div className="mb-5 p-3.5 bg-rose-50 dark:bg-rose-950 border border-rose-200 dark:border-rose-800 rounded-2xl text-sm text-rose-600 dark:text-rose-400 flex items-center gap-2">
            <AlertCircle className="w-4 h-4 shrink-0" />
            <span>{error}</span>
          </div>
        )}

        {success && (
          <div className="mb-5 p-3.5 bg-emerald-50 dark:bg-emerald-950 border border-emerald-200 dark:border-emerald-800 rounded-2xl text-sm text-emerald-600 dark:text-emerald-400 flex items-center gap-2">
            <CheckCircle2 className="w-4 h-4 shrink-0" />
            <span>{success}</span>
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-5">
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 uppercase tracking-wider mb-1.5">
                From Date
              </label>
              <input
                type="date"
                required
                disabled={isLocked}
                min={fromMin}
                max={fromMax}
                value={fromDate}
                onChange={(e) => setFromDate(e.target.value)}
                className={`w-full px-4 py-2.5 bg-slate-50 dark:bg-slate-800 border rounded-xl text-sm text-slate-900 dark:text-white focus:outline-none focus:ring-2 disabled:opacity-50 ${
                  fromDate && !fromInBounds
                    ? 'border-rose-500 focus:ring-rose-500'
                    : 'border-slate-200 dark:border-slate-700 focus:ring-blue-500'
                }`}
              />
              {fromDate && !fromInBounds && (
                <p className="text-[11px] text-rose-500 mt-1">
                  Old or out-of-range date. Allowed: {fromMin} to {fromMax}.
                </p>
              )}
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 uppercase tracking-wider mb-1.5">
                To Date
              </label>
              <input
                type="date"
                required
                disabled={isLocked}
                min={toMin}
                max={toMax}
                value={toDate}
                onChange={(e) => setToDate(e.target.value)}
                className={`w-full px-4 py-2.5 bg-slate-50 dark:bg-slate-800 border rounded-xl text-sm text-slate-900 dark:text-white focus:outline-none focus:ring-2 disabled:opacity-50 ${
                  toDate && !toInBounds
                    ? 'border-rose-500 focus:ring-rose-500'
                    : 'border-slate-200 dark:border-slate-700 focus:ring-blue-500'
                }`}
              />
              {toDate && !toInBounds && (
                <p className="text-[11px] text-rose-500 mt-1">
                  Only previous, current, and next month dates up to {toMax} are allowed.
                </p>
              )}
            </div>
          </div>

          {/* In-between calculation summary box */}
          <div className="p-4 bg-slate-50 dark:bg-slate-800/60 rounded-2xl border border-slate-200/80 dark:border-slate-700/80 flex items-center justify-between">
            <div className="flex items-center gap-2 text-sm text-slate-600 dark:text-slate-300">
              <Clock className="w-4 h-4 text-blue-500" />
              <span>Calculated In-Between Duration:</span>
            </div>
            <div className="text-right">
              <span className={`text-lg font-bold ${hasInvalidDates ? 'text-rose-600 dark:text-rose-400' : calculatedDays >= minDays ? 'text-emerald-600 dark:text-emerald-400' : 'text-slate-900 dark:text-white'}`}>
                {hasInvalidDates ? 'Invalid Date Range' : `${calculatedDays} Days`}
              </span>
              {!hasInvalidDates && calculatedDays > 0 && calculatedDays < minDays && (
                <p className="text-[11px] text-rose-500">Minimum {minDays} in-between days required</p>
              )}
              {exceedsMaxDays && (
                <p className="text-[11px] text-rose-500">Maximum {maxDays} days allowed — please enter a valid date</p>
              )}
              {outOfMonthWindow && (
                <p className="text-[11px] text-rose-500">Only previous, current &amp; next month dates are valid</p>
              )}
            </div>
          </div>

          <div>
            <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 uppercase tracking-wider mb-1.5">
              Reason for Absence
            </label>
            <textarea
              required
              rows={3}
              disabled={isLocked}
              value={reason}
              onChange={(e) => setReason(e.target.value)}
              placeholder="e.g. Attending family function / Academic conference"
              className="w-full px-4 py-2.5 bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-xl text-sm text-slate-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-blue-500 disabled:opacity-50"
            />
          </div>

          <button
            type="submit"
            disabled={loading || calculatedDays < minDays || hasInvalidDates || isLocked}
            className="w-full py-3 bg-blue-600 hover:bg-blue-700 text-white font-semibold rounded-xl text-sm shadow-md transition-colors disabled:opacity-50 cursor-pointer"
          >
            {loading ? 'Submitting...' : isLocked ? 'Applications Locked' : 'Submit Reduction Request'}
          </button>
        </form>
      </div>
    </div>
  );
}

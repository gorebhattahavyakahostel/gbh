import React, { useState, useEffect } from 'react';
import { 
  Receipt, Calendar, Info, Clock, AlertTriangle, 
  CheckCircle2, Download, HelpCircle, Utensils, Users, Home, ArrowRight 
} from 'lucide-react';
import api from '../../api/client';
import useBillingPeriods from '../../hooks/useBillingPeriods';
import { formatMonthYear } from '../../utils/dateFormat';

export default function MyBill() {
  // Months come from the server (the list was hard-coded to Sep-Nov 2026)
  const { periods, activePeriod, loaded } = useBillingPeriods();
  const [period, setPeriod] = useState('');
  const [billData, setBillData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [showFormulaInfo, setShowFormulaInfo] = useState(false);
  const [isLocked, setIsLocked] = useState(false);

  const fetchLockStatus = async () => {
    try {
      const res = await api.get('/reductions/lock-status');
      if (res.data.success) {
        setIsLocked(Boolean(res.data.data.is_locked));
      }
    } catch (e) {
      // ignore
    }
  };

  const fetchMyBill = async (targetPeriod) => {
    setLoading(true);
    setError('');
    try {
      const res = await api.get(`/bills/my-bill?period=${targetPeriod}`);
      if (res.data.success) {
        setBillData(res.data.data);
      }
    } catch (err) {
      setError(err.response?.data?.error || 'Failed to retrieve bill for this month.');
      setBillData(null);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (loaded && !period) setPeriod(activePeriod);
  }, [loaded]);

  useEffect(() => {
    if (!period) return;
    fetchMyBill(period);
    fetchLockStatus();
  }, [period]);

  const student = billData?.student;
  const summary = billData?.summary;
  const rules = billData?.payment_rules;

  return (
    <div className="max-w-4xl mx-auto space-y-6">
      {/* Header & Month Selector */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold text-slate-900 dark:text-white flex items-center gap-2">
            <Receipt className="w-5 h-5 text-blue-600" />
            <span>Monthly Mess & Room Bill</span>
          </h1>
          <p className="text-xs text-slate-500 dark:text-slate-400">
            Institutional bill breakdown based on attendance, daily food cost, common charges, and room rent
          </p>
        </div>

        <div className="flex items-center gap-2">
          <span className="text-xs font-semibold text-slate-400">Billing Month:</span>
          <select
            value={period}
            onChange={(e) => setPeriod(e.target.value)}
            className="px-3 py-1.5 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl text-xs font-semibold text-slate-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-blue-500"
          >
            {periods.map((p) => (
              <option key={p} value={p}>
                {formatMonthYear(p)}{p === activePeriod ? ' (Active)' : ''}
              </option>
            ))}
          </select>
        </div>
      </div>

      {error && (
        <div className="p-4 bg-amber-50 dark:bg-amber-950/40 border border-amber-200 dark:border-amber-800 rounded-2xl text-xs text-amber-800 dark:text-amber-200 flex items-center gap-2">
          <AlertTriangle className="w-4 h-4 shrink-0 text-amber-600" />
          <span>{error}</span>
        </div>
      )}

      {loading ? (
        <div className="flex items-center justify-center min-h-[300px]">
          <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-blue-600"></div>
        </div>
      ) : student ? (
        <>
          {/* Important Testing Verification Notice */}
          <div className="p-4 bg-amber-50 dark:bg-amber-950/50 border border-amber-300 dark:border-amber-700/60 rounded-2xl text-xs text-amber-900 dark:text-amber-200 flex items-start gap-2.5 shadow-xs">
            <AlertTriangle className="w-4 h-4 text-amber-600 shrink-0 mt-0.5" />
            <p className="font-bold leading-relaxed">
              Hostel and mess bills displayed on this portal are currently under testing and may be inaccurate. Please verify your actual due amount with the official hostel mess bill before paying.
            </p>
          </div>

          {/* Hero Total Card */}
          <div className="relative overflow-hidden bg-gradient-to-br from-blue-600 via-indigo-600 to-slate-900 text-white rounded-3xl p-6 sm:p-8 shadow-xl">
            <div className="absolute right-0 top-0 translate-x-12 -translate-y-8 w-64 h-64 bg-white/10 rounded-full blur-2xl pointer-events-none"></div>

            <div className="relative z-10 flex flex-col md:flex-row md:items-center justify-between gap-6">
              <div className="space-y-2">
                <div className="inline-flex items-center gap-1.5 px-3 py-1 bg-white/20 backdrop-blur-md rounded-full text-[11px] font-semibold text-white">
                  <Calendar className="w-3.5 h-3.5" />
                  <span>Statement for {period}</span>
                </div>
                <div className="flex items-center gap-2">
                  <p className="text-sm text-blue-100 font-medium">Total Amount Payable</p>
                  {!isLocked && (
                    <span className="inline-flex items-center px-2 py-0.5 rounded-full text-[10px] font-bold bg-amber-400 text-slate-900 shadow-xs uppercase tracking-wider">
                      Estimated Cost
                    </span>
                  )}
                </div>
                <h2 className="text-4xl sm:text-5xl font-black tracking-tight">
                  ₹ {student.total_payable.toLocaleString('en-IN', { minimumFractionDigits: 2 })}
                </h2>
                <p className="text-xs text-blue-200 flex items-center gap-2 pt-1">
                  <span>Resident: <b>{student.name}</b></span>
                  <span>&bull;</span>
                  <span>Room: <b>{student.hostel_room_number}</b></span>
                  <span>&bull;</span>
                  <span>ID: <b>{student.student_id}</b></span>
                </p>
              </div>

              <div className="bg-white/10 backdrop-blur-md border border-white/20 rounded-2xl p-4 sm:min-w-[240px] space-y-2 text-xs">
                <div className="flex items-center justify-between">
                  <span className="text-blue-100">Mess Bill:</span>
                  <span className="font-bold text-white">₹ {student.mess_bill.toLocaleString('en-IN')}</span>
                </div>
                <div className="flex items-center justify-between">
                  <span className="text-blue-100">Room Rent:</span>
                  <span className="font-bold text-white">₹ {student.room_rent.toLocaleString('en-IN', { minimumFractionDigits: 2 })}</span>
                </div>
                <div className="border-t border-white/20 pt-2 flex items-center justify-between font-bold">
                  <span>Due Date:</span>
                  <span className="text-amber-300">{rules?.due_date_formatted || '10th of next month'}</span>
                </div>
              </div>
            </div>
          </div>

          {/* 4 Pillars Breakdown Grid */}
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            {/* Pillar 1: Days Present */}
            <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl p-4 shadow-xs space-y-2">
              <div className="flex items-center justify-between">
                <span className="text-xs font-semibold text-slate-500 uppercase">Days in Hostel</span>
                <div className="w-7 h-7 rounded-lg bg-blue-50 dark:bg-blue-950 text-blue-600 flex items-center justify-center">
                  <Calendar className="w-4 h-4" />
                </div>
              </div>
              <h3 className="text-2xl font-bold text-slate-900 dark:text-white">
                {student.days_present} <span className="text-xs font-normal text-slate-400">/ {student.days_in_month} days</span>
              </h3>
              <p className="text-[11px] text-slate-500">
                {student.reduction_days > 0 ? (
                  <span className="text-emerald-600 font-semibold">{student.reduction_days} days reduction approved</span>
                ) : (
                  <span>Full month present (0 reductions)</span>
                )}
              </p>
            </div>

            {/* Pillar 2: Food Cost Share */}
            <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl p-4 shadow-xs space-y-2">
              <div className="flex items-center justify-between">
                <span className="text-xs font-semibold text-slate-500 uppercase">Food Cost Share</span>
                <div className="w-7 h-7 rounded-lg bg-emerald-50 dark:bg-emerald-950 text-emerald-600 flex items-center justify-center">
                  <Utensils className="w-4 h-4" />
                </div>
              </div>
              <h3 className="text-2xl font-bold text-slate-900 dark:text-white">
                ₹ {student.food_cost.toLocaleString('en-IN', { minimumFractionDigits: 2 })}
              </h3>
              <p className="text-[11px] text-slate-500">
                {student.days_present} days &times; ₹{student.mpd.toFixed(2)}/day (M.P.D)
              </p>
            </div>

            {/* Pillar 3: Common Charge */}
            <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl p-4 shadow-xs space-y-2">
              <div className="flex items-center justify-between">
                <span className="text-xs font-semibold text-slate-500 uppercase">Common Charge</span>
                <div className="w-7 h-7 rounded-lg bg-amber-50 dark:bg-amber-950 text-amber-600 flex items-center justify-center">
                  <Users className="w-4 h-4" />
                </div>
              </div>
              <h3 className="text-2xl font-bold text-slate-900 dark:text-white">
                ₹ {student.common_cost.toLocaleString('en-IN', { minimumFractionDigits: 2 })}
              </h3>
              <p className="text-[11px] text-slate-500">
                Shared equally by all {summary?.student_count} residents
              </p>
            </div>

            {/* Pillar 4: Room Rent */}
            <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl p-4 shadow-xs space-y-2">
              <div className="flex items-center justify-between">
                <span className="text-xs font-semibold text-slate-500 uppercase">Room Rent</span>
                <div className="w-7 h-7 rounded-lg bg-purple-50 dark:bg-purple-950 text-purple-600 flex items-center justify-center">
                  <Home className="w-4 h-4" />
                </div>
              </div>
              <h3 className="text-2xl font-bold text-slate-900 dark:text-white">
                ₹ {student.room_rent.toLocaleString('en-IN', { minimumFractionDigits: 2 })}
              </h3>
              <p className="text-[11px] text-slate-500">
                Fixed room allocation fee
              </p>
            </div>
          </div>

          {/* Itemized Calculation Reconciliation Box */}
          <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-3xl p-6 shadow-xs space-y-4">
            <div className="flex items-center justify-between">
              <h3 className="text-sm font-bold text-slate-900 dark:text-white flex items-center gap-2">
                <Info className="w-4 h-4 text-blue-600" />
                <span>Calculation Ledger & Breakdown</span>
              </h3>
              <button
                type="button"
                onClick={() => setShowFormulaInfo(!showFormulaInfo)}
                className="text-xs text-blue-600 dark:text-blue-400 hover:underline flex items-center gap-1"
              >
                <HelpCircle className="w-3.5 h-3.5" />
                <span>{showFormulaInfo ? 'Hide Formula' : 'How is this split?'}</span>
              </button>
            </div>

            {showFormulaInfo && (
              <div className="p-4 bg-slate-50 dark:bg-slate-800/60 rounded-2xl text-xs text-slate-700 dark:text-slate-300 space-y-2 border border-slate-200 dark:border-slate-700">
                <p className="font-bold text-slate-900 dark:text-white">Official GBH Split Formula:</p>
                <ul className="list-disc list-inside space-y-1 text-[11px]">
                  <li><b>Food Cost (Group A)</b>: Covers vegetables, coconut, provisions, and milk. Divided by total student-days to get <b>M.P.D (₹{student.mpd}/day)</b>. You only pay for days you are physically in the hostel!</li>
                  <li><b>Common Cost (Group B)</b>: Covers gas cylinders, cook & sweeper wages, electricity, newspaper, cleaning, and waste disposal. Divided equally among all students (<b>₹{student.common_cost}</b>).</li>
                  <li><b>Mess Bill</b>: Round((Days in hostel &times; M.P.D) + Common charge, 0)</li>
                  <li><b>Total Payable</b>: Mess Bill + Room Rent (₹1,200 standard, ₹2,000 for Room 301).</li>
                </ul>
              </div>
            )}

            <div className="divide-y divide-slate-100 dark:divide-slate-800 text-xs">
              <div className="py-2.5 flex items-center justify-between">
                <div>
                  <span className="font-semibold text-slate-900 dark:text-white">1. Food Cost (M.P.D Share)</span>
                  <p className="text-[11px] text-slate-500">
                    {student.days_present} days present &times; ₹{student.mpd.toFixed(2)} per day
                  </p>
                </div>
                <span className="font-semibold text-slate-900 dark:text-white">
                  ₹ {student.food_cost.toFixed(2)}
                </span>
              </div>

              <div className="py-2.5 flex items-center justify-between">
                <div>
                  <span className="font-semibold text-slate-900 dark:text-white">2. Common Operational Charge</span>
                  <p className="text-[11px] text-slate-500">
                    Gas, cook, sweeper, power, cleaning &bull; Equal share
                  </p>
                </div>
                <span className="font-semibold text-slate-900 dark:text-white">
                  ₹ {student.common_cost.toFixed(2)}
                </span>
              </div>

              <div className="py-2.5 flex items-center justify-between bg-slate-50/50 dark:bg-slate-800/30 px-3 rounded-xl font-bold">
                <span className="text-slate-900 dark:text-white">Subtotal: Total Mess Bill (Rounded to Nearest Rupee)</span>
                <span className="text-blue-600 dark:text-blue-400">
                  ₹ {student.mess_bill.toLocaleString('en-IN')}
                </span>
              </div>

              <div className="py-2.5 flex items-center justify-between">
                <div>
                  <span className="font-semibold text-slate-900 dark:text-white">3. Room Rent Allocation</span>
                  <p className="text-[11px] text-slate-500">
                    Room {student.hostel_room_number} monthly residence fee
                  </p>
                </div>
                <span className="font-semibold text-slate-900 dark:text-white">
                  ₹ {student.room_rent.toLocaleString('en-IN', { minimumFractionDigits: 2 })}
                </span>
              </div>

              <div className="pt-3 flex items-center justify-between text-sm font-black border-t-2 border-slate-900 dark:border-white">
                <span className="text-slate-900 dark:text-white flex items-center gap-2">
                  <span>Grand Total Payable</span>
                  {!isLocked && (
                    <span className="inline-flex items-center px-2 py-0.5 rounded-full text-[10px] font-bold bg-amber-100 text-amber-800 dark:bg-amber-950 dark:text-amber-300 border border-amber-300 dark:border-amber-700 uppercase tracking-wider font-sans">
                      Estimated Cost
                    </span>
                  )}
                </span>
                <span className="text-emerald-600 dark:text-emerald-400 text-base">
                  ₹ {student.total_payable.toLocaleString('en-IN', { minimumFractionDigits: 2 })}
                </span>
              </div>
            </div>
          </div>

          {/* Payment Notice & Fine Schedule Card */}
          <div className="p-5 bg-gradient-to-r from-amber-50 to-orange-50 dark:from-amber-950/30 dark:to-orange-950/30 border border-amber-200 dark:border-amber-800 rounded-3xl text-xs space-y-3">
            <div className="flex items-center gap-2 text-amber-800 dark:text-amber-200 font-bold">
              <Clock className="w-4 h-4 text-amber-600" />
              <span>Official Payment Schedule & Rules (from Bill Sheet)</span>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 text-[11px]">
              <div className="p-3 bg-white/70 dark:bg-slate-900/60 rounded-xl border border-amber-200/50 dark:border-amber-800/50">
                <span className="text-slate-500">Last Date of Payment</span>
                <p className="text-sm font-bold text-slate-900 dark:text-white mt-0.5">
                  {rules?.due_date_formatted || '10th of next month'}
                </p>
                <p className="text-[10px] text-slate-400 mt-0.5">Pay in cash to {rules?.payable_to || 'R S Hegde'}</p>
              </div>

              <div className="p-3 bg-white/70 dark:bg-slate-900/60 rounded-xl border border-amber-200/50 dark:border-amber-800/50">
                <span className="text-slate-500">Initial Late Fine</span>
                <p className="text-sm font-bold text-amber-600 dark:text-amber-400 mt-0.5">
                  ₹10 per day
                </p>
                <p className="text-[10px] text-slate-400 mt-0.5">Applies from 11th to 15th</p>
              </div>

              <div className="p-3 bg-white/70 dark:bg-slate-900/60 rounded-xl border border-amber-200/50 dark:border-amber-800/50">
                <span className="text-slate-500">Extended Late Fine</span>
                <p className="text-sm font-bold text-rose-600 dark:text-rose-400 mt-0.5">
                  ₹20 per day
                </p>
                <p className="text-[10px] text-slate-400 mt-0.5">Applies after the 15th to any unpaid bill</p>
              </div>
            </div>
          </div>
        </>
      ) : null}
    </div>
  );
}

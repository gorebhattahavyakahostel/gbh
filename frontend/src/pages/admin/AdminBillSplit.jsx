import React, { useState, useEffect } from 'react';
import { 
  Receipt, Download, Search, CheckCircle2, AlertCircle, 
  Filter, Utensils, Users, Home, Calculator, FileSpreadsheet, ArrowUpDown 
} from 'lucide-react';
import api from '../../api/client';
import { formatMonthYear } from '../../utils/dateFormat';
import { currentMonthISO } from '../../utils/date';

export default function AdminBillSplit() {
  // Real months from the server (these used to be hard-coded to '2026-11')
  const [period, setPeriod] = useState(currentMonthISO());
  const [availablePeriods, setAvailablePeriods] = useState([currentMonthISO()]);
  const [activePeriod, setActivePeriod] = useState('');
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [search, setSearch] = useState('');
  const [downloading, setDownloading] = useState(false);

  useEffect(() => {
    const fetchPeriods = async () => {
      try {
        const res = await api.get('/bills/periods');
        if (res.data.success && res.data.data.periods?.length > 0) {
          const active = res.data.data.active_period;
          // The active month is selectable even before its first expense is recorded
          setAvailablePeriods(Array.from(new Set([active, ...res.data.data.periods].filter(Boolean))).sort().reverse());
          if (active) {
            setActivePeriod(active);
            setPeriod(active);
          }
        }
      } catch (e) {
        // keep fallback
      }
    };
    fetchPeriods();
  }, []);

  const fetchSplit = async (targetPeriod) => {
    setLoading(true);
    setError('');
    try {
      const res = await api.get(`/bills/split?period=${targetPeriod}`);
      if (res.data.success) {
        setData(res.data.data);
      }
    } catch (err) {
      setError(err.response?.data?.error || 'Failed to calculate bill split.');
      setData(null);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchSplit(period);
  }, [period]);

  const handleDownloadPdf = async () => {
    setDownloading(true);
    try {
      const res = await api.get(`/bills/export.pdf?period=${period}`, { responseType: 'blob' });
      const url = window.URL.createObjectURL(new Blob([res.data], { type: 'application/pdf' }));
      const link = document.createElement('a');
      link.href = url;
      link.setAttribute('download', `GBH_Bill_Sheet_${period}.pdf`);
      document.body.appendChild(link);
      link.click();
      link.remove();
    } catch (e) {
      alert('Failed to download bill sheet PDF.');
    } finally {
      setDownloading(false);
    }
  };

  const summary = data?.summary;
  const students = data?.students || [];

  const filteredStudents = students.filter(s => 
    s.name.toLowerCase().includes(search.toLowerCase()) ||
    String(s.hostel_room_number).includes(search) ||
    s.student_id.toLowerCase().includes(search.toLowerCase())
  );

  return (
    <div className="space-y-6">
      {/* Top Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold text-slate-900 dark:text-white flex items-center gap-2">
            <Calculator className="w-5 h-5 text-blue-600" />
            <span>Monthly Mess & Rent Bill Split Sheet</span>
          </h1>
          <p className="text-xs text-slate-500 dark:text-slate-400">
            Official GBH formula: (Days Present &times; M.P.D) + Equal Common Charge + Room Rent
          </p>
        </div>

        <div className="flex items-center gap-3">
          <div className="flex items-center gap-2 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl px-3 py-1.5 shadow-xs">
            <span className="text-xs text-slate-400">Month:</span>
            <select
              value={period}
              onChange={(e) => setPeriod(e.target.value)}
              className="bg-transparent text-xs font-semibold text-slate-900 dark:text-white focus:outline-none cursor-pointer"
            >
              {availablePeriods.map((p) => (
                <option key={p} value={p}>
                  {formatMonthYear(p)} {p === activePeriod ? '(Active)' : ''}
                </option>
              ))}
            </select>
          </div>

          <button
            onClick={handleDownloadPdf}
            disabled={downloading || !data}
            className="flex items-center gap-2 px-4 py-2 bg-blue-600 hover:bg-blue-700 text-white rounded-xl text-xs font-semibold shadow-md transition-all disabled:opacity-50"
          >
            <Download className="w-4 h-4" />
            <span>{downloading ? 'Exporting PDF...' : 'Download Official PDF Sheet'}</span>
          </button>
        </div>
      </div>

      {error && (
        <div className="p-4 bg-rose-50 text-rose-600 text-xs rounded-2xl flex items-center gap-2 border border-rose-200">
          <AlertCircle className="w-4 h-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {loading ? (
        <div className="flex items-center justify-center min-h-[350px]">
          <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-blue-600"></div>
        </div>
      ) : data ? (
        <>
          {/* Key Metric Highlights */}
          <div className="grid grid-cols-2 md:grid-cols-4 lg:grid-cols-6 gap-3">
            <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl p-4 shadow-xs">
              <span className="text-[10px] font-semibold text-slate-400 uppercase">Food Cost</span>
              <h3 className="text-lg font-bold text-slate-900 dark:text-white mt-1">
                ₹ {summary?.total_food_cost?.toLocaleString('en-IN', { minimumFractionDigits: 2 })}
              </h3>
              <p className="text-[10px] text-slate-500">Veg, coconut, provision, milk</p>
            </div>

            <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl p-4 shadow-xs">
              <span className="text-[10px] font-semibold text-slate-400 uppercase">Common Cost</span>
              <h3 className="text-lg font-bold text-slate-900 dark:text-white mt-1">
                ₹ {summary?.total_common_cost?.toLocaleString('en-IN', { minimumFractionDigits: 2 })}
              </h3>
              <p className="text-[10px] text-slate-500">Gas, staff, power, waste, etc.</p>
            </div>

            <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl p-4 shadow-xs">
              <span className="text-[10px] font-semibold text-slate-400 uppercase">Student-Days</span>
              <h3 className="text-lg font-bold text-slate-900 dark:text-white mt-1">
                {data.total_student_days}
              </h3>
              <p className="text-[10px] text-slate-500">Across {data.student_count} residents</p>
            </div>

            <div className="bg-white dark:bg-slate-900 border border-blue-200 dark:border-blue-800 rounded-2xl p-4 shadow-xs bg-blue-50/30 dark:bg-blue-950/20">
              <span className="text-[10px] font-bold text-blue-600 uppercase">M.P.D (Food/Day)</span>
              <h3 className="text-xl font-black text-blue-600 dark:text-blue-400 mt-1">
                ₹ {summary?.mpd?.toFixed(2)}
              </h3>
              <p className="text-[10px] text-slate-500">Food &divide; Student-Days</p>
            </div>

            <div className="bg-white dark:bg-slate-900 border border-amber-200 dark:border-amber-800 rounded-2xl p-4 shadow-xs bg-amber-50/30 dark:bg-amber-950/20">
              <span className="text-[10px] font-bold text-amber-600 uppercase">Common / Student</span>
              <h3 className="text-xl font-black text-amber-600 dark:text-amber-400 mt-1">
                ₹ {summary?.common_charge?.toFixed(2)}
              </h3>
              <p className="text-[10px] text-slate-500">Equal per student</p>
            </div>

            <div className="bg-white dark:bg-slate-900 border border-emerald-200 dark:border-emerald-800 rounded-2xl p-4 shadow-xs bg-emerald-50/30 dark:bg-emerald-950/20">
              <span className="text-[10px] font-bold text-emerald-600 uppercase">Grand Total Payable</span>
              <h3 className="text-lg font-black text-emerald-600 dark:text-emerald-400 mt-1">
                ₹ {summary?.grand_total_payable?.toLocaleString('en-IN', { minimumFractionDigits: 0 })}
              </h3>
              <p className="text-[10px] text-slate-500">Mess + Room Rent</p>
            </div>
          </div>

          {/* Reconciliation Status Alert */}
          <div className="p-4 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl flex flex-col sm:flex-row sm:items-center justify-between gap-3 text-xs shadow-xs">
            <div className="flex items-center gap-3">
              <div className="w-8 h-8 rounded-xl bg-emerald-100 dark:bg-emerald-950 text-emerald-600 flex items-center justify-center font-bold">
                <CheckCircle2 className="w-5 h-5" />
              </div>
              <div>
                <p className="font-bold text-slate-900 dark:text-white">
                  Sheet Verification Status: {summary?.is_balanced ? 'Reconciled & Balanced' : 'Rounding Variance'}
                </p>
                <p className="text-[11px] text-slate-500">
                  Sum of individual student mess bills (₹{summary?.sum_mess_bills?.toLocaleString('en-IN')}) matches actual monthly expenditures (₹{summary?.grand_total_expenses?.toLocaleString('en-IN')}) with rounding diff: ₹{summary?.rounding_difference}.
                </p>
              </div>
            </div>

            <div className="flex items-center gap-4 text-[11px] shrink-0">
              <span className="text-slate-500">Payment Due: <b className="text-amber-600">{data.payment_rules?.due_date_formatted}</b></span>
              <span className="text-slate-500">Payable: <b>{data.payment_rules?.payable_to}</b></span>
            </div>
          </div>

          {/* Student Bill Spread Table */}
          <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-3xl p-6 shadow-xs space-y-4">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
              <div className="flex items-center gap-2">
                <FileSpreadsheet className="w-5 h-5 text-blue-600" />
                <h3 className="text-sm font-bold text-slate-900 dark:text-white">
                  Student Bill Roster ({filteredStudents.length} of {students.length} students)
                </h3>
              </div>

              <div className="relative w-full sm:w-64">
                <Search className="w-4 h-4 absolute left-3 top-2.5 text-slate-400" />
                <input
                  type="text"
                  placeholder="Search student or room..."
                  value={search}
                  onChange={(e) => setSearch(e.target.value)}
                  className="w-full pl-9 pr-3 py-1.5 bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-xl text-xs focus:ring-2 focus:ring-blue-500 focus:outline-none"
                />
              </div>
            </div>

            <div className="overflow-x-auto">
              <table className="w-full text-left border-collapse text-xs">
                <thead>
                  <tr className="border-b border-slate-200 dark:border-slate-800 text-slate-400 uppercase tracking-wider font-semibold bg-slate-50/50 dark:bg-slate-800/30">
                    <th className="py-2.5 px-3">S.N</th>
                    <th className="py-2.5 px-3">Student Name</th>
                    <th className="py-2.5 px-3">Room</th>
                    <th className="py-2.5 px-3 text-center">In Month</th>
                    <th className="py-2.5 px-3 text-center">Reduction</th>
                    <th className="py-2.5 px-3 text-center">Days Present</th>
                    <th className="py-2.5 px-3 text-right">Food Share</th>
                    <th className="py-2.5 px-3 text-right">Common</th>
                    <th className="py-2.5 px-3 text-right font-bold text-blue-600">Mess Bill</th>
                    <th className="py-2.5 px-3 text-right">Room Rent</th>
                    <th className="py-2.5 px-3 text-right font-bold text-emerald-600">Total Payable</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 dark:divide-slate-800/60">
                  {filteredStudents.map((s) => (
                    <tr key={s.student_id} className="hover:bg-slate-50 dark:hover:bg-slate-800/40">
                      <td className="py-2.5 px-3 text-slate-400 font-mono">{s.sn}</td>
                      <td className="py-2.5 px-3">
                        <span className="font-bold text-slate-900 dark:text-white block">{s.name}</span>
                        <span className="text-[10px] text-slate-400">{s.student_id}</span>
                      </td>
                      <td className="py-2.5 px-3 font-semibold text-slate-700 dark:text-slate-300">
                        Room {s.hostel_room_number}
                      </td>
                      <td className="py-2.5 px-3 text-center text-slate-500">{s.days_in_month}</td>
                      <td className="py-2.5 px-3 text-center font-semibold text-amber-600">
                        {s.reduction_days > 0 ? `${s.reduction_days} d` : '—'}
                      </td>
                      <td className="py-2.5 px-3 text-center font-bold text-slate-900 dark:text-white">
                        {s.days_present}
                      </td>
                      <td className="py-2.5 px-3 text-right text-slate-600 dark:text-slate-300">
                        ₹ {s.food_cost.toFixed(2)}
                      </td>
                      <td className="py-2.5 px-3 text-right text-slate-600 dark:text-slate-300">
                        ₹ {s.common_cost.toFixed(2)}
                      </td>
                      <td className="py-2.5 px-3 text-right font-bold text-blue-600 dark:text-blue-400">
                        ₹ {s.mess_bill.toLocaleString('en-IN')}
                      </td>
                      <td className="py-2.5 px-3 text-right text-slate-600 dark:text-slate-300">
                        ₹ {s.room_rent.toLocaleString('en-IN', { minimumFractionDigits: 0 })}
                      </td>
                      <td className="py-2.5 px-3 text-right font-black text-emerald-600 dark:text-emerald-400">
                        ₹ {s.total_payable.toLocaleString('en-IN', { minimumFractionDigits: 0 })}
                      </td>
                    </tr>
                  ))}
                </tbody>
                <tfoot>
                  <tr className="border-t-2 border-slate-900 dark:border-white font-bold bg-slate-50 dark:bg-slate-800/80">
                    <td className="py-3 px-3">TOTAL</td>
                    <td className="py-3 px-3">{students.length} Residents</td>
                    <td className="py-3 px-3">—</td>
                    <td className="py-3 px-3 text-center">—</td>
                    <td className="py-3 px-3 text-center">—</td>
                    <td className="py-3 px-3 text-center text-blue-600">{data.total_student_days} d</td>
                    <td className="py-3 px-3 text-right">₹ {summary?.total_food_cost?.toLocaleString('en-IN', { minimumFractionDigits: 0 })}</td>
                    <td className="py-3 px-3 text-right">₹ {summary?.total_common_cost?.toLocaleString('en-IN', { minimumFractionDigits: 0 })}</td>
                    <td className="py-3 px-3 text-right font-black text-blue-600">₹ {summary?.sum_mess_bills?.toLocaleString('en-IN')}</td>
                    <td className="py-3 px-3 text-right">₹ {summary?.sum_rent_bills?.toLocaleString('en-IN', { minimumFractionDigits: 0 })}</td>
                    <td className="py-3 px-3 text-right font-black text-emerald-600">₹ {summary?.grand_total_payable?.toLocaleString('en-IN', { minimumFractionDigits: 0 })}</td>
                  </tr>
                </tfoot>
              </table>
            </div>
          </div>
        </>
      ) : null}
    </div>
  );
}

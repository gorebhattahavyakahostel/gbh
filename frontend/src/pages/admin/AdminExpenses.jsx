import React, { useEffect, useState } from 'react';
import { 
  Receipt, FileText, Download, Edit, Trash2, Calendar, Building2, Filter, Search, Plus, CheckCircle2, AlertCircle, Lock, History, ShieldCheck
} from 'lucide-react';
import api from '../../api/client';
import { formatDate, formatDateTime, formatMonthYear } from '../../utils/dateFormat';
import { defaultDateInPeriod, todayISO } from '../../utils/date';
import ReportWindowNotice from '../../components/common/ReportWindowNotice';
import ExpenseHistorySection from '../../components/ExpenseHistorySection';

const STANDARD_ROOMS = [102, 103, 104, 105, 106, 107, 202, 203, 204, 205, 206, 207, 301, 302, 303, 304, 305, 306, 307];
const DEFAULT_CATEGORIES = [
  'Provisions',
  'Vegetables and coconut',
  'Milk',
  'Gas cylinders',
  'Cook salary',
  'Additional cook salary',
  'Sweeper salary',
  'Electricity',
  'Paper bill',
  'Cleaning accessories',
  'Waste disposal',
  'Other'
];

export default function AdminExpenses({ initialTab = 'current' }) {
  const [activeTab, setActiveTab] = useState(initialTab); // 'current' | 'history'
  const [expenses, setExpenses] = useState([]);
  const [summary, setSummary] = useState(null);
  const [categories, setCategories] = useState(DEFAULT_CATEGORIES);
  const [loading, setLoading] = useState(true);
  const [category, setCategory] = useState('all');
  const [search, setSearch] = useState('');

  // Add Expense by Admin Modal
  const [showAddModal, setShowAddModal] = useState(false);
  // Defaults to today (it was a fixed '2026-11-29')
  const [newExpDate, setNewExpDate] = useState(todayISO());
  const [newCategory, setNewCategory] = useState('Provisions');
  const [newDesc, setNewDesc] = useState('');
  const [newAmount, setNewAmount] = useState('');
  const [newBill, setNewBill] = useState(null);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [addError, setAddError] = useState('');
  const [addSuccess, setAddSuccess] = useState('');

  // Edit Expense by Admin Modal
  const [editExpense, setEditExpense] = useState(null);
  const [editCategory, setEditCategory] = useState('');
  const [editDesc, setEditDesc] = useState('');
  const [editAmount, setEditAmount] = useState('');
  const [editReason, setEditReason] = useState('');
  const [editError, setEditError] = useState('');
  const [editSuccess, setEditSuccess] = useState('');
  const [isEditing, setIsEditing] = useState(false);

  const fetchCategories = async () => {
    try {
      const res = await api.get('/expenses/categories');
      if (res.data.success && Array.isArray(res.data.data) && res.data.data.length > 0) {
        setCategories(res.data.data);
      }
    } catch (e) {
      // fallback to DEFAULT_CATEGORIES
    }
  };

  const fetchExpenses = async () => {
    try {
      let url = `/expenses?session_id=active`;
      if (category !== 'all') url += `&category=${encodeURIComponent(category)}`;
      if (search.trim()) url += `&search=${encodeURIComponent(search.trim())}`;
      
      const res = await api.get(url);
      if (res.data.success) {
        setExpenses(res.data.data.expenses);
        setSummary(res.data.data.summary);
      }
    } catch (e) {
      // ignore
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchCategories();
  }, []);

  useEffect(() => {
    setActiveTab(initialTab);
  }, [initialTab]);

  useEffect(() => {
    if (activeTab === 'current') {
      fetchExpenses();
    }
  }, [category, search, activeTab]);

  const handleAdminAddExpense = async (e) => {
    e.preventDefault();
    setAddError('');
    setAddSuccess('');
    setIsSubmitting(true);

    const formData = new FormData();
    formData.append('expense_date', newExpDate);
    formData.append('category', newCategory);
    formData.append('description', newDesc.trim() || newCategory);
    formData.append('amount', newAmount);
    if (newBill) {
      formData.append('bill_file', newBill);
    }

    try {
      const res = await api.post('/expenses', formData, {
        headers: { 'Content-Type': 'multipart/form-data' }
      });
      if (res.data.success) {
        setAddSuccess('Expense recorded successfully by Admin.');
        fetchExpenses();
        setTimeout(() => {
          setShowAddModal(false);
          setNewDesc('');
          setNewAmount('');
          setNewBill(null);
          setAddSuccess('');
        }, 1200);
      }
    } catch (err) {
      setAddError(err.response?.data?.error || 'Failed to record expense.');
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleAdminEditExpense = async (e) => {
    e.preventDefault();
    setEditError('');
    setEditSuccess('');
    if (!editReason.trim()) {
      setEditError('Mandatory reason is required for administrative audit tracking.');
      return;
    }
    setIsEditing(true);
    try {
      const res = await api.put(`/expenses/${editExpense.id}`, {
        category: editCategory,
        description: editDesc.trim() || editCategory,
        amount: parseFloat(editAmount),
        reason: editReason.trim()
      });
      if (res.data.success) {
        setEditSuccess('Expense record successfully updated.');
        fetchExpenses();
        setTimeout(() => {
          setEditExpense(null);
          setIsEditing(false);
        }, 1200);
      }
    } catch (err) {
      setEditError(err.response?.data?.error || 'Failed to update expense record.');
      setIsEditing(false);
    }
  };

  const downloadAttachment = async (expenseId, filename) => {
    try {
      const res = await api.get(`/expenses/${expenseId}/attachment`, {
        responseType: 'blob'
      });
      const url = window.URL.createObjectURL(new Blob([res.data]));
      const link = document.createElement('a');
      link.href = url;
      link.setAttribute('download', filename || 'bill_attachment');
      document.body.appendChild(link);
      link.click();
      link.remove();
    } catch (err) {
      alert('Failed to download attachment.');
    }
  };

  const downloadReceipt = async (expenseId) => {
    try {
      const res = await api.get(`/reports/expenses/${expenseId}/receipt.pdf`, {
        responseType: 'blob'
      });
      const url = window.URL.createObjectURL(new Blob([res.data], { type: 'application/pdf' }));
      const link = document.createElement('a');
      link.href = url;
      link.setAttribute('download', `GBH_Receipt_${expenseId.slice(0, 8).toUpperCase()}.pdf`);
      document.body.appendChild(link);
      link.click();
      link.remove();
    } catch (err) {
      alert('Failed to generate receipt PDF.');
    }
  };

  const handleDelete = async (id) => {
    const reason = window.prompt('Enter mandatory reason for administrative expense deletion:');
    if (!reason) return;
    try {
      const res = await api.delete(`/expenses/${id}`, { data: { reason } });
      if (res.data.success) {
        fetchExpenses();
      }
    } catch (err) {
      alert(err.response?.data?.error || 'Failed to delete expense.');
    }
  };

  const activeSess = summary?.active_session;

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold text-slate-900 dark:text-white">Mess Expenses & Session History</h1>
          <p className="text-xs text-slate-500 dark:text-slate-400">
            Session-isolated current expenses, permanently read-only historical sessions, and monthly expense submissions
          </p>
        </div>

        {activeTab === 'current' && (
          <button
            onClick={() => {
              setAddError('');
              setAddSuccess('');
              const actPeriod = summary?.active_billing_period;
              if (actPeriod && !newExpDate.startsWith(actPeriod)) {
                setNewExpDate(defaultDateInPeriod(actPeriod));
              }
              setShowAddModal(true);
            }}
            className="flex items-center gap-2 px-4 py-2.5 bg-blue-600 hover:bg-blue-700 text-white rounded-xl text-xs font-semibold shadow-md transition-all self-start sm:self-auto cursor-pointer"
          >
            <Plus className="w-4 h-4" />
            <span>Record Expense (Active Session)</span>
          </button>
        )}
      </div>

      {/* Section Switcher Tabs */}
      <div className="flex flex-wrap gap-2 bg-white dark:bg-slate-900 p-1.5 rounded-2xl border border-slate-200 dark:border-slate-800 shadow-xs w-fit">
        <button
          type="button"
          onClick={() => setActiveTab('current')}
          className={`px-4 py-2 rounded-xl text-xs font-bold flex items-center gap-1.5 transition-colors cursor-pointer ${
            activeTab === 'current'
              ? 'bg-blue-600 text-white shadow-xs'
              : 'text-slate-600 dark:text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800'
          }`}
        >
          <Receipt className="w-3.5 h-3.5" />
          <span>Current Expenses (Active Session)</span>
        </button>
        <button
          type="button"
          onClick={() => setActiveTab('history')}
          className={`px-4 py-2 rounded-xl text-xs font-bold flex items-center gap-1.5 transition-colors cursor-pointer ${
            activeTab === 'history'
              ? 'bg-slate-800 dark:bg-slate-700 text-white shadow-xs'
              : 'text-slate-600 dark:text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800'
          }`}
        >
          <History className="w-3.5 h-3.5" />
          <span>Expense History (Closed Sessions)</span>
        </button>
      </div>

      {activeTab === 'history' ? (
        <ExpenseHistorySection isAdmin={true} />
      ) : (
        <>
          {/* Active Session Banner */}
          {activeSess && (
            <div className="p-4 bg-emerald-50/70 dark:bg-emerald-950/30 border border-emerald-200 dark:border-emerald-800/60 rounded-2xl flex flex-wrap items-center justify-between gap-3 text-xs">
              <div className="space-y-0.5">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="px-2 py-0.5 rounded-full text-[10px] font-bold bg-emerald-600 text-white uppercase">
                    Active Session
                  </span>
                  <span className="font-bold text-slate-900 dark:text-white">
                    {activeSess.display_label}
                  </span>
                  <span className="px-2 py-0.5 rounded-full text-[10px] font-semibold bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 capitalize">
                    {activeSess.assignment_type} assignment
                  </span>
                </div>
                <p className="text-[11px] text-slate-600 dark:text-slate-400">
                  Session ID: <code className="font-mono font-semibold">{activeSess.session_id}</code> &bull; Started: {formatDateTime(activeSess.started_at)}
                </p>
              </div>
              <span className="text-[11px] text-emerald-700 dark:text-emerald-300 font-semibold">
                Only active session expenses appear below
              </span>
            </div>
          )}

          <ReportWindowNotice
            period={summary?.active_billing_period}
            windowDays={summary?.report_window_days_before_end}
          />

          {/* Filter Controls */}
          <div className="flex flex-wrap items-center gap-2">
            <div className="flex items-center gap-1.5 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl px-2.5 py-1 text-xs shadow-xs">
              <Filter className="w-3.5 h-3.5 text-blue-500" />
              <select
                value={category}
                onChange={(e) => setCategory(e.target.value)}
                className="bg-transparent font-semibold text-slate-800 dark:text-slate-200 focus:outline-hidden cursor-pointer"
              >
                <option value="all">All Categories</option>
                {categories.map((c) => (
                  <option key={c} value={c}>{c}</option>
                ))}
              </select>
            </div>

            <div className="flex items-center gap-1.5 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl px-2.5 py-1 text-xs shadow-xs">
              <Search className="w-3.5 h-3.5 text-slate-400" />
              <input
                type="text"
                placeholder="Search description..."
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                className="bg-transparent w-28 sm:w-44 text-xs focus:outline-hidden"
              />
            </div>
          </div>

          {/* KPI Cards */}
          {summary && (
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
              <div className="bg-slate-900 text-white rounded-3xl p-5 shadow-md border border-slate-800">
                <p className="text-[11px] font-semibold text-slate-400 uppercase tracking-wider">
                  Current Session Expenses ({formatMonthYear(summary.active_billing_period)})
                </p>
                <h2 className="text-2xl font-black mt-1 text-emerald-400">₹ {summary.formatted_total_amount}</h2>
                <p className="text-xs text-slate-400 mt-1">
                  Room {activeSess?.room_number} &bull; Starts at ₹0 on room switch
                </p>
              </div>

              <div className="bg-white dark:bg-slate-900 rounded-3xl p-5 shadow-xs border border-slate-200 dark:border-slate-800">
                <p className="text-[11px] font-semibold text-slate-500 uppercase tracking-wider">Recorded Expenses</p>
                <h2 className="text-2xl font-black mt-1 text-slate-900 dark:text-white">{summary.total_entries}</h2>
                <p className="text-xs text-slate-500 mt-1">Itemized active-session entries</p>
              </div>

              <div className="bg-white dark:bg-slate-900 rounded-3xl p-5 shadow-xs border border-slate-200 dark:border-slate-800">
                <p className="text-[11px] font-semibold text-slate-500 uppercase tracking-wider">Attached Bill Files</p>
                <h2 className="text-2xl font-black mt-1 text-blue-600 dark:text-blue-400">{summary.uploaded_bills_count}</h2>
                <p className="text-xs text-slate-500 mt-1">Verified invoice documents</p>
              </div>
            </div>
          )}

          {/* Expenses Table */}
          <div className="bg-white dark:bg-slate-900 rounded-3xl border border-slate-200 dark:border-slate-800 shadow-xs overflow-hidden">
            <div className="overflow-x-auto">
              <table className="w-full text-left border-collapse text-xs">
                <thead>
                  <tr className="border-b border-slate-200 dark:border-slate-800 text-slate-400 uppercase tracking-wider font-semibold bg-slate-50/50 dark:bg-slate-800/30">
                    <th className="py-3 px-4">Period</th>
                    <th className="py-3 px-4">Date (DD/MM/YYYY)</th>
                    <th className="py-3 px-4">Mess Room</th>
                    <th className="py-3 px-4">Category</th>
                    <th className="py-3 px-4">Description</th>
                    <th className="py-3 px-4">Amount</th>
                    <th className="py-3 px-4">Attachment</th>
                    <th className="py-3 px-4 text-right">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 dark:divide-slate-800/60">
                  {expenses.length === 0 ? (
                    <tr>
                      <td colSpan={8} className="py-8 text-center text-slate-400 italic">
                        No expenses recorded in this active session yet (₹ 0.00).
                      </td>
                    </tr>
                  ) : (
                    expenses.map((e) => (
                      <tr key={e.id} className="hover:bg-slate-50 dark:hover:bg-slate-800/40">
                        <td className="py-3 px-4 font-mono text-slate-500">{formatMonthYear(e.billing_period)}</td>
                        <td className="py-3 px-4 font-semibold text-slate-900 dark:text-white">{formatDate(e.expense_date)}</td>
                        <td className="py-3 px-4 font-bold text-slate-800 dark:text-slate-200">Room {e.room_number}</td>
                        <td className="py-3 px-4 font-medium text-blue-600">{e.category}</td>
                        <td className="py-3 px-4 text-slate-600 dark:text-slate-300 max-w-[200px] truncate">{e.description}</td>
                        <td className="py-3 px-4 font-bold text-slate-900 dark:text-white">
                          ₹ {Number(e.amount).toLocaleString('en-IN', { minimumFractionDigits: 2 })}
                        </td>
                        <td className="py-3 px-4">
                          {e.attachment ? (
                            <button
                              onClick={() => downloadAttachment(e.id, e.attachment.original_filename)}
                              className="inline-flex items-center gap-1.5 px-2 py-1 bg-slate-100 hover:bg-slate-200 dark:bg-slate-800 text-slate-700 dark:text-slate-200 rounded-md text-[11px]"
                            >
                              <FileText className="w-3.5 h-3.5 text-blue-500" />
                              <span className="truncate max-w-[100px]">{e.attachment.original_filename}</span>
                            </button>
                          ) : (
                            <span className="text-slate-400 italic">No bill</span>
                          )}
                        </td>
                        <td className="py-3 px-4 text-right">
                          <div className="flex items-center justify-end gap-1.5">
                            {!e.is_read_only && (
                              <button
                                onClick={() => {
                                  setEditExpense(e);
                                  setEditCategory(e.category);
                                  setEditDesc(e.description || '');
                                  setEditAmount(e.amount);
                                  setEditReason('');
                                  setEditError('');
                                  setEditSuccess('');
                                }}
                                className="p-1.5 text-slate-500 hover:text-amber-600 hover:bg-amber-50 dark:hover:bg-amber-950/40 rounded-lg transition-colors"
                                title="Edit Expense Record"
                              >
                                <Edit className="w-4 h-4 inline" />
                              </button>
                            )}
                            <button
                              onClick={() => downloadReceipt(e.id)}
                              className="p-1.5 text-slate-500 hover:text-blue-600 hover:bg-blue-50 dark:hover:bg-blue-950/40 rounded-lg transition-colors"
                              title="Download Official Voucher / Receipt PDF"
                            >
                              <Receipt className="w-4 h-4 inline" />
                            </button>
                            {!e.is_read_only && (
                              <button
                                onClick={() => handleDelete(e.id)}
                                className="p-1.5 text-slate-400 hover:text-rose-600 hover:bg-rose-50 dark:hover:bg-rose-950/40 rounded-lg transition-colors"
                                title="Delete Expense"
                              >
                                <Trash2 className="w-4 h-4 inline" />
                              </button>
                            )}
                          </div>
                        </td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>
          </div>
        </>
      )}

      {/* Admin Add Expense Modal */}
      {showAddModal && (
        <div className="fixed inset-0 z-50 bg-black/50 flex items-center justify-center p-4">
          <div className="bg-white dark:bg-slate-900 rounded-3xl p-6 max-w-md w-full border border-slate-200 dark:border-slate-800 shadow-xl space-y-4">
            <div className="flex items-center gap-2">
              <Receipt className="w-5 h-5 text-blue-600" />
              <h3 className="text-base font-bold text-slate-900 dark:text-white">Record Mess Expense (Admin)</h3>
            </div>

            {addError && <div className="p-3 bg-rose-50 text-rose-600 text-xs rounded-xl">{addError}</div>}
            {addSuccess && <div className="p-3 bg-emerald-50 text-emerald-600 text-xs rounded-xl">{addSuccess}</div>}

            <form onSubmit={handleAdminAddExpense} className="space-y-3 text-xs">
              <div>
                <label className="block text-slate-500 font-semibold mb-1">Expense Date</label>
                <input
                  type="date"
                  required
                  value={newExpDate}
                  onChange={(e) => setNewExpDate(e.target.value)}
                  className="w-full px-3 py-2 bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-xl"
                />
                <p className="text-[10px] text-slate-400 mt-1">Automatically assigned to current active mess room.</p>
              </div>

              <div>
                <label className="block text-slate-500 font-semibold mb-1">Category</label>
                <select
                  required
                  value={newCategory}
                  onChange={(e) => setNewCategory(e.target.value)}
                  className="w-full px-3 py-2 bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-xl"
                >
                  {categories.map((c) => (
                    <option key={c} value={c}>{c}</option>
                  ))}
                </select>
              </div>

              <div>
                <label className="block text-slate-500 font-semibold mb-1">Description / Particulars (Optional)</label>
                <input
                  type="text"
                  placeholder="e.g. 50kg Rice, 10kg Dal (Optional)"
                  value={newDesc}
                  onChange={(e) => setNewDesc(e.target.value)}
                  className="w-full px-3 py-2 bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-xl"
                />
              </div>

              <div>
                <label className="block text-slate-500 font-semibold mb-1">Amount (INR)</label>
                <input
                  type="number"
                  step="0.01"
                  required
                  placeholder="3450.00"
                  value={newAmount}
                  onChange={(e) => setNewAmount(e.target.value)}
                  className="w-full px-3 py-2 bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-xl font-bold"
                />
              </div>

              <div>
                <label className="block text-slate-500 font-semibold mb-1">Bill / Invoice Attachment (Optional)</label>
                <input
                  type="file"
                  accept=".pdf,.png,.jpg,.jpeg"
                  onChange={(e) => setNewBill(e.target.files[0] || null)}
                  className="w-full text-[11px] text-slate-500 file:mr-2 file:py-1 file:px-3 file:rounded-lg file:border-0 file:text-[11px] file:font-semibold file:bg-blue-50 file:text-blue-700 hover:file:bg-blue-100"
                />
              </div>

              <div className="flex justify-end gap-2 pt-2">
                <button
                  type="button"
                  disabled={isSubmitting}
                  onClick={() => setShowAddModal(false)}
                  className="px-4 py-2 text-slate-600 hover:bg-slate-100 dark:hover:bg-slate-800 rounded-xl"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={isSubmitting}
                  className="px-4 py-2 bg-blue-600 hover:bg-blue-700 text-white font-semibold rounded-xl"
                >
                  {isSubmitting ? 'Recording...' : 'Record Expense'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Admin Edit Expense Modal */}
      {editExpense && (
        <div className="fixed inset-0 z-50 bg-black/50 flex items-center justify-center p-4">
          <div className="bg-white dark:bg-slate-900 rounded-3xl p-6 max-w-md w-full border border-slate-200 dark:border-slate-800 shadow-xl space-y-4">
            <div className="flex items-center gap-2">
              <Edit className="w-5 h-5 text-amber-500" />
              <h3 className="text-base font-bold text-slate-900 dark:text-white">Edit Mess Expense (Admin)</h3>
            </div>

            {editError && <div className="p-3 bg-rose-50 text-rose-600 text-xs rounded-xl">{editError}</div>}
            {editSuccess && <div className="p-3 bg-emerald-50 text-emerald-600 text-xs rounded-xl">{editSuccess}</div>}

            <form onSubmit={handleAdminEditExpense} className="space-y-3 text-xs">
              <div>
                <label className="block text-slate-500 font-semibold mb-1">Expense Date</label>
                <input
                  type="text"
                  disabled
                  value={editExpense.expense_date}
                  className="w-full px-3 py-2 bg-slate-100 dark:bg-slate-800/60 border border-slate-200 dark:border-slate-700 rounded-xl text-slate-500"
                />
              </div>

              <div>
                <label className="block text-slate-500 font-semibold mb-1">Category</label>
                <select
                  value={editCategory}
                  onChange={(e) => setEditCategory(e.target.value)}
                  className="w-full px-3 py-2 bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-xl"
                >
                  {categories.map((c) => (
                    <option key={c} value={c}>{c}</option>
                  ))}
                </select>
              </div>

              <div>
                <label className="block text-slate-500 font-semibold mb-1">Description / Particulars (Optional)</label>
                <input
                  type="text"
                  value={editDesc}
                  onChange={(e) => setEditDesc(e.target.value)}
                  placeholder="e.g. 50kg Rice (Optional)"
                  className="w-full px-3 py-2 bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-xl"
                />
              </div>

              <div>
                <label className="block text-slate-500 font-semibold mb-1">Amount (INR)</label>
                <input
                  type="number"
                  step="0.01"
                  required
                  value={editAmount}
                  onChange={(e) => setEditAmount(e.target.value)}
                  className="w-full px-3 py-2 bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-xl font-bold"
                />
              </div>

              <div>
                <label className="block text-slate-500 font-semibold mb-1">
                  Reason for Modification <span className="text-rose-500">*</span>
                </label>
                <input
                  type="text"
                  required
                  placeholder="Mandatory audit justification (e.g. Supplier invoice revision)"
                  value={editReason}
                  onChange={(e) => setEditReason(e.target.value)}
                  className="w-full px-3 py-2 bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-xl"
                />
              </div>

              <div className="flex justify-end gap-2 pt-2">
                <button
                  type="button"
                  disabled={isEditing}
                  onClick={() => setEditExpense(null)}
                  className="px-4 py-2 text-slate-600 hover:bg-slate-100 dark:hover:bg-slate-800 rounded-xl"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={isEditing}
                  className="px-4 py-2 bg-amber-600 hover:bg-amber-700 text-white font-semibold rounded-xl"
                >
                  {isEditing ? 'Updating...' : 'Save Changes'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}

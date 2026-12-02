import React, { useEffect, useState } from 'react';
import { Receipt, Plus, Download, Edit, Trash2, AlertCircle, CheckCircle2, FileText, Lock, History } from 'lucide-react';
import api from '../../api/client';
import { useAuth } from '../../context/AuthContext';
import { formatDate, defaultDateInPeriod, todayISO } from '../../utils/date';
import { formatDateTime, formatMonthYear } from '../../utils/dateFormat';
import ExpenseHistorySection from '../../components/ExpenseHistorySection';

export default function MonthlyExpenses({ initialTab = 'current' }) {
  const { user } = useAuth();
  const [activeTab, setActiveTab] = useState(initialTab); // 'current' | 'history'
  const [expenses, setExpenses] = useState([]);
  const [summary, setSummary] = useState(null);
  const [categories, setCategories] = useState([]);
  const [loading, setLoading] = useState(true);
  const [isLocked, setIsLocked] = useState(false);

  // Add Expense Form Modal
  const [showAddModal, setShowAddModal] = useState(false);
  const [expenseDate, setExpenseDate] = useState(todayISO());
  const [category, setCategory] = useState('');
  const [description, setDescription] = useState('');
  const [amount, setAmount] = useState('');
  const [billFile, setBillFile] = useState(null);
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');

  // Edit Modal
  const [editExpense, setEditExpense] = useState(null);
  const [editDesc, setEditDesc] = useState('');
  const [editAmount, setEditAmount] = useState('');
  const [editReason, setEditReason] = useState('');

  const fetchExpenses = async () => {
    try {
      const res = await api.get('/expenses');
      if (res.data.success) {
        setExpenses(res.data.data.expenses);
        setSummary(res.data.data.summary);
      }
      const catRes = await api.get('/expenses/categories');
      if (catRes.data.success) {
        setCategories(catRes.data.data);
        if (catRes.data.data.length > 0 && !category) {
          setCategory(catRes.data.data[0]);
        }
      }
      const lockRes = await api.get('/reductions/lock-status');
      if (lockRes.data.success) {
        setIsLocked(Boolean(lockRes.data.data.is_locked));
      }
    } catch (e) {
      // ignore
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    setActiveTab(initialTab);
  }, [initialTab]);

  useEffect(() => {
    if (activeTab === 'current') {
      fetchExpenses();
    }
  }, [activeTab]);

  const handleAddExpense = async (e) => {
    e.preventDefault();
    setError('');
    setSuccess('');

    if (isLocked) {
      setError('Expense recording is currently locked by administration.');
      return;
    }
    const formData = new FormData();
    formData.append('expense_date', expenseDate);
    formData.append('category', category);
    formData.append('description', description.trim() || category);
    formData.append('amount', amount);
    if (billFile) {
      formData.append('bill_file', billFile);
    }

    try {
      const res = await api.post('/expenses', formData, {
        headers: { 'Content-Type': 'multipart/form-data' }
      });
      if (res.data.success) {
        setSuccess('Expense recorded successfully.');
        setDescription('');
        setAmount('');
        setBillFile(null);
        fetchExpenses();
        setTimeout(() => setShowAddModal(false), 1500);
      }
    } catch (err) {
      setError(err.response?.data?.error || 'Failed to record expense.');
    }
  };

  const handleEditExpense = async (e) => {
    e.preventDefault();
    setError('');
    try {
      const res = await api.put(`/expenses/${editExpense.id}`, {
        description: editDesc,
        amount: editAmount,
        reason: editReason
      });
      if (res.data.success) {
        fetchExpenses();
        setEditExpense(null);
      }
    } catch (err) {
      setError(err.response?.data?.error || 'Failed to update expense.');
    }
  };

  const handleDeleteExpense = async (id) => {
    const reason = window.prompt('Enter mandatory reason for deleting this expense record:');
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
      alert('Failed to download attachment. Access restricted.');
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

  const activeSess = summary?.active_session;

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold text-slate-900 dark:text-white">Monthly Mess Expenses</h1>
          <p className="text-xs text-slate-500 dark:text-slate-400">
            Session-isolated current expenses (starts at ₹0), permanently read-only history, and monthly submissions
          </p>
        </div>
        {activeTab === 'current' && (
          <button
            onClick={() => {
              setError('');
              setSuccess('');
              const period = summary?.active_billing_period || summary?.billing_period;
              if (period && !expenseDate.startsWith(period)) {
                setExpenseDate(defaultDateInPeriod(period));
              }
              setShowAddModal(true);
            }}
            disabled={isLocked}
            className={`flex items-center gap-2 px-4 py-2.5 rounded-xl text-xs font-semibold shadow-md transition-all self-start sm:self-auto ${
              isLocked
                ? 'bg-slate-400 dark:bg-slate-700 text-white cursor-not-allowed opacity-60'
                : 'bg-blue-600 hover:bg-blue-700 text-white cursor-pointer'
            }`}
            title={isLocked ? 'Expense recording is locked by admin' : 'Record new expense'}
          >
            {isLocked ? <Lock className="w-4 h-4" /> : <Plus className="w-4 h-4" />}
            <span>{isLocked ? 'Locked by Admin' : 'Record Expense'}</span>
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
        <ExpenseHistorySection isAdmin={false} />
      ) : (
        <>
          {activeSess && (
            <div className="p-4 bg-emerald-50/70 dark:bg-emerald-950/30 border border-emerald-200 dark:border-emerald-800/60 rounded-2xl flex flex-wrap items-center justify-between gap-2 text-xs">
              <div>
                <span className="font-bold text-slate-900 dark:text-white">
                  Active Session: {activeSess.display_label}
                </span>
                <span className="ml-2 text-slate-500">
                  (<code className="font-mono">{activeSess.session_id}</code> &bull; Started {formatDateTime(activeSess.started_at)})
                </span>
              </div>
              <span className="text-[11px] font-semibold text-emerald-700 dark:text-emerald-300 capitalize">
                {activeSess.assignment_type} Assignment
              </span>
            </div>
          )}

          {isLocked && (
            <div className="p-4 bg-rose-50 dark:bg-rose-950/50 border border-rose-300 dark:border-rose-800 rounded-2xl text-xs font-semibold text-rose-700 dark:text-rose-300 flex items-center gap-2.5 shadow-xs">
              <Lock className="w-4 h-4 shrink-0 text-rose-600 dark:text-rose-400" />
              <span>Portal Locked by Administration (Read-Only Mode): Mess room operations are locked. New expenses cannot be recorded, and existing expenses cannot be edited or deleted.</span>
            </div>
          )}

          {/* Financial Summary Card */}
          {summary && (
            <div className="bg-slate-900 text-white rounded-3xl p-6 shadow-md border border-slate-800 grid grid-cols-1 sm:grid-cols-3 gap-4">
              <div>
                <p className="text-xs font-semibold text-slate-400 uppercase tracking-wider">
                  Current Session Sum ({formatMonthYear(summary.active_billing_period)})
                </p>
                <h2 className="text-2xl font-black mt-1 text-emerald-400">
                  ₹ {summary.formatted_total_amount}
                </h2>
                <p className="text-xs text-slate-400 mt-1">Independent active session total</p>
              </div>
              <div>
                <p className="text-xs font-semibold text-slate-400 uppercase tracking-wider">Recorded Entries</p>
                <h2 className="text-2xl font-black mt-1">{summary.total_entries}</h2>
                <p className="text-xs text-slate-400 mt-1">Transactions this active session</p>
              </div>
              <div>
                <p className="text-xs font-semibold text-slate-400 uppercase tracking-wider">Verified Supporting Bills</p>
                <h2 className="text-2xl font-black mt-1">{summary.uploaded_bills_count}</h2>
                <p className="text-xs text-slate-400 mt-1">Attached PDF/Image receipts</p>
              </div>
            </div>
          )}

          {/* Expenses List */}
          <div className="bg-white dark:bg-slate-900 rounded-3xl border border-slate-200 dark:border-slate-800 shadow-xs overflow-hidden">
            <div className="overflow-x-auto">
              <table className="w-full text-left border-collapse text-xs">
                <thead>
                  <tr className="border-b border-slate-200 dark:border-slate-800 text-slate-400 uppercase tracking-wider font-semibold bg-slate-50/50 dark:bg-slate-800/30">
                    <th className="py-3 px-4">Date (DD/MM/YYYY)</th>
                    <th className="py-3 px-4">Category</th>
                    <th className="py-3 px-4">Description</th>
                    <th className="py-3 px-4">Amount (INR)</th>
                    <th className="py-3 px-4">Supporting Bill</th>
                    <th className="py-3 px-4 text-right">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 dark:divide-slate-800/60">
                  {expenses.length === 0 ? (
                    <tr>
                      <td colSpan={6} className="py-8 text-center text-slate-400 italic">
                        No expenses recorded in this session yet (₹ 0.00).
                      </td>
                    </tr>
                  ) : (
                    expenses.map((e) => (
                      <tr key={e.id} className="hover:bg-slate-50 dark:hover:bg-slate-800/40">
                        <td className="py-3 px-4 font-semibold text-slate-900 dark:text-white">{formatDate(e.expense_date)}</td>
                        <td className="py-3 px-4 font-medium text-blue-600 dark:text-blue-400">{e.category}</td>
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
                        <td className="py-3 px-4 text-right space-x-1.5">
                          <button
                            onClick={() => downloadReceipt(e.id)}
                            className="p-1 text-slate-500 hover:text-emerald-600 hover:bg-emerald-50 dark:hover:bg-emerald-950/40 rounded-lg transition-colors"
                            title="Download Official Voucher / Receipt PDF"
                          >
                            <Receipt className="w-4 h-4 inline" />
                          </button>
                          <button
                            disabled={(isLocked && user?.role === 'mess_representative') || e.is_read_only}
                            onClick={() => {
                              if ((isLocked && user?.role === 'mess_representative') || e.is_read_only) return;
                              setEditExpense(e);
                              setEditDesc(e.description);
                              setEditAmount(e.amount);
                              setEditReason('');
                              setError('');
                            }}
                            className="text-slate-500 hover:text-blue-600 disabled:opacity-40 disabled:cursor-not-allowed p-1 rounded-lg"
                            title={isLocked && user?.role === 'mess_representative' ? 'Portal locked by admin (Read-Only)' : 'Edit Expense'}
                          >
                            <Edit className="w-4 h-4 inline" />
                          </button>
                          <button
                            disabled={(isLocked && user?.role === 'mess_representative') || e.is_read_only}
                            onClick={() => {
                              if ((isLocked && user?.role === 'mess_representative') || e.is_read_only) return;
                              handleDeleteExpense(e.id);
                            }}
                            className="text-slate-500 hover:text-rose-600 disabled:opacity-40 disabled:cursor-not-allowed p-1 rounded-lg"
                            title={isLocked && user?.role === 'mess_representative' ? 'Portal locked by admin (Read-Only)' : 'Delete Expense'}
                          >
                            <Trash2 className="w-4 h-4 inline" />
                          </button>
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

      {/* Add Expense Modal */}
      {showAddModal && (
        <div className="fixed inset-0 z-50 bg-black/50 flex items-center justify-center p-4">
          <div className="bg-white dark:bg-slate-900 rounded-3xl p-6 max-w-md w-full border border-slate-200 dark:border-slate-800 shadow-xl space-y-4">
            <h3 className="text-base font-bold text-slate-900 dark:text-white">Record Monthly Expense</h3>

            {error && (
              <div className="p-3 bg-rose-50 text-rose-600 text-xs rounded-xl flex items-center gap-2">
                <AlertCircle className="w-4 h-4 shrink-0" />
                <span>{error}</span>
              </div>
            )}
            {success && (
              <div className="p-3 bg-emerald-50 text-emerald-600 text-xs rounded-xl flex items-center gap-2">
                <CheckCircle2 className="w-4 h-4 shrink-0" />
                <span>{success}</span>
              </div>
            )}

            <form onSubmit={handleAddExpense} className="space-y-3 text-xs">
              <div>
                <label className="block text-slate-500 font-semibold mb-1">Expense Date</label>
                <input
                  type="date"
                  required
                  value={expenseDate}
                  onChange={(e) => setExpenseDate(e.target.value)}
                  className="w-full px-3 py-2 bg-slate-50 dark:bg-slate-800 border rounded-xl"
                />
              </div>

              <div>
                <label className="block text-slate-500 font-semibold mb-1">Category</label>
                <select
                  value={category}
                  onChange={(e) => setCategory(e.target.value)}
                  className="w-full px-3 py-2 bg-slate-50 dark:bg-slate-800 border rounded-xl"
                >
                  {categories.map((c) => (
                    <option key={c} value={c}>{c}</option>
                  ))}
                </select>
              </div>

              <div>
                <label className="block text-slate-500 font-semibold mb-1">Description (Optional)</label>
                <input
                  type="text"
                  value={description}
                  onChange={(e) => setDescription(e.target.value)}
                  placeholder="e.g. 50kg Rice, 10kg Toor Dal (Optional)"
                  className="w-full px-3 py-2 bg-slate-50 dark:bg-slate-800 border rounded-xl"
                />
              </div>

              <div>
                <label className="block text-slate-500 font-semibold mb-1">Amount (INR)</label>
                <input
                  type="number"
                  step="0.01"
                  required
                  value={amount}
                  onChange={(e) => setAmount(e.target.value)}
                  placeholder="e.g. 3250.00"
                  className="w-full px-3 py-2 bg-slate-50 dark:bg-slate-800 border rounded-xl"
                />
              </div>

              <div>
                <label className="block text-slate-500 font-semibold mb-1">
                  Bill Attachment (PDF, JPG, PNG &bull; Max 10MB)
                </label>
                <input
                  type="file"
                  accept=".pdf,.jpg,.jpeg,.png"
                  onChange={(e) => setBillFile(e.target.files[0] || null)}
                  className="w-full text-slate-500 file:mr-3 file:py-1.5 file:px-3 file:rounded-xl file:border-0 file:text-xs file:font-semibold file:bg-blue-50 file:text-blue-700 hover:file:bg-blue-100"
                />
              </div>

              <div className="flex justify-end gap-2 pt-3">
                <button
                  type="button"
                  onClick={() => setShowAddModal(false)}
                  className="px-4 py-2 text-slate-600 hover:bg-slate-100 rounded-xl"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="px-4 py-2 bg-blue-600 text-white font-semibold rounded-xl"
                >
                  Save Expense
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Edit Expense Modal */}
      {editExpense && (
        <div className="fixed inset-0 z-50 bg-black/50 flex items-center justify-center p-4">
          <div className="bg-white dark:bg-slate-900 rounded-3xl p-6 max-w-md w-full border border-slate-200 dark:border-slate-800 shadow-xl space-y-4">
            <h3 className="text-base font-bold text-slate-900 dark:text-white">Edit Expense Record</h3>
            
            {error && (
              <div className="p-3 bg-rose-50 text-rose-600 text-xs rounded-xl">
                {error}
              </div>
            )}

            <form onSubmit={handleEditExpense} className="space-y-3 text-xs">
              <div>
                <label className="block text-slate-500 font-semibold mb-1">Description</label>
                <input
                  type="text"
                  required
                  value={editDesc}
                  onChange={(e) => setEditDesc(e.target.value)}
                  className="w-full px-3 py-2 bg-slate-50 dark:bg-slate-800 border rounded-xl"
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
                  className="w-full px-3 py-2 bg-slate-50 dark:bg-slate-800 border rounded-xl"
                />
              </div>
              <div>
                <label className="block text-slate-500 font-semibold mb-1">Mandatory Correction Reason</label>
                <input
                  type="text"
                  required
                  value={editReason}
                  onChange={(e) => setEditReason(e.target.value)}
                  placeholder="e.g. Typo in bill invoice amount"
                  className="w-full px-3 py-2 bg-slate-50 dark:bg-slate-800 border rounded-xl"
                />
              </div>
              <div className="flex justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setEditExpense(null)}
                  className="px-4 py-2 text-slate-600 hover:bg-slate-100 rounded-xl"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="px-4 py-2 bg-blue-600 text-white font-semibold rounded-xl"
                >
                  Save Corrections
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}

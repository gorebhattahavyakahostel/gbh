import React, { useEffect, useState } from 'react';
import { Settings, Save, AlertCircle, CheckCircle2, Shield } from 'lucide-react';
import api from '../../api/client';

export default function AdminSettings() {
  const [settings, setSettings] = useState({
    hostel_name: '',
    institution_name: '',
    contact_email: '',
    contact_phone: '',
    min_reduction_days: 4,
    report_window_days_before_end: 3,
    expense_categories: []
  });
  const [categoryInput, setCategoryInput] = useState('');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');

  const fetchSettings = async () => {
    try {
      const res = await api.get('/admin/settings');
      if (res.data.success) {
        setSettings(res.data.data);
      }
    } catch (e) {
      // ignore
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchSettings();
  }, []);

  const handleSave = async (e) => {
    e.preventDefault();
    setError('');
    setSuccess('');
    try {
      const res = await api.put('/admin/settings', settings);
      if (res.data.success) {
        setSuccess('Institutional settings saved successfully.');
      }
    } catch (err) {
      setError(err.response?.data?.error || 'Failed to save settings.');
    }
  };

  const addCategory = () => {
    if (categoryInput.trim() && !settings.expense_categories.includes(categoryInput.trim())) {
      setSettings({
        ...settings,
        expense_categories: [...settings.expense_categories, categoryInput.trim()]
      });
      setCategoryInput('');
    }
  };

  const removeCategory = (cat) => {
    setSettings({
      ...settings,
      expense_categories: settings.expense_categories.filter((c) => c !== cat)
    });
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
      <div>
        <h1 className="text-xl font-bold text-slate-900 dark:text-white">Institutional Settings</h1>
        <p className="text-xs text-slate-500 dark:text-slate-400">
          Configure hostel branding, reduction minimum days, and mess operational parameters
        </p>
      </div>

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

      <form onSubmit={handleSave} className="bg-white dark:bg-slate-900 rounded-3xl p-8 border border-slate-200 dark:border-slate-800 shadow-xs space-y-6 text-xs">
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div>
            <label className="block text-slate-600 dark:text-slate-400 font-semibold mb-1">
              Hostel Display Name
            </label>
            <input
              type="text"
              required
              value={settings.hostel_name}
              onChange={(e) => setSettings({ ...settings, hostel_name: e.target.value })}
              className="w-full px-3 py-2 bg-slate-50 dark:bg-slate-800 border rounded-xl"
            />
          </div>
          <div>
            <label className="block text-slate-600 dark:text-slate-400 font-semibold mb-1">
              Institution Name
            </label>
            <input
              type="text"
              value={settings.institution_name}
              onChange={(e) => setSettings({ ...settings, institution_name: e.target.value })}
              className="w-full px-3 py-2 bg-slate-50 dark:bg-slate-800 border rounded-xl"
            />
          </div>
          <div>
            <label className="block text-slate-600 dark:text-slate-400 font-semibold mb-1">
              Contact Email
            </label>
            <input
              type="email"
              value={settings.contact_email}
              onChange={(e) => setSettings({ ...settings, contact_email: e.target.value })}
              className="w-full px-3 py-2 bg-slate-50 dark:bg-slate-800 border rounded-xl"
            />
          </div>
          <div>
            <label className="block text-slate-600 dark:text-slate-400 font-semibold mb-1">
              Contact Phone
            </label>
            <input
              type="text"
              value={settings.contact_phone}
              onChange={(e) => setSettings({ ...settings, contact_phone: e.target.value })}
              className="w-full px-3 py-2 bg-slate-50 dark:bg-slate-800 border rounded-xl"
            />
          </div>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-4 pt-2 border-t border-slate-100 dark:border-slate-800">
          <div>
            <label className="block text-slate-600 dark:text-slate-400 font-semibold mb-1">
              Minimum Reduction Duration (Days)
            </label>
            <input
              type="number"
              min={1}
              required
              value={settings.min_reduction_days}
              onChange={(e) => setSettings({ ...settings, min_reduction_days: parseInt(e.target.value, 10) })}
              className="w-full px-3 py-2 bg-slate-50 dark:bg-slate-800 border rounded-xl"
            />
            <p className="text-[11px] text-slate-400 mt-1">Default rule: 4 continuous days</p>
          </div>
          <div>
            <label className="block text-slate-600 dark:text-slate-400 font-semibold mb-1">
              Report Availability Window (Days before month-end)
            </label>
            <input
              type="number"
              min={1}
              required
              value={settings.report_window_days_before_end}
              onChange={(e) => setSettings({ ...settings, report_window_days_before_end: parseInt(e.target.value, 10) })}
              className="w-full px-3 py-2 bg-slate-50 dark:bg-slate-800 border rounded-xl"
            />
            <p className="text-[11px] text-slate-400 mt-1">Default rule: Final 3 calendar days</p>
          </div>
        </div>

        {/* Expense Categories Manager */}
        <div className="pt-2 border-t border-slate-100 dark:border-slate-800 space-y-3">
          <label className="block text-slate-600 dark:text-slate-400 font-semibold">
            Permitted Monthly Expense Categories
          </label>
          <div className="flex gap-2">
            <input
              type="text"
              value={categoryInput}
              onChange={(e) => setCategoryInput(e.target.value)}
              placeholder="e.g. Water Tanker"
              className="flex-1 px-3 py-2 bg-slate-50 dark:bg-slate-800 border rounded-xl"
            />
            <button
              type="button"
              onClick={addCategory}
              className="px-4 py-2 bg-slate-800 text-white font-semibold rounded-xl"
            >
              Add Category
            </button>
          </div>
          <div className="flex flex-wrap gap-2 pt-2">
            {settings.expense_categories.map((cat) => (
              <span
                key={cat}
                className="inline-flex items-center gap-1.5 px-3 py-1 bg-slate-100 dark:bg-slate-800 rounded-full text-[11px] font-medium"
              >
                {cat}
                <button
                  type="button"
                  onClick={() => removeCategory(cat)}
                  className="text-slate-400 hover:text-rose-500 font-bold ml-1"
                >
                  &times;
                </button>
              </span>
            ))}
          </div>
        </div>

        <div className="pt-4 flex justify-end">
          <button
            type="submit"
            className="flex items-center gap-2 px-6 py-2.5 bg-blue-600 hover:bg-blue-700 text-white font-semibold rounded-xl shadow-md transition-colors"
          >
            <Save className="w-4 h-4" />
            <span>Save Institutional Settings</span>
          </button>
        </div>
      </form>
    </div>
  );
}

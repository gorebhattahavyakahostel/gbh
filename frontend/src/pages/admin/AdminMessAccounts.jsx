import React, { useEffect, useState } from 'react';
import { Shield, KeyRound, CheckCircle2, AlertCircle } from 'lucide-react';
import api from '../../api/client';
import StrongPasswordFields from '../../components/common/StrongPasswordFields';
import { isStrongPassword } from '../../utils/passwordValidation';

// Real account state (the table used to show "Active" for every account)
function accountStatus(acc, activeRoom) {
  if (!acc.is_active) {
    return { label: 'Deactivated', className: 'bg-rose-50 text-rose-700 border-rose-200' };
  }
  if (activeRoom !== null && Number(acc.assigned_room) === Number(activeRoom)) {
    return { label: 'Active Room', className: 'bg-emerald-50 text-emerald-700 border-emerald-200' };
  }
  return { label: 'Room Inactive', className: 'bg-slate-100 text-slate-600 border-slate-200' };
}

export default function AdminMessAccounts() {
  const [accounts, setAccounts] = useState([]);
  const [activeRoom, setActiveRoom] = useState(null);
  const [loading, setLoading] = useState(true);
  const [resetRoom, setResetRoom] = useState(null);
  const [newPassword, setNewPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [remarks, setRemarks] = useState('');
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');

  const fetchAccounts = async () => {
    try {
      const [res, statusRes] = await Promise.all([
        api.get('/rooms/mess-accounts'),
        api.get('/rotations/current-status')
      ]);
      if (res.data.success) {
        setAccounts(res.data.data);
      }
      if (statusRes.data.success) {
        setActiveRoom(statusRes.data.data.current_active_room ?? null);
      }
    } catch (e) {
      // ignore
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchAccounts();
  }, []);

  const handleAdminReset = async (e) => {
    e.preventDefault();
    setError('');
    setSuccess('');
    if (newPassword !== confirmPassword) {
      setError('New password and confirm password do not match.');
      return;
    }
    if (!isStrongPassword(newPassword)) {
      setError('Please satisfy all strong password requirements.');
      return;
    }
    try {
      const res = await api.post(`/rooms/mess-accounts/${resetRoom.assigned_room}/reset`, {
        new_password: newPassword,
        confirm_password: confirmPassword,
        remarks: remarks || 'Warden administrative password override'
      });
      if (res.data.success) {
        setSuccess(`Password for Room ${resetRoom.assigned_room} reset successfully.`);
        setTimeout(() => setResetRoom(null), 1500);
      }
    } catch (err) {
      setError(err.response?.data?.error || 'Failed to reset mess password.');
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-bold text-slate-900 dark:text-white">Mess Representative Accounts</h1>
        <p className="text-xs text-slate-500 dark:text-slate-400">
          Governance and authorized administrative reset of mess room access credentials
        </p>
      </div>

      <div className="bg-white dark:bg-slate-900 rounded-3xl border border-slate-200 dark:border-slate-800 shadow-xs overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse text-xs">
            <thead>
              <tr className="border-b border-slate-200 dark:border-slate-800 text-slate-400 uppercase tracking-wider font-semibold bg-slate-50/50 dark:bg-slate-800/30">
                <th className="py-3 px-4">Assigned Mess Room</th>
                <th className="py-3 px-4">Representative Name</th>
                <th className="py-3 px-4">Account Email</th>
                <th className="py-3 px-4">Status</th>
                <th className="py-3 px-4 text-right">Administrative Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800/60">
              {accounts.map((acc) => (
                <tr key={acc.id} className="hover:bg-slate-50 dark:hover:bg-slate-800/40">
                  <td className="py-3 px-4 font-bold text-slate-900 dark:text-white">
                    Room {acc.assigned_room}
                  </td>
                  <td className="py-3 px-4 font-semibold text-slate-800 dark:text-slate-200">
                    {acc.name || 'Representative'}
                  </td>
                  <td className="py-3 px-4 text-slate-500">{acc.email}</td>
                  <td className="py-3 px-4">
                    <span className={`inline-block px-2 py-0.5 rounded-full text-[11px] font-semibold border ${accountStatus(acc, activeRoom).className}`}>
                      {accountStatus(acc, activeRoom).label}
                    </span>
                  </td>
                  <td className="py-3 px-4 text-right">
                    <button
                      onClick={() => {
                        setResetRoom(acc);
                        setNewPassword('');
                        setConfirmPassword('');
                        setRemarks('');
                        setError('');
                        setSuccess('');
                      }}
                      className="px-3 py-1 bg-amber-50 hover:bg-amber-100 dark:bg-amber-950/60 text-amber-700 dark:text-amber-300 font-semibold rounded-lg"
                    >
                      Admin Reset Password
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* Admin Reset Modal */}
      {resetRoom && (
        <div className="fixed inset-0 z-50 bg-black/50 flex items-center justify-center p-4">
          <div className="bg-white dark:bg-slate-900 rounded-3xl p-6 max-w-md w-full border border-slate-200 dark:border-slate-800 shadow-xl space-y-4">
            <h3 className="text-base font-bold text-slate-900 dark:text-white">
              Admin Password Reset: Room {resetRoom.assigned_room}
            </h3>

            {error && <div className="p-3 bg-rose-50 text-rose-600 text-xs rounded-xl">{error}</div>}
            {success && <div className="p-3 bg-emerald-50 text-emerald-600 text-xs rounded-xl">{success}</div>}

            <form onSubmit={handleAdminReset} className="space-y-3 text-xs">
              <StrongPasswordFields
                password={newPassword}
                onPasswordChange={setNewPassword}
                confirmPassword={confirmPassword}
                onConfirmPasswordChange={setConfirmPassword}
                passwordLabel="New Password"
                confirmLabel="Confirm New Password"
                required
              />
              <div>
                <label className="block text-slate-500 font-semibold mb-1">Mandatory Administrative Remarks</label>
                <input
                  type="text"
                  required
                  value={remarks}
                  onChange={(e) => setRemarks(e.target.value)}
                  placeholder="e.g. Authorized password renewal by Warden"
                  className="w-full px-3 py-2 bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-xl text-slate-900 dark:text-white"
                />
              </div>
              <div className="flex justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setResetRoom(null)}
                  className="px-4 py-2 text-slate-600 hover:bg-slate-100 rounded-xl"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={!isStrongPassword(newPassword) || newPassword !== confirmPassword || !remarks.trim()}
                  className="px-4 py-2 bg-amber-600 hover:bg-amber-700 text-white font-semibold rounded-xl disabled:opacity-50 disabled:cursor-not-allowed"
                >
                  Execute Reset & Audit
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}

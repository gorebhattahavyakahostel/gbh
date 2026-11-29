import React, { useEffect, useState } from 'react';
import { Building2, User, Phone, Mail, CheckCircle2, Shield } from 'lucide-react';
import api from '../../api/client';

export default function AdminRooms() {
  const [rooms, setRooms] = useState([]);
  const [loading, setLoading] = useState(true);
  const [editRoom, setEditRoom] = useState(null);
  const [repName, setRepName] = useState('');
  const [repEmail, setRepEmail] = useState('');
  const [repMobile, setRepMobile] = useState('');
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');

  const fetchRooms = async () => {
    try {
      const res = await api.get('/rooms');
      if (res.data.success) {
        setRooms(res.data.data);
      }
    } catch (e) {
      // ignore
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchRooms();
  }, []);

  const handleUpdateRep = async (e) => {
    e.preventDefault();
    setError('');
    setSuccess('');
    try {
      const res = await api.put(`/rooms/${editRoom.room_number}`, {
        representative: {
          name: repName,
          email: repEmail,
          mobile: repMobile
        }
      });
      if (res.data.success) {
        setSuccess(`Room ${editRoom.room_number} representative updated.`);
        fetchRooms();
        setTimeout(() => setEditRoom(null), 1500);
      }
    } catch (err) {
      setError(err.response?.data?.error || 'Failed to update representative.');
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
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-bold text-slate-900 dark:text-white">Mess Rooms Configuration (19 Rooms)</h1>
        <p className="text-xs text-slate-500 dark:text-slate-400">
          Official 19 mess rooms: exactly ONE room is active per billing period
        </p>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 lg:grid-cols-4 gap-4">
        {rooms.map((r) => {
          const isActive = r.is_current_active;
          return (
            <div
              key={r.room_number}
              className={`p-5 rounded-3xl border transition-all ${
                isActive
                  ? 'bg-emerald-50/60 dark:bg-emerald-950/40 border-emerald-500 ring-2 ring-emerald-500/20 shadow-md'
                  : 'bg-white dark:bg-slate-900 border-slate-200 dark:border-slate-800 shadow-xs'
              }`}
            >
              <div className="flex items-center justify-between mb-3">
                <span className="text-xs font-semibold px-2.5 py-0.5 rounded-full bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-300">
                  Floor {r.floor}
                </span>
                {isActive ? (
                  <span className="text-[11px] font-bold px-2 py-0.5 rounded-full bg-emerald-500 text-white animate-pulse">
                    CURRENT ACTIVE
                  </span>
                ) : (
                  <span className="text-[11px] font-medium text-slate-400">
                    Inactive
                  </span>
                )}
              </div>

              <h3 className="text-2xl font-black text-slate-900 dark:text-white mb-2">
                Room {r.room_number}
              </h3>

              <div className="space-y-1 text-xs text-slate-600 dark:text-slate-400 border-t border-slate-100 dark:border-slate-800 pt-3">
                <p className="font-semibold text-slate-800 dark:text-slate-200 truncate">
                  {r.representative?.name || 'No Rep Assigned'}
                </p>
                <p className="truncate text-slate-500 text-[11px]">{r.representative?.email || '—'}</p>
                <p className="text-[11px]">{r.representative?.mobile || '—'}</p>
              </div>

              <div className="mt-4 pt-2">
                <button
                  onClick={() => {
                    setEditRoom(r);
                    setRepName(r.representative?.name || '');
                    setRepEmail(r.representative?.email || '');
                    setRepMobile(r.representative?.mobile || '');
                    setError('');
                    setSuccess('');
                  }}
                  className="w-full py-1.5 px-3 rounded-xl bg-slate-100 hover:bg-slate-200 dark:bg-slate-800 dark:hover:bg-slate-700 text-slate-700 dark:text-slate-300 text-xs font-semibold transition-colors"
                >
                  Edit Representative
                </button>
              </div>
            </div>
          );
        })}
      </div>

      {/* Edit Representative Modal */}
      {editRoom && (
        <div className="fixed inset-0 z-50 bg-black/50 flex items-center justify-center p-4">
          <div className="bg-white dark:bg-slate-900 rounded-3xl p-6 max-w-md w-full border border-slate-200 dark:border-slate-800 shadow-xl space-y-4">
            <h3 className="text-base font-bold text-slate-900 dark:text-white">
              Representative for Room {editRoom.room_number}
            </h3>

            {error && <div className="p-3 bg-rose-50 text-rose-600 text-xs rounded-xl">{error}</div>}
            {success && <div className="p-3 bg-emerald-50 text-emerald-600 text-xs rounded-xl">{success}</div>}

            <form onSubmit={handleUpdateRep} className="space-y-3 text-xs">
              <div>
                <label className="block text-slate-500 font-semibold mb-1">Representative Name</label>
                <input
                  type="text"
                  required
                  value={repName}
                  onChange={(e) => setRepName(e.target.value)}
                  placeholder="Representative Full Name"
                  className="w-full px-3 py-2 bg-slate-50 dark:bg-slate-800 border rounded-xl"
                />
              </div>
              <div>
                <label className="block text-slate-500 font-semibold mb-1">Email Address</label>
                <input
                  type="email"
                  required
                  value={repEmail}
                  onChange={(e) => setRepEmail(e.target.value)}
                  placeholder="rep@gbh.local"
                  className="w-full px-3 py-2 bg-slate-50 dark:bg-slate-800 border rounded-xl"
                />
              </div>
              <div>
                <label className="block text-slate-500 font-semibold mb-1">Mobile Number</label>
                <input
                  type="text"
                  required
                  value={repMobile}
                  onChange={(e) => setRepMobile(e.target.value)}
                  placeholder="9876543206"
                  className="w-full px-3 py-2 bg-slate-50 dark:bg-slate-800 border rounded-xl"
                />
              </div>
              <div className="flex justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setEditRoom(null)}
                  className="px-4 py-2 text-slate-600 hover:bg-slate-100 rounded-xl"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="px-4 py-2 bg-blue-600 text-white font-semibold rounded-xl"
                >
                  Save Representative
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}

import React, { useEffect, useState } from 'react';
import { Users, UserPlus, Search, Edit, Trash2, FileText, CheckCircle2, AlertCircle } from 'lucide-react';
import api from '../../api/client';
import StatusBadge from '../../components/common/StatusBadge';
import { formatDate } from '../../utils/date';

// joining_date and monthly_rent are omitted on purpose: the server defaults them to today's
// date (IST) and the room's rent. They used to be hidden, hard-coded '2026-11-01' and '3500.00'.
const EMPTY_STUDENT = {
  name: '',
  email: '',
  mobile: '',
  hostel_room_number: ''
};

export default function AdminStudents() {
  const [students, setStudents] = useState([]);
  const [rooms, setRooms] = useState([]);
  const [search, setSearch] = useState('');
  const [loading, setLoading] = useState(true);

  // Add Student
  const [showAdd, setShowAdd] = useState(false);
  const [newStudent, setNewStudent] = useState(EMPTY_STUDENT);

  // Admin Direct Edit
  const [editStudent, setEditStudent] = useState(null);
  const [editName, setEditName] = useState('');
  const [editEmail, setEditEmail] = useState('');
  const [editMobile, setEditMobile] = useState('');
  const [editRent, setEditRent] = useState('');
  const [editStatus, setEditStatus] = useState('active');
  const [editRoom, setEditRoom] = useState('');
  const [editVacatedOn, setEditVacatedOn] = useState('');
  const [adminRemarks, setAdminRemarks] = useState('');

  // Admin Delete Student
  const [deleteTarget, setDeleteTarget] = useState(null);
  const [deleteReason, setDeleteReason] = useState('');
  const [isDeleting, setIsDeleting] = useState(false);

  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');

  const handleDeleteStudent = async (e) => {
    e.preventDefault();
    if (!deleteTarget) return;
    setIsDeleting(true);
    setError('');
    setSuccess('');
    try {
      const res = await api.delete(`/students/${deleteTarget.student_id}`, {
        data: { reason: deleteReason || 'Administrative deletion by Warden' }
      });
      if (res.data.success) {
        setSuccess(res.data.message || 'Student and user account deleted successfully.');
        fetchStudents();
        setTimeout(() => {
          setDeleteTarget(null);
          setDeleteReason('');
        }, 1200);
      }
    } catch (err) {
      setError(err.response?.data?.error || 'Failed to delete student.');
    } finally {
      setIsDeleting(false);
    }
  };

  const fetchStudents = async () => {
    try {
      const res = await api.get(`/students?search=${encodeURIComponent(search)}`);
      if (res.data.success) {
        setStudents(res.data.data);
      }
    } catch (e) {
      // ignore
    } finally {
      setLoading(false);
    }
  };

  const fetchRooms = async () => {
    try {
      const res = await api.get('/rooms');
      if (res.data.success) {
        const sorted = [...res.data.data].sort((a, b) => Number(a.room_number) - Number(b.room_number));
        setRooms(sorted);
      }
    } catch (e) {
      // ignore
    }
  };

  useEffect(() => {
    fetchRooms();
  }, []);

  useEffect(() => {
    fetchStudents();
  }, [search]);

  const handleCreateStudent = async (e) => {
    e.preventDefault();
    setError('');
    setSuccess('');
    try {
      const res = await api.post('/students', newStudent);
      if (res.data.success) {
        setSuccess(`Student created with ID ${res.data.data.student_id}. Activation email dispatched.`);
        setNewStudent(EMPTY_STUDENT);
        fetchStudents();
        setTimeout(() => setShowAdd(false), 2000);
      }
    } catch (err) {
      setError(err.response?.data?.error || 'Failed to create student.');
    }
  };

  const handleAdminUpdate = async (e) => {
    e.preventDefault();
    setError('');
    setSuccess('');
    try {
      const res = await api.put(`/students/${editStudent.student_id}`, {
        name: editName,
        email: editEmail,
        mobile: editMobile,
        monthly_rent: editRent,
        account_status: editStatus,
        hostel_room_number: editRoom,
        // '' clears a leaving date entered by mistake
        vacated_on: editVacatedOn,
        remarks: adminRemarks || 'Administrative profile modification by Warden'
      });
      if (res.data.success) {
        setSuccess(res.data.message || 'Student updated successfully.');
        fetchStudents();
        setTimeout(() => setEditStudent(null), 2500);
      }
    } catch (err) {
      setError(err.response?.data?.error || 'Failed to update student.');
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold text-slate-900 dark:text-white">Student Administration</h1>
          <p className="text-xs text-slate-500 dark:text-slate-400">
            Full governance, student roster, account activation dispatch, and direct administrative edits
          </p>
        </div>
        <button
          onClick={() => {
            setError('');
            setSuccess('');
            setShowAdd(true);
          }}
          className="flex items-center gap-2 px-4 py-2.5 bg-blue-600 hover:bg-blue-700 text-white rounded-xl text-xs font-semibold shadow-md transition-all self-start sm:self-auto"
        >
          <UserPlus className="w-4 h-4" />
          <span>Add New Student</span>
        </button>
      </div>

      <div className="relative max-w-md">
        <Search className="w-4 h-4 absolute left-3.5 top-3 text-slate-400" />
        <input
          type="text"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          placeholder="Search by ID, name, email..."
          className="w-full pl-10 pr-4 py-2 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl text-xs text-slate-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-blue-500"
        />
      </div>

      {/* Students Table */}
      <div className="bg-white dark:bg-slate-900 rounded-3xl border border-slate-200 dark:border-slate-800 shadow-xs overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse text-xs">
            <thead>
              <tr className="border-b border-slate-200 dark:border-slate-800 text-slate-400 uppercase tracking-wider font-semibold bg-slate-50/50 dark:bg-slate-800/30">
                <th className="py-3 px-4">Student ID</th>
                <th className="py-3 px-4">Name</th>
                <th className="py-3 px-4">Email</th>
                <th className="py-3 px-4">Mobile</th>
                <th className="py-3 px-4">Room</th>
                <th className="py-3 px-4">Rent (INR)</th>
                <th className="py-3 px-4">Status</th>
                <th className="py-3 px-4 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800/60">
              {students.map((s) => (
                <tr key={s.id} className="hover:bg-slate-50 dark:hover:bg-slate-800/40">
                  <td className="py-3 px-4 font-bold text-slate-900 dark:text-white">{s.student_id}</td>
                  <td className="py-3 px-4 font-semibold text-slate-800 dark:text-slate-200">{s.name}</td>
                  <td className="py-3 px-4 text-slate-500">{s.email}</td>
                  <td className="py-3 px-4 text-slate-600 dark:text-slate-300">{s.mobile}</td>
                  <td className="py-3 px-4 font-semibold">
                    Room {s.hostel_room_number}
                    {s.vacated_on && (
                      <span className="block text-[10px] font-medium text-amber-600 dark:text-amber-400">
                        Left {formatDate(s.vacated_on)}
                      </span>
                    )}
                  </td>
                  <td className="py-3 px-4 font-bold">₹ {s.monthly_rent}</td>
                  <td className="py-3 px-4">
                    <StatusBadge status={s.account_status} />
                  </td>
                  <td className="py-3 px-4 text-right">
                    <div className="flex items-center justify-end gap-1.5">
                      <button
                        onClick={() => {
                          setEditStudent(s);
                          setEditName(s.name);
                          setEditEmail(s.email || '');
                          setEditMobile(s.mobile);
                          setEditRent(s.monthly_rent);
                          setEditStatus(s.account_status);
                          setEditRoom(s.hostel_room_number ?? '');
                          setEditVacatedOn(s.vacated_on ? String(s.vacated_on).slice(0, 10) : '');
                          setAdminRemarks('');
                          setError('');
                          setSuccess('');
                        }}
                        className="px-2.5 py-1 text-[11px] font-semibold bg-blue-50 hover:bg-blue-100 dark:bg-blue-950/60 text-blue-600 dark:text-blue-400 rounded-lg transition-colors"
                      >
                        Admin Edit
                      </button>
                      <button
                        onClick={() => {
                          setDeleteTarget(s);
                          setDeleteReason('');
                          setError('');
                          setSuccess('');
                        }}
                        title="Delete Student & User Account"
                        className="p-1 text-rose-500 hover:text-rose-700 hover:bg-rose-50 dark:hover:bg-rose-950/40 rounded-lg transition-colors"
                      >
                        <Trash2 className="w-3.5 h-3.5" />
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* Admin Edit Modal */}
      {editStudent && (
        <div className="fixed inset-0 z-50 bg-black/50 flex items-center justify-center p-4">
          <div className="bg-white dark:bg-slate-900 rounded-3xl p-6 max-w-md w-full border border-slate-200 dark:border-slate-800 shadow-xl space-y-4">
            <h3 className="text-base font-bold text-slate-900 dark:text-white">
              Admin Edit: {editStudent.student_id}
            </h3>

            {error && (
              <div className="p-3 bg-rose-50 text-rose-600 text-xs rounded-xl">
                {error}
              </div>
            )}
            {success && (
              <div className="p-3 bg-emerald-50 text-emerald-600 text-xs rounded-xl">
                {success}
              </div>
            )}

            <form onSubmit={handleAdminUpdate} className="space-y-3 text-xs">
              <div>
                <label className="block text-slate-500 font-semibold mb-1">Full Name</label>
                <input
                  type="text"
                  required
                  value={editName}
                  onChange={(e) => setEditName(e.target.value)}
                  className="w-full px-3 py-2 bg-slate-50 dark:bg-slate-800 border rounded-xl"
                />
              </div>
              <div>
                <label className="block text-slate-500 font-semibold mb-1">Email Address</label>
                <input
                  type="email"
                  required
                  value={editEmail}
                  onChange={(e) => setEditEmail(e.target.value)}
                  className="w-full px-3 py-2 bg-slate-50 dark:bg-slate-800 border rounded-xl"
                />
                {editStudent && editEmail.trim().toLowerCase() !== (editStudent.email || '').toLowerCase() && (
                  <p className="text-[11px] text-amber-600 dark:text-amber-400 mt-1 font-medium bg-amber-50 dark:bg-amber-950/40 p-2 rounded-lg border border-amber-200 dark:border-amber-800">
                    Self-Verification Required: If you change this email, a verification link will be dispatched to this new address, and the student must verify it themselves to activate access.
                  </p>
                )}
              </div>
              <div>
                <label className="block text-slate-500 font-semibold mb-1">Mobile</label>
                <input
                  type="text"
                  required
                  maxLength={10}
                  value={editMobile}
                  onChange={(e) => setEditMobile(e.target.value)}
                  className="w-full px-3 py-2 bg-slate-50 dark:bg-slate-800 border rounded-xl"
                />
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-slate-500 font-semibold mb-1">Monthly Rent (INR)</label>
                  <input
                    type="number"
                    step="0.01"
                    required
                    value={editRent}
                    onChange={(e) => setEditRent(e.target.value)}
                    className="w-full px-3 py-2 bg-slate-50 dark:bg-slate-800 border rounded-xl"
                  />
                </div>
                <div>
                  <label className="block text-slate-500 font-semibold mb-1">Status</label>
                  {/* A never-activated student has no login yet; forcing "active" stranded the account */}
                  <select
                    value={editStatus}
                    onChange={(e) => setEditStatus(e.target.value)}
                    disabled={editStudent.account_status === 'pending_activation'}
                    title={editStudent.account_status === 'pending_activation' ? 'Status can be changed after the student activates the account' : undefined}
                    className="w-full px-3 py-2 bg-slate-50 dark:bg-slate-800 border rounded-xl disabled:opacity-60"
                  >
                    {editStudent.account_status === 'pending_activation' && (
                      <option value="pending_activation">Pending Activation</option>
                    )}
                    <option value="active">Active</option>
                    <option value="inactive">Inactive</option>
                  </select>
                </div>
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-slate-500 font-semibold mb-1">Room No</label>
                  <select
                    required
                    value={String(editRoom ?? '')}
                    onChange={(e) => setEditRoom(e.target.value)}
                    className="w-full px-3 py-2 bg-slate-50 dark:bg-slate-800 border rounded-xl"
                  >
                    <option value="">-- Select Room --</option>
                    {rooms.map((r) => (
                      <option key={r.room_number} value={String(r.room_number)}>
                        Room {r.room_number}{r.floor !== undefined ? ` (Floor ${r.floor})` : ''}
                      </option>
                    ))}
                    {editRoom !== '' && !rooms.some((r) => String(r.room_number) === String(editRoom)) && (
                      <option value={String(editRoom)}>Room {editRoom}</option>
                    )}
                  </select>
                </div>
                <div>
                  <label className="block text-slate-500 font-semibold mb-1">Left hostel on</label>
                  <input
                    type="date"
                    value={editVacatedOn}
                    onChange={(e) => setEditVacatedOn(e.target.value)}
                    className="w-full px-3 py-2 bg-slate-50 dark:bg-slate-800 border rounded-xl"
                  />
                </div>
              </div>
              <p className="text-[11px] text-slate-500 dark:text-slate-400 leading-relaxed">
                Moving rooms switches the student to the new room's rent (custom rents are kept).
                A student who leaves is billed for food and common charges up to and including the
                leaving day, pays no advance rent that month, and drops off the next month's bill.
              </p>
              <div>
                <label className="block text-slate-500 font-semibold mb-1">Admin Audit Remarks</label>
                <input
                  type="text"
                  required
                  value={adminRemarks}
                  onChange={(e) => setAdminRemarks(e.target.value)}
                  placeholder="e.g. Corrected resident mobile number"
                  className="w-full px-3 py-2 bg-slate-50 dark:bg-slate-800 border rounded-xl"
                />
              </div>
              <div className="flex justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setEditStudent(null)}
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

      {/* Add Student Modal */}
      {showAdd && (
        <div className="fixed inset-0 z-50 bg-black/50 flex items-center justify-center p-4">
          <div className="bg-white dark:bg-slate-900 rounded-3xl p-6 max-w-md w-full border border-slate-200 dark:border-slate-800 shadow-xl space-y-4">
            <h3 className="text-base font-bold text-slate-900 dark:text-white">Create Student Profile</h3>
            {error && <div className="p-3 bg-rose-50 text-rose-600 text-xs rounded-xl">{error}</div>}
            {success && <div className="p-3 bg-emerald-50 text-emerald-600 text-xs rounded-xl">{success}</div>}

            <form onSubmit={handleCreateStudent} className="space-y-3 text-xs">
              <div className="p-3 bg-blue-50 dark:bg-blue-950/40 border border-blue-200 dark:border-blue-800 rounded-2xl flex items-center justify-between">
                <div>
                  <span className="font-semibold text-blue-950 dark:text-blue-200">Institutional Student ID</span>
                  <p className="text-[11px] text-blue-600 dark:text-blue-400">System will automatically assign next sequential ID</p>
                </div>
                <span className="px-2.5 py-1 bg-blue-600 text-white font-mono font-bold rounded-lg text-[11px]">
                  AUTO-GENERATED
                </span>
              </div>
              <div>
                <label className="block text-slate-500 font-semibold mb-1">Full Name</label>
                <input
                  type="text"
                  required
                  value={newStudent.name}
                  onChange={(e) => setNewStudent({ ...newStudent, name: e.target.value })}
                  placeholder="Student Name"
                  className="w-full px-3 py-2 bg-slate-50 dark:bg-slate-800 border rounded-xl"
                />
              </div>
              <div>
                <label className="block text-slate-500 font-semibold mb-1">Email</label>
                <input
                  type="email"
                  required
                  value={newStudent.email}
                  onChange={(e) => setNewStudent({ ...newStudent, email: e.target.value })}
                  placeholder="example@gmail.com"
                  className="w-full px-3 py-2 bg-slate-50 dark:bg-slate-800 border rounded-xl"
                />
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-slate-500 font-semibold mb-1">Mobile</label>
                  <input
                    type="text"
                    required
                    maxLength={10}
                    value={newStudent.mobile}
                    onChange={(e) => setNewStudent({ ...newStudent, mobile: e.target.value })}
                    placeholder="9876543210"
                    className="w-full px-3 py-2 bg-slate-50 dark:bg-slate-800 border rounded-xl"
                  />
                </div>
                <div>
                  <label className="block text-slate-500 font-semibold mb-1">Room No</label>
                  <select
                    required
                    value={String(newStudent.hostel_room_number ?? '')}
                    onChange={(e) => setNewStudent({ ...newStudent, hostel_room_number: e.target.value })}
                    className="w-full px-3 py-2 bg-slate-50 dark:bg-slate-800 border rounded-xl"
                  >
                    <option value="">-- Select Room --</option>
                    {rooms.map((r) => (
                      <option key={r.room_number} value={String(r.room_number)}>
                        Room {r.room_number}{r.floor !== undefined ? ` (Floor ${r.floor})` : ''}
                      </option>
                    ))}
                  </select>
                </div>
              </div>
              <div className="flex justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setShowAdd(false)}
                  className="px-4 py-2 text-slate-600 hover:bg-slate-100 rounded-xl"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="px-4 py-2 bg-blue-600 text-white font-semibold rounded-xl"
                >
                  Create Student
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Delete Confirmation Modal */}
      {deleteTarget && (
        <div className="fixed inset-0 z-50 bg-black/50 flex items-center justify-center p-4">
          <div className="bg-white dark:bg-slate-900 rounded-3xl p-6 max-w-md w-full border border-slate-200 dark:border-slate-800 shadow-xl space-y-4">
            <div className="flex items-center gap-3 text-rose-600">
              <div className="p-2.5 bg-rose-50 dark:bg-rose-950/50 rounded-2xl">
                <Trash2 className="w-6 h-6" />
              </div>
              <div>
                <h3 className="text-base font-bold text-slate-900 dark:text-white">Delete Student Account</h3>
                <p className="text-xs text-slate-500">Permanent administrative action</p>
              </div>
            </div>

            {error && <div className="p-3 bg-rose-50 text-rose-600 text-xs rounded-xl">{error}</div>}
            {success && <div className="p-3 bg-emerald-50 text-emerald-600 text-xs rounded-xl">{success}</div>}

            <p className="text-xs text-slate-600 dark:text-slate-300">
              Are you sure you want to permanently delete student{' '}
              <strong className="text-slate-900 dark:text-white">{deleteTarget.name} ({deleteTarget.student_id})</strong>?
              This will remove their resident record, associated user login credentials ({deleteTarget.email}), and any pending reductions. If this student holds an administrator account, their administrator privileges will also be automatically removed.
            </p>

            <form onSubmit={handleDeleteStudent} className="space-y-3 text-xs">
              <div>
                <label className="block text-slate-500 font-semibold mb-1">Reason for Deletion (Audit Log)</label>
                <input
                  type="text"
                  value={deleteReason}
                  onChange={(e) => setDeleteReason(e.target.value)}
                  placeholder="e.g. Completed degree / vacated hostel"
                  className="w-full px-3 py-2 bg-slate-50 dark:bg-slate-800 border rounded-xl"
                />
              </div>

              <div className="flex justify-end gap-2 pt-2">
                <button
                  type="button"
                  disabled={isDeleting}
                  onClick={() => setDeleteTarget(null)}
                  className="px-4 py-2 text-slate-600 hover:bg-slate-100 rounded-xl"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={isDeleting}
                  className="px-4 py-2 bg-rose-600 hover:bg-rose-700 text-white font-semibold rounded-xl flex items-center gap-1.5"
                >
                  <Trash2 className="w-3.5 h-3.5" />
                  {isDeleting ? 'Deleting...' : 'Confirm Delete'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}

import React, { useEffect, useState } from 'react';
import { UserPlus, Search, Shield, KeyRound, AlertCircle, CheckCircle2 } from 'lucide-react';
import api from '../../api/client';
import StatusBadge from '../../components/common/StatusBadge';

// joining_date and monthly_rent are omitted on purpose: the server defaults them to today's
// date (IST) and the room's rent. They used to be hidden, hard-coded '2026-11-01' and '3500.00'.
const EMPTY_STUDENT = {
  name: '',
  email: '',
  mobile: '',
  hostel_room_number: ''
};

export default function StudentManagement() {
  const [students, setStudents] = useState([]);
  const [search, setSearch] = useState('');
  const [loading, setLoading] = useState(true);

  // New Student Modal
  const [showAddModal, setShowAddModal] = useState(false);
  const [newStudent, setNewStudent] = useState(EMPTY_STUDENT);
  const [addError, setAddError] = useState('');
  const [addSuccess, setAddSuccess] = useState('');

  // Sensitive Edit with OTP Modal
  const [editStudent, setEditStudent] = useState(null);
  const [otpSessionId, setOtpSessionId] = useState('');
  const [otpVal, setOtpVal] = useState('');
  const [editMobile, setEditMobile] = useState('');
  const [editError, setEditError] = useState('');
  const [editSuccess, setEditSuccess] = useState('');
  const [otpSent, setOtpSent] = useState(false);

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

  useEffect(() => {
    fetchStudents();
  }, [search]);

  const handleCreateStudent = async (e) => {
    e.preventDefault();
    setAddError('');
    setAddSuccess('');
    try {
      const res = await api.post('/students', newStudent);
      if (res.data.success) {
        setAddSuccess(`Student created with ID ${res.data.data.student_id}. Activation email dispatched.`);
        setNewStudent(EMPTY_STUDENT);
        fetchStudents();
        setTimeout(() => setShowAddModal(false), 2000);
      }
    } catch (err) {
      setAddError(err.response?.data?.error || 'Failed to create student.');
    }
  };

  const handleRequestOtp = async (studentId) => {
    setEditError('');
    setEditSuccess('');
    try {
      const res = await api.post(`/students/${studentId}/request-edit-otp`);
      if (res.data.success) {
        setOtpSessionId(res.data.data.session_id);
        setOtpSent(true);
        setEditSuccess('Verification OTP sent to student email.');
      }
    } catch (err) {
      setEditError(err.response?.data?.error || 'Failed to request OTP.');
    }
  };

  const handleUpdateStudent = async (e) => {
    e.preventDefault();
    setEditError('');
    try {
      const res = await api.put(`/students/${editStudent.student_id}`, {
        mobile: editMobile,
        session_id: otpSessionId,
        otp: otpVal,
        remarks: 'Mobile number updated via student OTP authorization'
      });
      if (res.data.success) {
        setEditSuccess('Student profile updated successfully.');
        fetchStudents();
        setTimeout(() => setEditStudent(null), 2000);
      }
    } catch (err) {
      setEditError(err.response?.data?.error || 'Failed to update student.');
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold text-slate-900 dark:text-white">Student Management</h1>
          <p className="text-xs text-slate-500 dark:text-slate-400">
            Hostel residents directory &bull; Sensitive edits require student OTP authorization
          </p>
        </div>
        <button
          onClick={() => {
            setAddError('');
            setAddSuccess('');
            setShowAddModal(true);
          }}
          className="flex items-center gap-2 px-4 py-2.5 bg-blue-600 hover:bg-blue-700 text-white rounded-xl text-xs font-semibold shadow-md transition-all self-start sm:self-auto"
        >
          <UserPlus className="w-4 h-4" />
          <span>Add New Student</span>
        </button>
      </div>

      {/* Search Input */}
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
                  <td className="py-3 px-4 font-semibold">Room {s.hostel_room_number}</td>
                  <td className="py-3 px-4">
                    <StatusBadge status={s.account_status} />
                  </td>
                  <td className="py-3 px-4 text-right">
                    <button
                      onClick={() => {
                        setEditStudent(s);
                        setEditMobile(s.mobile || '');
                        setOtpSent(false);
                        setOtpVal('');
                        setEditError('');
                        setEditSuccess('');
                      }}
                      className="px-2.5 py-1 text-[11px] font-semibold bg-slate-100 hover:bg-slate-200 dark:bg-slate-800 dark:hover:bg-slate-700 text-slate-700 dark:text-slate-300 rounded-lg transition-colors"
                    >
                      OTP Edit
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* Add Student Modal */}
      {showAddModal && (
        <div className="fixed inset-0 z-50 bg-black/50 flex items-center justify-center p-4">
          <div className="bg-white dark:bg-slate-900 rounded-3xl p-6 max-w-md w-full border border-slate-200 dark:border-slate-800 shadow-xl space-y-4">
            <h3 className="text-base font-bold text-slate-900 dark:text-white">Create Student Account</h3>
            
            {addError && (
              <div className="p-3 bg-rose-50 text-rose-600 text-xs rounded-xl flex items-center gap-2">
                <AlertCircle className="w-4 h-4 shrink-0" />
                <span>{addError}</span>
              </div>
            )}
            {addSuccess && (
              <div className="p-3 bg-emerald-50 text-emerald-600 text-xs rounded-xl flex items-center gap-2">
                <CheckCircle2 className="w-4 h-4 shrink-0" />
                <span>{addSuccess}</span>
              </div>
            )}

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
                <label className="block text-slate-500 font-semibold mb-1">Email Address</label>
                <input
                  type="email"
                  required
                  value={newStudent.email}
                  onChange={(e) => setNewStudent({ ...newStudent, email: e.target.value })}
                  placeholder="student@gbh.local"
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
                  <input
                    type="number"
                    required
                    value={newStudent.hostel_room_number}
                    onChange={(e) => setNewStudent({ ...newStudent, hostel_room_number: e.target.value })}
                    placeholder="206"
                    className="w-full px-3 py-2 bg-slate-50 dark:bg-slate-800 border rounded-xl"
                  />
                </div>
              </div>
              <div className="flex justify-end gap-2 pt-3">
                <button
                  type="button"
                  onClick={() => setShowAddModal(false)}
                  className="px-4 py-2 rounded-xl text-slate-600 hover:bg-slate-100"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="px-4 py-2 bg-blue-600 text-white font-semibold rounded-xl"
                >
                  Create & Send Activation
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Sensitive Profile Edit with OTP Modal */}
      {editStudent && (
        <div className="fixed inset-0 z-50 bg-black/50 flex items-center justify-center p-4">
          <div className="bg-white dark:bg-slate-900 rounded-3xl p-6 max-w-md w-full border border-slate-200 dark:border-slate-800 shadow-xl space-y-4">
            <div className="flex items-center gap-2">
              <Shield className="w-5 h-5 text-amber-500" />
              <h3 className="text-base font-bold text-slate-900 dark:text-white">
                OTP-Protected Edit: {editStudent.name}
              </h3>
            </div>
            <p className="text-xs text-slate-500">
              Per Section 12, modifications by Mess Representative require OTP confirmation from the student's registered email ({editStudent.email}).
            </p>

            {editError && (
              <div className="p-3 bg-rose-50 text-rose-600 text-xs rounded-xl flex items-center gap-2">
                <AlertCircle className="w-4 h-4 shrink-0" />
                <span>{editError}</span>
              </div>
            )}
            {editSuccess && (
              <div className="p-3 bg-emerald-50 text-emerald-600 text-xs rounded-xl flex items-center gap-2">
                <CheckCircle2 className="w-4 h-4 shrink-0" />
                <span>{editSuccess}</span>
              </div>
            )}

            {!otpSent ? (
              <div className="space-y-4">
                <p className="text-xs text-slate-600 dark:text-slate-400">
                  Click below to dispatch an authorization OTP to <strong>{editStudent.email}</strong>.
                </p>
                <div className="flex justify-end gap-2">
                  <button
                    type="button"
                    onClick={() => setEditStudent(null)}
                    className="px-4 py-2 text-xs text-slate-600 hover:bg-slate-100 rounded-xl"
                  >
                    Cancel
                  </button>
                  <button
                    type="button"
                    onClick={() => handleRequestOtp(editStudent.student_id)}
                    className="px-4 py-2 bg-blue-600 text-white text-xs font-semibold rounded-xl"
                  >
                    Send OTP to Student
                  </button>
                </div>
              </div>
            ) : (
              <form onSubmit={handleUpdateStudent} className="space-y-3 text-xs">
                <div>
                  <label className="block text-slate-500 font-semibold mb-1">New Mobile Number</label>
                  <input
                    type="text"
                    required
                    maxLength={10}
                    value={editMobile}
                    onChange={(e) => setEditMobile(e.target.value)}
                    className="w-full px-3 py-2 bg-slate-50 dark:bg-slate-800 border rounded-xl"
                  />
                </div>
                <div>
                  <label className="block text-slate-500 font-semibold mb-1">Enter Student's OTP</label>
                  <input
                    type="text"
                    required
                    maxLength={6}
                    value={otpVal}
                    onChange={(e) => setOtpVal(e.target.value)}
                    placeholder="6-digit OTP"
                    className="w-full px-3 py-2 text-center text-base tracking-widest font-bold bg-slate-50 dark:bg-slate-800 border rounded-xl"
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
                    className="px-4 py-2 bg-emerald-600 text-white font-semibold rounded-xl"
                  >
                    Verify & Save Changes
                  </button>
                </div>
              </form>
            )}
          </div>
        </div>
      )}
    </div>
  );
}

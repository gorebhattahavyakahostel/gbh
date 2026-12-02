import React, { useState, useEffect, useMemo } from 'react';
import { 
  Shield, UserPlus, Users, Search, Trash2, KeyRound, Mail, Phone, 
  CheckCircle2, AlertCircle, Copy, Check, Sparkles, 
  GraduationCap, Building2, AlertTriangle, Loader2 
} from 'lucide-react';
import api from '../../api/client';
import { useAuth } from '../../context/AuthContext';
import StrongPasswordFields from '../../components/common/StrongPasswordFields';
import { isStrongPassword } from '../../utils/passwordValidation';

export default function AdminManagement() {
  const { user: currentUser } = useAuth();
  const [admins, setAdmins] = useState([]);
  const [students, setStudents] = useState([]);
  const [loading, setLoading] = useState(true);
  const [modalOpen, setModalOpen] = useState(false);
  const [deleteModalAdmin, setDeleteModalAdmin] = useState(null);

  // Form State
  const [source, setSource] = useState('student'); // 'student' | 'other'
  const [selectedStudentId, setSelectedStudentId] = useState('');
  const [studentSearch, setStudentSearch] = useState('');
  
  // Other (External) Fields
  const [otherName, setOtherName] = useState('');
  const [otherEmail, setOtherEmail] = useState('');
  const [otherPhone, setOtherPhone] = useState('');

  // Password & Security
  const [password, setPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');
  const [successMsg, setSuccessMsg] = useState('');
  const [copiedId, setCopiedId] = useState(null);

  const fetchAdmins = async () => {
    try {
      const res = await api.get('/admin/admins');
      if (res.data.success) {
        setAdmins(res.data.data?.admins || []);
      }
    } catch (err) {
      console.error('Failed to load admins', err);
    }
  };

  const fetchStudents = async () => {
    try {
      const res = await api.get('/students');
      if (res.data.success) {
        const d = res.data.data;
        setStudents(Array.isArray(d) ? d : (d?.students || []));
      }
    } catch (err) {
      console.error('Failed to load students', err);
    }
  };

  useEffect(() => {
    const loadAll = async () => {
      setLoading(true);
      await Promise.all([fetchAdmins(), fetchStudents()]);
      setLoading(false);
    };
    loadAll();
  }, []);

  // Filtered Students for Dropdown
  const filteredStudents = useMemo(() => {
    const q = studentSearch.toLowerCase().trim();
    if (!q) return students;
    return students.filter(s => 
      s.name?.toLowerCase().includes(q) ||
      s.student_id?.toLowerCase().includes(q) ||
      String(s.hostel_room_number || '').includes(q) ||
      s.email?.toLowerCase().includes(q)
    );
  }, [students, studentSearch]);

  const selectedStudent = useMemo(() => {
    return students.find(s => s.student_id === selectedStudentId || (s.id || s._id) === selectedStudentId);
  }, [students, selectedStudentId]);

  // Auto-generated Login Email
  const previewLoginEmail = useMemo(() => {
    let name = '';
    if (source === 'student' && selectedStudent) {
      name = selectedStudent.name || '';
    } else if (source === 'other' && otherName) {
      name = otherName;
    }
    const clean = name.replace(/[^a-zA-Z0-9]/g, '').toLowerCase();
    return clean ? `${clean}@gbh.admin` : 'username@gbh.admin';
  }, [source, selectedStudent, otherName]);

  const studentAdminCount = useMemo(() => {
    return admins.filter(a => a.is_student_admin).length;
  }, [admins]);

  const generateRandomPassword = () => {
    const upper = 'ABCDEFGHJKLMNPQRSTUVWXYZ';
    const lower = 'abcdefghijkmnopqrstuvwxyz';
    const digits = '23456789';
    const special = '!@#$%';
    const all = upper + lower + digits + special;
    let pwd =
      'Admin@' +
      upper.charAt(Math.floor(Math.random() * upper.length)) +
      lower.charAt(Math.floor(Math.random() * lower.length)) +
      digits.charAt(Math.floor(Math.random() * digits.length)) +
      special.charAt(Math.floor(Math.random() * special.length));
    for (let i = 0; i < 2; i++) {
      pwd += all.charAt(Math.floor(Math.random() * all.length));
    }
    setPassword(pwd);
    setConfirmPassword(pwd);
  };

  const handleOpenModal = () => {
    setSource('student');
    setSelectedStudentId('');
    setStudentSearch('');
    setOtherName('');
    setOtherEmail('');
    setOtherPhone('');
    setPassword('');
    setConfirmPassword('');
    setError('');
    setModalOpen(true);
  };

  const handleCreateAdmin = async (e) => {
    e.preventDefault();
    setError('');
    if (password !== confirmPassword) {
      setError('New password and confirm password do not match.');
      return;
    }
    if (!isStrongPassword(password)) {
      setError('Please satisfy all strong password requirements.');
      return;
    }
    setSubmitting(true);

    try {
      const payload = {
        source,
        password,
        confirm_password: confirmPassword
      };

      if (source === 'student') {
        if (!selectedStudentId) {
          setError('Please search and select a student from the list.');
          setSubmitting(false);
          return;
        }
        payload.student_id = selectedStudentId;
      } else {
        if (!otherName.trim() || !otherEmail.trim()) {
          setError('Full Name and Contact Email are required for external administrators.');
          setSubmitting(false);
          return;
        }
        payload.name = otherName.trim();
        payload.email = otherEmail.trim().toLowerCase();
        payload.phone = otherPhone.trim();
        payload.login_email = previewLoginEmail;
      }

      const res = await api.post('/admin/admins', payload);
      if (res.data.success) {
        setSuccessMsg(res.data.message || 'Administrator created successfully!');
        setModalOpen(false);
        await fetchAdmins();
        setTimeout(() => setSuccessMsg(''), 6000);
      }
    } catch (err) {
      setError(err.response?.data?.error || err.message || 'Failed to create administrator account.');
    } finally {
      setSubmitting(false);
    }
  };

  const handleDeleteAdmin = async () => {
    if (!deleteModalAdmin) return;
    const adminId = deleteModalAdmin.id || deleteModalAdmin._id;
    try {
      const res = await api.delete(`/admin/admins/${adminId}`);
      if (res.data.success) {
        setSuccessMsg(res.data.message || 'Administrator removed.');
        setDeleteModalAdmin(null);
        await fetchAdmins();
        setTimeout(() => setSuccessMsg(''), 5000);
      }
    } catch (err) {
      setError(err.response?.data?.error || 'Failed to delete administrator.');
    }
  };

  const copyToClipboard = (text, id) => {
    navigator.clipboard.writeText(text);
    setCopiedId(id);
    setTimeout(() => setCopiedId(null), 2000);
  };

  const formatDate = (isoString) => {
    if (!isoString) return '—';
    try {
      const d = new Date(isoString);
      return `${String(d.getDate()).padStart(2, '0')}/${String(d.getMonth() + 1).padStart(2, '0')}/${d.getFullYear()}`;
    } catch {
      return isoString;
    }
  };

  return (
    <div className="space-y-6 max-w-7xl mx-auto pb-12">
      {/* Page Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4 bg-white dark:bg-slate-900 p-6 rounded-2xl border border-slate-200 dark:border-slate-800 shadow-xs">
        <div>
          <div className="flex items-center gap-2.5">
            <div className="w-10 h-10 rounded-xl bg-blue-50 dark:bg-blue-950 flex items-center justify-center text-blue-600 dark:text-blue-400">
              <Shield className="w-5 h-5" />
            </div>
            <div>
              <h1 className="text-xl font-bold text-slate-900 dark:text-white">Administrator Management</h1>
              <p className="text-xs text-slate-500 dark:text-slate-400 mt-0.5">
                Manage hostel portal administrators, promote students with auto-generated logins, or provision staff.
              </p>
            </div>
          </div>
        </div>

        <button
          type="button"
          onClick={handleOpenModal}
          className="inline-flex items-center justify-center gap-2 px-4 py-2.5 bg-blue-600 hover:bg-blue-700 text-white font-medium text-sm rounded-xl transition-colors shadow-xs cursor-pointer"
        >
          <UserPlus className="w-4 h-4" />
          <span>Add Administrator</span>
        </button>
      </div>

      {/* Global Alerts */}
      {successMsg && (
        <div className="p-4 bg-emerald-50 dark:bg-emerald-950/70 border border-emerald-200 dark:border-emerald-800 rounded-xl flex items-center gap-3 text-emerald-800 dark:text-emerald-300 text-sm shadow-xs animate-in fade-in">
          <CheckCircle2 className="w-5 h-5 shrink-0 text-emerald-600" />
          <span>{successMsg}</span>
        </div>
      )}

      {/* Summary Stats */}
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        <div className="bg-white dark:bg-slate-900 p-5 rounded-2xl border border-slate-200 dark:border-slate-800 shadow-xs">
          <p className="text-xs font-medium text-slate-500 dark:text-slate-400">Total Administrators</p>
          <p className="text-2xl font-bold text-slate-900 dark:text-white mt-1">{admins.length}</p>
          <p className="text-[11px] text-slate-400 mt-1">Full portal authorization</p>
        </div>
        <div className="bg-white dark:bg-slate-900 p-5 rounded-2xl border border-slate-200 dark:border-slate-800 shadow-xs">
          <p className="text-xs font-medium text-slate-500 dark:text-slate-400">Student Administrators</p>
          <p className="text-2xl font-bold text-blue-600 dark:text-blue-400 mt-1">
            {admins.filter(a => a.is_student_admin).length}
          </p>
          <p className="text-[11px] text-slate-400 mt-1">With linked student credentials & real mail OTP</p>
        </div>
        <div className="bg-white dark:bg-slate-900 p-5 rounded-2xl border border-slate-200 dark:border-slate-800 shadow-xs">
          <p className="text-xs font-medium text-slate-500 dark:text-slate-400">Primary / Staff Administrators</p>
          <p className="text-2xl font-bold text-slate-700 dark:text-slate-300 mt-1">
            {admins.filter(a => !a.is_student_admin).length}
          </p>
          <p className="text-[11px] text-slate-400 mt-1">System & warden admin accounts</p>
        </div>
      </div>

      {/* Admins Table */}
      <div className="bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 shadow-xs overflow-hidden">
        <div className="p-5 border-b border-slate-100 dark:border-slate-800 flex items-center justify-between">
          <h2 className="text-sm font-semibold text-slate-900 dark:text-white flex items-center gap-2">
            <span>Active Administrator Roster</span>
            <span className="text-xs bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-400 px-2 py-0.5 rounded-full font-medium">
              {admins.length}
            </span>
          </h2>
        </div>

        {loading ? (
          <div className="py-16 text-center text-slate-500 flex flex-col items-center justify-center gap-3">
            <Loader2 className="w-8 h-8 animate-spin text-blue-600" />
            <span className="text-sm">Loading administrators...</span>
          </div>
        ) : admins.length === 0 ? (
          <div className="py-16 text-center text-slate-500">
            <Shield className="w-10 h-10 mx-auto text-slate-300 mb-2" />
            <p className="text-sm font-medium">No administrators found</p>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse">
              <thead>
                <tr className="border-b border-slate-200 dark:border-slate-800 bg-slate-50/75 dark:bg-slate-800/50 text-[11px] uppercase tracking-wider font-semibold text-slate-500 dark:text-slate-400">
                  <th className="py-3.5 px-4">Administrator</th>
                  <th className="py-3.5 px-4">Login ID (Email)</th>
                  <th className="py-3.5 px-4">Original Email (OTP & Alerts)</th>
                  <th className="py-3.5 px-4">Account Type</th>
                  <th className="py-3.5 px-4">Created Date</th>
                  <th className="py-3.5 px-4 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800 text-xs">
                {admins.map((adm) => {
                  const aid = adm.id || adm._id;
                  const isCurrent = (adm.email === currentUser?.email || aid === currentUser?.id);
                  const isMaster = adm.email === 'admin@gbh.local';

                  return (
                    <tr key={aid} className="hover:bg-slate-50/50 dark:hover:bg-slate-800/30 transition-colors">
                      <td className="py-3.5 px-4">
                        <div className="flex items-center gap-2.5">
                          <div className="w-8 h-8 rounded-full bg-blue-100 dark:bg-blue-900/60 text-blue-700 dark:text-blue-300 flex items-center justify-center font-bold text-xs uppercase shrink-0">
                            {adm.name ? adm.name.charAt(0) : 'A'}
                          </div>
                          <div>
                            <p className="font-semibold text-slate-900 dark:text-white flex items-center gap-1.5">
                              <span>{adm.name || 'Administrator'}</span>
                              {isCurrent && (
                                <span className="text-[10px] bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300 px-1.5 py-0.2 rounded font-medium">
                                  You
                                </span>
                              )}
                            </p>
                            {adm.phone && (
                              <p className="text-[11px] text-slate-400 flex items-center gap-1 mt-0.5">
                                <Phone className="w-3 h-3" />
                                <span>{adm.phone}</span>
                              </p>
                            )}
                          </div>
                        </div>
                      </td>

                      <td className="py-3.5 px-4 font-mono font-medium text-slate-800 dark:text-slate-200">
                        <div className="flex items-center gap-1.5">
                          <span className="bg-slate-100 dark:bg-slate-800 px-2 py-0.5 rounded text-blue-600 dark:text-blue-400">
                            {adm.email}
                          </span>
                          <button
                            type="button"
                            onClick={() => copyToClipboard(adm.email, aid)}
                            className="p-1 text-slate-400 hover:text-slate-600 dark:hover:text-slate-200 cursor-pointer"
                            title="Copy Login Email"
                          >
                            {copiedId === aid ? (
                              <Check className="w-3.5 h-3.5 text-emerald-500" />
                            ) : (
                              <Copy className="w-3.5 h-3.5" />
                            )}
                          </button>
                        </div>
                      </td>

                      <td className="py-3.5 px-4 text-slate-600 dark:text-slate-300">
                        <div className="flex items-center gap-1.5">
                          <Mail className="w-3.5 h-3.5 text-slate-400 shrink-0" />
                          <span>{adm.original_email || adm.email}</span>
                        </div>
                      </td>

                      <td className="py-3.5 px-4">
                        {adm.is_student_admin ? (
                          <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-[11px] font-semibold bg-blue-50 text-blue-700 dark:bg-blue-950 dark:text-blue-300 border border-blue-200 dark:border-blue-800">
                            <GraduationCap className="w-3 h-3" />
                            <span>Student Admin</span>
                          </span>
                        ) : (
                          <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-[11px] font-semibold bg-purple-50 text-purple-700 dark:bg-purple-950 dark:text-purple-300 border border-purple-200 dark:border-purple-800">
                            <Shield className="w-3 h-3" />
                            <span>Staff Admin</span>
                          </span>
                        )}
                      </td>

                      <td className="py-3.5 px-4 text-slate-500">
                        {formatDate(adm.created_at)}
                      </td>

                      <td className="py-3.5 px-4 text-right">
                        {isMaster ? (
                          <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded text-[11px] font-semibold bg-slate-100 dark:bg-slate-800 text-slate-500">
                            Permanent Master
                          </span>
                        ) : isCurrent ? (
                          <span className="text-[11px] text-slate-400 italic">Active Session</span>
                        ) : (adm.is_student_admin && studentAdminCount <= 1) ? (
                          <span className="text-[11px] text-amber-600 dark:text-amber-400 font-medium" title="At least one student administrator must remain active">
                            Min 1 Required
                          </span>
                        ) : (
                          <button
                            type="button"
                            onClick={() => setDeleteModalAdmin(adm)}
                            className="p-1.5 text-slate-400 hover:text-rose-600 hover:bg-rose-50 dark:hover:bg-rose-950/60 rounded-lg transition-colors cursor-pointer"
                            title="Remove Administrator"
                          >
                            <Trash2 className="w-4 h-4" />
                          </button>
                        )}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Add Administrator Modal */}
      {modalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-900/60 backdrop-blur-xs animate-in fade-in">
          <div className="w-full max-w-xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-3xl shadow-2xl p-6 md:p-8 overflow-y-auto max-h-[90vh]">
            <div className="flex items-center justify-between pb-4 border-b border-slate-100 dark:border-slate-800">
              <div className="flex items-center gap-2.5">
                <div className="w-10 h-10 rounded-xl bg-blue-100 dark:bg-blue-950 text-blue-600 dark:text-blue-400 flex items-center justify-center">
                  <UserPlus className="w-5 h-5" />
                </div>
                <div>
                  <h3 className="text-lg font-bold text-slate-900 dark:text-white">Add Portal Administrator</h3>
                  <p className="text-xs text-slate-500 dark:text-slate-400">
                    Grant administrative rights with auto-generated login credentials
                  </p>
                </div>
              </div>
              <button
                type="button"
                onClick={() => setModalOpen(false)}
                className="text-slate-400 hover:text-slate-600 dark:hover:text-slate-200 text-lg cursor-pointer"
              >
                &times;
              </button>
            </div>

            {error && (
              <div className="mt-4 p-3 bg-rose-50 dark:bg-rose-950 border border-rose-200 dark:border-rose-800 rounded-xl text-xs text-rose-600 dark:text-rose-400 flex items-center gap-2">
                <AlertCircle className="w-4 h-4 shrink-0" />
                <span>{error}</span>
              </div>
            )}

            <form onSubmit={handleCreateAdmin} className="mt-5 space-y-5">
              {/* Source Switcher */}
              <div>
                <label className="block text-xs font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400 mb-2">
                  Select Source Category
                </label>
                <div className="grid grid-cols-2 gap-2 bg-slate-100 dark:bg-slate-800/70 p-1 rounded-xl">
                  <button
                    type="button"
                    onClick={() => { setSource('student'); setError(''); }}
                    className={`py-2 px-3 text-xs font-semibold rounded-lg flex items-center justify-center gap-2 transition-all cursor-pointer ${
                      source === 'student'
                        ? 'bg-white dark:bg-slate-900 text-blue-600 dark:text-blue-400 shadow-xs'
                        : 'text-slate-600 dark:text-slate-400 hover:text-slate-900'
                    }`}
                  >
                    <GraduationCap className="w-4 h-4" />
                    <span>Registered Student</span>
                  </button>

                  <button
                    type="button"
                    onClick={() => { setSource('other'); setError(''); }}
                    className={`py-2 px-3 text-xs font-semibold rounded-lg flex items-center justify-center gap-2 transition-all cursor-pointer ${
                      source === 'other'
                        ? 'bg-white dark:bg-slate-900 text-purple-600 dark:text-purple-400 shadow-xs'
                        : 'text-slate-600 dark:text-slate-400 hover:text-slate-900'
                    }`}
                  >
                    <Building2 className="w-4 h-4" />
                    <span>Other (External Staff)</span>
                  </button>
                </div>
              </div>

              {/* Student Selection Mode */}
              {source === 'student' && (
                <div className="space-y-4">
                  <div>
                    <label className="block text-xs font-medium text-slate-700 dark:text-slate-300 mb-1.5">
                      Search & Select Student <span className="text-rose-500">*</span>
                    </label>

                    {/* Search Filter Input */}
                    <div className="relative mb-2">
                      <Search className="w-4 h-4 absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" />
                      <input
                        type="text"
                        value={studentSearch}
                        onChange={(e) => setStudentSearch(e.target.value)}
                        placeholder="Search student by name, ID (e.g. GBH-2026-043), room, or email..."
                        className="w-full pl-9 pr-4 py-2 bg-slate-50 dark:bg-slate-800/80 border border-slate-200 dark:border-slate-700 rounded-xl text-xs text-slate-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-blue-500"
                      />
                    </div>

                    {/* Student Select dropdown */}
                    <select
                      value={selectedStudentId}
                      onChange={(e) => setSelectedStudentId(e.target.value)}
                      required
                      className="w-full px-3.5 py-2.5 bg-slate-50 dark:bg-slate-800/80 border border-slate-200 dark:border-slate-700 rounded-xl text-xs text-slate-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-blue-500"
                    >
                      <option value="">-- Choose a student ({filteredStudents.length} matches) --</option>
                      {filteredStudents.map((s) => {
                        const sid = s.student_id || s.id || s._id;
                        return (
                          <option key={sid} value={sid}>
                            {s.name} (ID: {s.student_id} • Room: {s.hostel_room_number || 'N/A'} • {s.email})
                          </option>
                        );
                      })}
                    </select>
                  </div>

                  {selectedStudent && (
                    <div className="p-4 bg-blue-50/70 dark:bg-blue-950/40 border border-blue-200 dark:border-blue-900/60 rounded-2xl space-y-2 text-xs">
                      <div className="flex items-center justify-between">
                        <span className="font-semibold text-blue-900 dark:text-blue-200">Selected Profile:</span>
                        <span className="font-mono text-[11px] bg-blue-100 dark:bg-blue-900 text-blue-800 dark:text-blue-300 px-2 py-0.5 rounded">
                          {selectedStudent.student_id}
                        </span>
                      </div>
                      <p className="text-slate-700 dark:text-slate-300">
                        <strong>Name:</strong> {selectedStudent.name} &bull; <strong>Room:</strong> {selectedStudent.hostel_room_number}
                      </p>
                      <p className="text-slate-700 dark:text-slate-300">
                        <strong>Original / Contact Email:</strong> {selectedStudent.email}
                      </p>
                      <div className="pt-2 border-t border-blue-200/70 dark:border-blue-800/60 flex items-center justify-between">
                        <span className="font-medium text-blue-900 dark:text-blue-200">Auto-Generated Admin Login ID:</span>
                        <span className="font-mono font-bold text-blue-700 dark:text-blue-400 bg-white dark:bg-slate-900 px-2.5 py-1 rounded-lg border border-blue-200 dark:border-blue-800">
                          {previewLoginEmail}
                        </span>
                      </div>
                      <p className="text-[11px] text-blue-600/80 dark:text-blue-400/80 italic">
                        * When this admin forgets their password, the verification OTP is automatically routed to their original email ({selectedStudent.email}).
                      </p>
                    </div>
                  )}
                </div>
              )}

              {/* Other (External Staff) Selection Mode */}
              {source === 'other' && (
                <div className="space-y-3.5">
                  <div>
                    <label className="block text-xs font-medium text-slate-700 dark:text-slate-300 mb-1">
                      Full Name <span className="text-rose-500">*</span>
                    </label>
                    <input
                      type="text"
                      value={otherName}
                      onChange={(e) => setOtherName(e.target.value)}
                      required
                      placeholder="e.g. Ramesh Hegde"
                      className="w-full px-3.5 py-2.5 bg-slate-50 dark:bg-slate-800/80 border border-slate-200 dark:border-slate-700 rounded-xl text-xs text-slate-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-purple-500"
                    />
                  </div>

                  <div>
                    <label className="block text-xs font-medium text-slate-700 dark:text-slate-300 mb-1">
                      Original / Contact Email <span className="text-rose-500">*</span>
                    </label>
                    <input
                      type="email"
                      value={otherEmail}
                      onChange={(e) => setOtherEmail(e.target.value)}
                      required
                      placeholder="e.g. ramesh.hegde@gmail.com (for OTP & alerts)"
                      className="w-full px-3.5 py-2.5 bg-slate-50 dark:bg-slate-800/80 border border-slate-200 dark:border-slate-700 rounded-xl text-xs text-slate-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-purple-500"
                    />
                  </div>

                  <div>
                    <label className="block text-xs font-medium text-slate-700 dark:text-slate-300 mb-1">
                      Phone Number (Optional)
                    </label>
                    <input
                      type="tel"
                      value={otherPhone}
                      onChange={(e) => setOtherPhone(e.target.value)}
                      placeholder="e.g. +91 98765 43210"
                      className="w-full px-3.5 py-2.5 bg-slate-50 dark:bg-slate-800/80 border border-slate-200 dark:border-slate-700 rounded-xl text-xs text-slate-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-purple-500"
                    />
                  </div>

                  <div className="p-3 bg-purple-50/70 dark:bg-purple-950/40 border border-purple-200 dark:border-purple-900/60 rounded-2xl flex items-center justify-between text-xs">
                    <span className="font-medium text-purple-900 dark:text-purple-200">Admin Login ID:</span>
                    <span className="font-mono font-bold text-purple-700 dark:text-purple-300 bg-white dark:bg-slate-900 px-2 py-0.5 rounded border border-purple-200 dark:border-purple-800">
                      {previewLoginEmail}
                    </span>
                  </div>
                </div>
              )}

              {/* Password Input with Generate Option */}
              <div className="space-y-2">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-medium text-slate-700 dark:text-slate-300">
                    Administrator Password Security <span className="text-rose-500">*</span>
                  </span>
                  <button
                    type="button"
                    onClick={generateRandomPassword}
                    className="text-[11px] font-semibold text-blue-600 dark:text-blue-400 hover:underline inline-flex items-center gap-1 cursor-pointer"
                  >
                    <Sparkles className="w-3 h-3" />
                    <span>Generate Strong Password</span>
                  </button>
                </div>

                <StrongPasswordFields
                  password={password}
                  onPasswordChange={setPassword}
                  confirmPassword={confirmPassword}
                  onConfirmPasswordChange={setConfirmPassword}
                  passwordLabel="Administrator Password"
                  confirmLabel="Confirm Administrator Password"
                  required
                />
                <p className="text-[11px] text-slate-400">
                  The admin will sign in with <code>{previewLoginEmail}</code> and this password.
                </p>
              </div>

              {/* Actions */}
              <div className="flex items-center justify-end gap-3 pt-3 border-t border-slate-100 dark:border-slate-800">
                <button
                  type="button"
                  onClick={() => setModalOpen(false)}
                  className="px-4 py-2 text-xs font-semibold text-slate-600 dark:text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800 rounded-xl cursor-pointer"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={submitting || !isStrongPassword(password) || password !== confirmPassword}
                  className="px-5 py-2.5 bg-blue-600 hover:bg-blue-700 text-white font-semibold text-xs rounded-xl transition-colors shadow-xs flex items-center gap-2 cursor-pointer disabled:opacity-50 disabled:cursor-not-allowed"
                >
                  {submitting && <Loader2 className="w-3.5 h-3.5 animate-spin" />}
                  <span>Create Administrator</span>
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Delete Confirmation Modal */}
      {deleteModalAdmin && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-900/60 backdrop-blur-xs animate-in fade-in">
          <div className="w-full max-w-md bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-3xl shadow-2xl p-6 space-y-4">
            <div className="w-12 h-12 rounded-2xl bg-rose-100 dark:bg-rose-950 text-rose-600 dark:text-rose-400 flex items-center justify-center mx-auto">
              <AlertTriangle className="w-6 h-6" />
            </div>

            <div className="text-center">
              <h3 className="text-base font-bold text-slate-900 dark:text-white">Remove Administrator Account?</h3>
              <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">
                Are you sure you want to revoke administrative access for <strong>{deleteModalAdmin.name}</strong> (<code>{deleteModalAdmin.email}</code>)?
              </p>
              {deleteModalAdmin.is_student_admin && (
                <p className="text-[11px] text-blue-600 dark:text-blue-400 mt-2">
                  * Note: Their regular student profile will remain intact.
                </p>
              )}
            </div>

            <div className="flex items-center justify-center gap-3 pt-2">
              <button
                type="button"
                onClick={() => setDeleteModalAdmin(null)}
                className="px-4 py-2 text-xs font-semibold text-slate-600 dark:text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800 rounded-xl cursor-pointer"
              >
                Cancel
              </button>
              <button
                type="button"
                onClick={handleDeleteAdmin}
                className="px-4 py-2 bg-rose-600 hover:bg-rose-700 text-white font-semibold text-xs rounded-xl transition-colors shadow-xs cursor-pointer"
              >
                Yes, Remove Admin
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

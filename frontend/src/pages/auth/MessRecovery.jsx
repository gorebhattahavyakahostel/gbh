import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import { ShieldAlert, Users, KeyRound, CheckCircle2, AlertCircle } from 'lucide-react';
import api from '../../api/client';
import StrongPasswordFields from '../../components/common/StrongPasswordFields';
import { isStrongPassword } from '../../utils/passwordValidation';

export default function MessRecovery() {
  const [step, setStep] = useState(1); // 1: Room No, 2: Select 2 Students, 3: Dual OTP & Password
  const [roomNumber, setRoomNumber] = useState('');
  const [sessionId, setSessionId] = useState('');
  const [eligibleStudents, setEligibleStudents] = useState([]);
  const [student1Id, setStudent1Id] = useState('');
  const [student2Id, setStudent2Id] = useState('');
  const [otp1, setOtp1] = useState('');
  const [otp2, setOtp2] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [error, setError] = useState('');
  const [success, setSuccess] = useState(false);
  const [loading, setLoading] = useState(false);

  // Step 1: Check active room & fetch masked student roster
  const handleInitiate = async (e) => {
    e.preventDefault();
    setError('');
    setLoading(true);
    try {
      const res = await api.post('/auth/mess-recovery/initiate', {
        room_number: parseInt(roomNumber, 10)
      });
      if (res.data.success) {
        setSessionId(res.data.data.session_id);
        setEligibleStudents(res.data.data.eligible_students);
        if (res.data.data.eligible_students.length >= 2) {
          setStudent1Id(res.data.data.eligible_students[0].student_id);
          setStudent2Id(res.data.data.eligible_students[1].student_id);
        }
        setStep(2);
      }
    } catch (err) {
      setError(err.response?.data?.error || 'Recovery rejected. Only active mess room can request recovery.');
    } finally {
      setLoading(false);
    }
  };

  // Step 2: Send dual OTPs to both selected students
  const handleSendOtps = async (e) => {
    e.preventDefault();
    setError('');
    if (student1Id === student2Id) {
      setError('You must select two distinct students.');
      return;
    }
    setLoading(true);
    try {
      const res = await api.post('/auth/mess-recovery/send-otps', {
        session_id: sessionId,
        room_number: parseInt(roomNumber, 10),
        student1_id: student1Id,
        student2_id: student2Id
      });
      if (res.data.success) {
        setStep(3);
      }
    } catch (err) {
      setError(err.response?.data?.error || 'Failed to send OTPs.');
    } finally {
      setLoading(false);
    }
  };

  // Step 3: Verify dual OTPs & update mess password
  const handleVerifyDualOtps = async (e) => {
    e.preventDefault();
    setError('');

    if (newPassword !== confirmPassword) {
      setError('New password and confirm password do not match.');
      return;
    }
    if (!isStrongPassword(newPassword)) {
      setError('Please satisfy all strong password requirements.');
      return;
    }
    setLoading(true);
    try {
      const res = await api.post('/auth/mess-recovery/verify', {
        session_id: sessionId,
        room_number: parseInt(roomNumber, 10),
        otp1,
        otp2,
        new_password: newPassword,
        confirm_password: confirmPassword
      });
      if (res.data.success) {
        setSuccess(true);
      }
    } catch (err) {
      setError(err.response?.data?.error || 'Dual OTP verification failed.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen flex items-center justify-center bg-slate-50 dark:bg-slate-950 p-4">
      <div className="w-full max-w-lg bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-3xl p-8 shadow-xl">
        <div className="text-center mb-6">
          <div className="inline-flex items-center justify-center w-12 h-12 rounded-2xl bg-amber-100 dark:bg-amber-950 text-amber-600 dark:text-amber-400 mb-3">
            <ShieldAlert className="w-6 h-6" />
          </div>
          <h1 className="text-2xl font-bold text-slate-900 dark:text-white">Mess Account Recovery</h1>
          <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">
            Section 8 Security Requirement: Dual-student OTP verification for the active mess room
          </p>
        </div>

        {error && (
          <div className="mb-4 p-3 bg-rose-50 dark:bg-rose-950 border border-rose-200 dark:border-rose-800 rounded-xl text-sm text-rose-600 dark:text-rose-400 flex items-center gap-2">
            <AlertCircle className="w-4 h-4 shrink-0" />
            <span>{error}</span>
          </div>
        )}

        {success ? (
          <div className="text-center space-y-4">
            <div className="p-4 bg-emerald-50 dark:bg-emerald-950 border border-emerald-200 dark:border-emerald-800 rounded-2xl text-emerald-700 dark:text-emerald-300">
              <CheckCircle2 className="w-8 h-8 text-emerald-500 mx-auto mb-2" />
              <p className="font-semibold text-sm">Mess Password Reset Successfully!</p>
              <p className="text-xs mt-1">
                Room {roomNumber} mess account password updated and verified by 2 resident students.
              </p>
            </div>
            <Link
              to="/login"
              className="inline-block w-full py-2.5 px-4 bg-blue-600 text-white font-semibold rounded-xl text-sm"
            >
              Back to Sign In
            </Link>
          </div>
        ) : step === 1 ? (
          <form onSubmit={handleInitiate} className="space-y-4">
            <div>
              <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 uppercase tracking-wider mb-1.5">
                Mess Room Number
              </label>
              <input
                type="number"
                required
                value={roomNumber}
                onChange={(e) => setRoomNumber(e.target.value)}
                placeholder="e.g. 206"
                className="w-full px-4 py-2.5 bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-xl text-sm text-slate-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-blue-500"
              />
              <p className="text-[11px] text-slate-400 mt-1">
                Note: Inactive mess rooms are strictly rejected from password recovery.
              </p>
            </div>
            <button
              type="submit"
              disabled={loading}
              className="w-full py-3 bg-blue-600 hover:bg-blue-700 text-white font-semibold rounded-xl text-sm shadow-md transition-colors disabled:opacity-50"
            >
              {loading ? 'Verifying Active Room...' : 'Check Room & Continue'}
            </button>
            <div className="text-center">
              <Link to="/login" className="text-xs text-slate-500 hover:underline">
                Back to Sign In
              </Link>
            </div>
          </form>
        ) : step === 2 ? (
          <form onSubmit={handleSendOtps} className="space-y-4">
            <p className="text-xs text-slate-600 dark:text-slate-400">
              Select two distinct students residing in <strong>Room {roomNumber}</strong>. Separate OTPs will be dispatched to their registered emails.
            </p>

            <div>
              <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 uppercase tracking-wider mb-1">
                Student 1
              </label>
              <select
                value={student1Id}
                onChange={(e) => setStudent1Id(e.target.value)}
                className="w-full px-3 py-2 bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-xl text-sm text-slate-900 dark:text-white"
              >
                {eligibleStudents.map((s) => (
                  <option key={s.student_id} value={s.student_id}>
                    {s.name} ({s.masked_email})
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 uppercase tracking-wider mb-1">
                Student 2
              </label>
              <select
                value={student2Id}
                onChange={(e) => setStudent2Id(e.target.value)}
                className="w-full px-3 py-2 bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-xl text-sm text-slate-900 dark:text-white"
              >
                {eligibleStudents.map((s) => (
                  <option key={s.student_id} value={s.student_id}>
                    {s.name} ({s.masked_email})
                  </option>
                ))}
              </select>
            </div>

            <button
              type="submit"
              disabled={loading || student1Id === student2Id}
              className="w-full py-3 bg-blue-600 hover:bg-blue-700 text-white font-semibold rounded-xl text-sm shadow-md transition-colors disabled:opacity-50"
            >
              {loading ? 'Dispatching OTPs...' : 'Dispatch OTPs to Both Students'}
            </button>
          </form>
        ) : (
          <form onSubmit={handleVerifyDualOtps} className="space-y-4">
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 uppercase tracking-wider mb-1">
                  Student 1 OTP
                </label>
                <input
                  type="text"
                  required
                  maxLength={6}
                  value={otp1}
                  onChange={(e) => setOtp1(e.target.value)}
                  placeholder="OTP 1"
                  className="w-full text-center tracking-widest text-base font-bold py-2 bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-xl text-slate-900 dark:text-white"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 uppercase tracking-wider mb-1">
                  Student 2 OTP
                </label>
                <input
                  type="text"
                  required
                  maxLength={6}
                  value={otp2}
                  onChange={(e) => setOtp2(e.target.value)}
                  placeholder="OTP 2"
                  className="w-full text-center tracking-widest text-base font-bold py-2 bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-xl text-slate-900 dark:text-white"
                />
              </div>
            </div>

            <StrongPasswordFields
              password={newPassword}
              onPasswordChange={setNewPassword}
              confirmPassword={confirmPassword}
              onConfirmPasswordChange={setConfirmPassword}
              passwordLabel="New Mess Password"
              confirmLabel="Confirm New Password"
              required
            />

            <button
              type="submit"
              disabled={
                loading ||
                !otp1.trim() ||
                !otp2.trim() ||
                !isStrongPassword(newPassword) ||
                newPassword !== confirmPassword
              }
              className="w-full py-3 bg-emerald-600 hover:bg-emerald-700 text-white font-semibold rounded-xl text-sm shadow-md transition-colors disabled:opacity-50 disabled:cursor-not-allowed"
            >
              {loading ? 'Verifying Dual OTPs...' : 'Verify Dual OTPs & Reset Password'}
            </button>
          </form>
        )}
      </div>
    </div>
  );
}

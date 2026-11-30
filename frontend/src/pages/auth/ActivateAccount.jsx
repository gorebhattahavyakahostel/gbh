import React, { useState, useEffect, useRef } from 'react';
import { useSearchParams, useNavigate, Link } from 'react-router-dom';
import { ShieldCheck, Lock, Mail, KeyRound, AlertCircle, CheckCircle2, RotateCcw } from 'lucide-react';
import api from '../../api/client';

export default function ActivateAccount() {
  const [searchParams] = useSearchParams();
  const token = searchParams.get('token') || '';

  const [studentInfo, setStudentInfo] = useState(null);
  const [sessionId, setSessionId] = useState('');
  const [otp, setOtp] = useState('');
  const [password, setPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [error, setError] = useState('');
  const [success, setSuccess] = useState(false);
  const [otpSent, setOtpSent] = useState(false);
  const [loading, setLoading] = useState(false);
  const [fetchingInfo, setFetchingInfo] = useState(true);
  const autoSentForToken = useRef(null);

  // Load student info from token on mount
  useEffect(() => {
    const fetchInfo = async () => {
      if (!token) {
        setError('No activation token found in URL. Please use the link sent to your registered email.');
        setFetchingInfo(false);
        return;
      }
      try {
        const res = await api.get(`/auth/student-activation/info?token=${encodeURIComponent(token)}`);
        if (res.data.success) {
          setStudentInfo(res.data.data);
          // Auto dispatch the OTP once per token. React StrictMode runs effects twice in
          // development, which e-mailed two different OTPs and only the second one worked.
          if (autoSentForToken.current !== token) {
            autoSentForToken.current = token;
            sendOtp(token);
          }
        }
      } catch (err) {
        setError(err.response?.data?.error || 'Invalid or expired activation link.');
      } finally {
        setFetchingInfo(false);
      }
    };
    fetchInfo();
  }, [token]);

  const sendOtp = async (tok) => {
    setError('');
    setLoading(true);
    try {
      const res = await api.post('/auth/student-activation/send-otp', { token: tok || token });
      if (res.data.success) {
        setSessionId(res.data.data.session_id);
        setOtpSent(true);
      }
    } catch (err) {
      setError(err.response?.data?.error || 'Failed to dispatch activation OTP.');
    } finally {
      setLoading(false);
    }
  };

  const handleActivateWithOtp = async (e) => {
    e.preventDefault();
    setError('');

    if (!otp || otp.length !== 6) {
      setError('Please enter the 6-digit OTP sent to your registered email.');
      return;
    }
    if (password !== confirmPassword) {
      setError('Passwords do not match.');
      return;
    }
    if (password.length < 8) {
      setError('Password must be at least 8 characters long.');
      return;
    }

    setLoading(true);
    try {
      const res = await api.post('/auth/student-activate', {
        token,
        session_id: sessionId,
        otp,
        password
      });
      if (res.data.success) {
        setSuccess(true);
      }
    } catch (err) {
      setError(err.response?.data?.error || 'Failed to verify OTP or activate account.');
    } finally {
      setLoading(false);
    }
  };

  if (fetchingInfo) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-slate-50 dark:bg-slate-950">
        <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-blue-600"></div>
      </div>
    );
  }

  return (
    <div className="min-h-screen flex items-center justify-center bg-slate-50 dark:bg-slate-950 p-4">
      <div className="w-full max-w-md bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-3xl p-8 shadow-xl">
        <div className="text-center mb-6">
          <div className="inline-flex items-center justify-center w-12 h-12 rounded-2xl bg-blue-100 dark:bg-blue-900 text-blue-600 dark:text-blue-400 mb-3">
            <ShieldCheck className="w-6 h-6" />
          </div>
          <h1 className="text-2xl font-bold text-slate-900 dark:text-white">Student Account Activation</h1>
          <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">
            Mandatory email OTP verification and password creation
          </p>
        </div>

        {/* Student Profile Identity Banner */}
        {studentInfo && (
          <div className="mb-5 p-3.5 bg-slate-50 dark:bg-slate-800/60 rounded-2xl border border-slate-200/80 dark:border-slate-700/80 text-xs space-y-1">
            <div className="flex justify-between">
              <span className="text-slate-500">Student Name:</span>
              <span className="font-bold text-slate-900 dark:text-white">{studentInfo.name}</span>
            </div>
            <div className="flex justify-between">
              <span className="text-slate-500">Student ID:</span>
              <span className="font-semibold text-slate-700 dark:text-slate-300">{studentInfo.student_id}</span>
            </div>
            <div className="flex justify-between">
              <span className="text-slate-500">Registered Email:</span>
              <span className="font-semibold text-blue-600 dark:text-blue-400">{studentInfo.masked_email}</span>
            </div>
            {studentInfo.room_number && (
              <div className="flex justify-between">
                <span className="text-slate-500">Hostel Room:</span>
                <span className="font-semibold text-slate-700 dark:text-slate-300">Room {studentInfo.room_number}</span>
              </div>
            )}
          </div>
        )}

        {success ? (
          <div className="text-center space-y-4">
            <div className="p-4 bg-emerald-50 dark:bg-emerald-950 border border-emerald-200 dark:border-emerald-800 rounded-2xl text-emerald-700 dark:text-emerald-300 flex flex-col items-center gap-2">
              <CheckCircle2 className="w-8 h-8 text-emerald-500" />
              <p className="font-semibold text-sm">Account Verified & Activated!</p>
              <p className="text-xs">
                Your email has been verified via OTP and your password is set. You can now log in.
              </p>
            </div>
            <Link
              to="/login"
              className="inline-block w-full py-2.5 px-4 bg-blue-600 hover:bg-blue-700 text-white font-semibold rounded-xl text-sm transition-colors"
            >
              Proceed to Sign In
            </Link>
          </div>
        ) : (
          <form onSubmit={handleActivateWithOtp} className="space-y-4">
            {error && (
              <div className="p-3 bg-rose-50 dark:bg-rose-950 border border-rose-200 dark:border-rose-800 rounded-xl text-xs text-rose-600 dark:text-rose-400 flex items-center gap-2">
                <AlertCircle className="w-4 h-4 shrink-0" />
                <span>{error}</span>
              </div>
            )}

            {/* OTP Section */}
            <div>
              <div className="flex items-center justify-between mb-1.5">
                <label className="text-xs font-semibold text-slate-700 dark:text-slate-300 uppercase tracking-wider">
                  Verification OTP (Sent to Email)
                </label>
                <button
                  type="button"
                  onClick={() => sendOtp(token)}
                  disabled={loading}
                  className="text-xs text-blue-600 dark:text-blue-400 hover:underline inline-flex items-center gap-1"
                >
                  <RotateCcw className="w-3 h-3" />
                  <span>Resend OTP</span>
                </button>
              </div>
              <div className="relative">
                <KeyRound className="w-5 h-5 absolute left-3.5 top-2.5 text-slate-400" />
                <input
                  type="text"
                  required
                  maxLength={6}
                  value={otp}
                  onChange={(e) => setOtp(e.target.value.trim())}
                  placeholder="Enter 6-digit OTP"
                  className="w-full pl-11 pr-4 py-2.5 text-center tracking-widest text-lg font-bold bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-xl text-slate-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-blue-500"
                />
              </div>
            </div>

            {/* Password Fields */}
            <div>
              <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 uppercase tracking-wider mb-1.5">
                Create New Password
              </label>
              <div className="relative">
                <Lock className="w-5 h-5 absolute left-3.5 top-3 text-slate-400" />
                <input
                  type="password"
                  required
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="Minimum 8 characters"
                  className="w-full pl-11 pr-4 py-2.5 bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-xl text-sm text-slate-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-blue-500"
                />
              </div>
            </div>

            <div>
              <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 uppercase tracking-wider mb-1.5">
                Confirm Password
              </label>
              <div className="relative">
                <Lock className="w-5 h-5 absolute left-3.5 top-3 text-slate-400" />
                <input
                  type="password"
                  required
                  value={confirmPassword}
                  onChange={(e) => setConfirmPassword(e.target.value)}
                  placeholder="Repeat new password"
                  className="w-full pl-11 pr-4 py-2.5 bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-xl text-sm text-slate-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-blue-500"
                />
              </div>
            </div>

            <button
              type="submit"
              disabled={loading || !token}
              className="w-full py-3 bg-blue-600 hover:bg-blue-700 text-white font-semibold rounded-xl text-sm shadow-md transition-colors disabled:opacity-50"
            >
              {loading ? 'Verifying OTP & Activating...' : 'Verify OTP & Activate Account'}
            </button>

            <div className="text-center pt-2">
              <Link to="/login" className="text-xs text-slate-500 hover:underline">
                Back to Sign In
              </Link>
            </div>
          </form>
        )}
      </div>
    </div>
  );
}

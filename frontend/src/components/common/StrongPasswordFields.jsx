import React, { useState } from 'react';
import { Lock, Eye, EyeOff, CheckCircle2, XCircle, AlertCircle } from 'lucide-react';
import { evaluatePassword } from '../../utils/passwordValidation';

export default function StrongPasswordFields({
  password,
  onPasswordChange,
  confirmPassword,
  onConfirmPasswordChange,
  passwordLabel = 'New Password',
  confirmLabel = 'Confirm New Password',
  passwordPlaceholder = 'Enter strong password (e.g. Mess@123)',
  confirmPlaceholder = 'Re-enter new password',
  compact = false,
}) {
  const [showPwd, setShowPwd] = useState(false);
  const [showConfirm, setShowConfirm] = useState(false);

  const { isValid, checks } = evaluatePassword(password);
  const hasPassword = (password || '').length > 0;
  const hasConfirm = (confirmPassword || '').length > 0;
  const matches = password === confirmPassword;

  return (
    <div className="space-y-3.5">
      {/* New Password */}
      <div>
        <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 uppercase tracking-wider mb-1.5">
          {passwordLabel} <span className="text-rose-500">*</span>
        </label>
        <div className="relative">
          <Lock className="w-4 h-4 sm:w-5 sm:h-5 absolute left-3.5 top-1/2 -translate-y-1/2 text-slate-400" />
          <input
            type={showPwd ? 'text' : 'password'}
            required
            value={password}
            onChange={(e) => onPasswordChange(e.target.value)}
            placeholder={passwordPlaceholder}
            className="w-full pl-10 sm:pl-11 pr-11 py-2.5 bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-xl text-sm text-slate-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-blue-500 transition-colors"
          />
          <button
            type="button"
            onClick={() => setShowPwd((prev) => !prev)}
            className="absolute right-3.5 top-1/2 -translate-y-1/2 text-slate-400 hover:text-slate-600 dark:hover:text-slate-200 transition-colors cursor-pointer"
            tabIndex={-1}
            aria-label={showPwd ? 'Hide password' : 'Show password'}
          >
            {showPwd ? <EyeOff className="w-4 h-4 sm:w-5 sm:h-5" /> : <Eye className="w-4 h-4 sm:w-5 sm:h-5" />}
          </button>
        </div>

        {/* Live Password Requirements Checklist */}
        <div className={`mt-2 p-3 rounded-xl border text-xs ${
          hasPassword && isValid
            ? 'bg-emerald-50/60 dark:bg-emerald-950/30 border-emerald-200 dark:border-emerald-800/60'
            : 'bg-slate-50 dark:bg-slate-800/50 border-slate-200 dark:border-slate-700/70'
        }`}>
          <p className="text-[11px] font-semibold text-slate-600 dark:text-slate-300 mb-1.5">
            Password requirements:
          </p>
          <div className={`grid ${compact ? 'grid-cols-1 sm:grid-cols-2' : 'grid-cols-1'} gap-1`}>
            {checks.map((rule) => (
              <div
                key={rule.key}
                className={`flex items-center gap-1.5 text-[11px] font-medium transition-colors ${
                  rule.met
                    ? 'text-emerald-600 dark:text-emerald-400'
                    : hasPassword
                    ? 'text-rose-600 dark:text-rose-400'
                    : 'text-slate-500 dark:text-slate-400'
                }`}
              >
                {rule.met ? (
                  <CheckCircle2 className="w-3.5 h-3.5 shrink-0 text-emerald-500" />
                ) : (
                  <XCircle className={`w-3.5 h-3.5 shrink-0 ${hasPassword ? 'text-rose-400' : 'text-slate-400'}`} />
                )}
                <span>{rule.label}</span>
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* Confirm New Password */}
      <div>
        <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 uppercase tracking-wider mb-1.5">
          {confirmLabel} <span className="text-rose-500">*</span>
        </label>
        <div className="relative">
          <Lock className="w-4 h-4 sm:w-5 sm:h-5 absolute left-3.5 top-1/2 -translate-y-1/2 text-slate-400" />
          <input
            type={showConfirm ? 'text' : 'password'}
            required
            value={confirmPassword}
            onChange={(e) => onConfirmPasswordChange(e.target.value)}
            placeholder={confirmPlaceholder}
            className="w-full pl-10 sm:pl-11 pr-11 py-2.5 bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-xl text-sm text-slate-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-blue-500 transition-colors"
          />
          <button
            type="button"
            onClick={() => setShowConfirm((prev) => !prev)}
            className="absolute right-3.5 top-1/2 -translate-y-1/2 text-slate-400 hover:text-slate-600 dark:hover:text-slate-200 transition-colors cursor-pointer"
            tabIndex={-1}
            aria-label={showConfirm ? 'Hide confirm password' : 'Show confirm password'}
          >
            {showConfirm ? <EyeOff className="w-4 h-4 sm:w-5 sm:h-5" /> : <Eye className="w-4 h-4 sm:w-5 sm:h-5" />}
          </button>
        </div>

        {hasConfirm && (
          <div className={`text-xs mt-1.5 flex items-center gap-1.5 font-medium ${
            matches ? 'text-emerald-600 dark:text-emerald-400' : 'text-rose-600 dark:text-rose-400'
          }`}>
            {matches ? (
              <>
                <CheckCircle2 className="w-3.5 h-3.5 shrink-0" />
                <span>Passwords match</span>
              </>
            ) : (
              <>
                <AlertCircle className="w-3.5 h-3.5 shrink-0" />
                <span>New password and confirm password do not match.</span>
              </>
            )}
          </div>
        )}
      </div>
    </div>
  );
}

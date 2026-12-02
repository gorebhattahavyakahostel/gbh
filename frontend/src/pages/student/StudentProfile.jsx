import React, { useEffect, useState } from 'react';
import { User, Mail, Phone, Home, Calendar, CreditCard, Shield, KeyRound } from 'lucide-react';
import api from '../../api/client';
import StatusBadge from '../../components/common/StatusBadge';
import ChangePasswordModal from '../../components/ChangePasswordModal';

export default function StudentProfile() {
  const [profile, setProfile] = useState(null);
  const [loading, setLoading] = useState(true);
  const [showChangePassword, setShowChangePassword] = useState(false);

  useEffect(() => {
    const fetchProfile = async () => {
      try {
        const res = await api.get('/students/me/dashboard');
        if (res.data.success) {
          setProfile(res.data.data.profile);
        }
      } catch (e) {
        // handle
      } finally {
        setLoading(false);
      }
    };
    fetchProfile();
  }, []);

  if (loading) {
    return (
      <div className="flex items-center justify-center min-h-[400px]">
        <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-blue-600"></div>
      </div>
    );
  }

  if (!profile) {
    return <p className="text-slate-500">Profile information unavailable.</p>;
  }

  return (
    <div className="max-w-3xl mx-auto space-y-6">
      <div className="bg-white dark:bg-slate-900 rounded-3xl p-8 border border-slate-200 dark:border-slate-800 shadow-xs">
        <div className="flex items-center gap-4 mb-6 pb-6 border-b border-slate-100 dark:border-slate-800">
          <div className="w-16 h-16 rounded-2xl bg-blue-600 text-white flex items-center justify-center text-2xl font-bold">
            {profile.name[0]}
          </div>
          <div>
            <h1 className="text-2xl font-bold text-slate-900 dark:text-white">{profile.name}</h1>
            <p className="text-sm text-slate-500 dark:text-slate-400">
              Hostel Resident &bull; Student ID: {profile.student_id}
            </p>
          </div>
          <div className="ml-auto">
            <StatusBadge status={profile.account_status} />
          </div>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
          <div className="flex items-start gap-3">
            <Mail className="w-5 h-5 text-slate-400 mt-0.5" />
            <div>
              <p className="text-xs text-slate-400 font-semibold uppercase">Registered Email</p>
              <p className="text-sm font-medium text-slate-900 dark:text-white">{profile.email}</p>
            </div>
          </div>

          <div className="flex items-start gap-3">
            <Phone className="w-5 h-5 text-slate-400 mt-0.5" />
            <div>
              <p className="text-xs text-slate-400 font-semibold uppercase">Mobile Number</p>
              <p className="text-sm font-medium text-slate-900 dark:text-white">{profile.mobile}</p>
            </div>
          </div>

          <div className="flex items-start gap-3">
            <Home className="w-5 h-5 text-slate-400 mt-0.5" />
            <div>
              <p className="text-xs text-slate-400 font-semibold uppercase">Hostel Room</p>
              <p className="text-sm font-medium text-slate-900 dark:text-white">Room {profile.hostel_room_number}</p>
            </div>
          </div>

          <div className="flex items-start gap-3">
            <Calendar className="w-5 h-5 text-slate-400 mt-0.5" />
            <div>
              <p className="text-xs text-slate-400 font-semibold uppercase">Joining Date</p>
              <p className="text-sm font-medium text-slate-900 dark:text-white">{profile.joining_date}</p>
            </div>
          </div>

          <div className="flex items-start gap-3">
            <CreditCard className="w-5 h-5 text-slate-400 mt-0.5" />
            <div>
              <p className="text-xs text-slate-400 font-semibold uppercase">Monthly Rent (INR)</p>
              <p className="text-sm font-medium text-slate-900 dark:text-white">₹ {profile.monthly_rent}</p>
            </div>
          </div>

          <div className="flex items-start gap-3">
            <Shield className="w-5 h-5 text-slate-400 mt-0.5" />
            <div>
              <p className="text-xs text-slate-400 font-semibold uppercase">Profile Security</p>
              <p className="text-sm font-medium text-emerald-600 dark:text-emerald-400">
                OTP-Protected Identity
              </p>
              <button
                type="button"
                onClick={() => setShowChangePassword(true)}
                className="mt-2 inline-flex items-center gap-1.5 px-3 py-1.5 bg-blue-50 dark:bg-blue-950/60 hover:bg-blue-100 dark:hover:bg-blue-900/60 text-blue-700 dark:text-blue-300 border border-blue-200 dark:border-blue-800 rounded-xl text-xs font-semibold transition-colors cursor-pointer"
              >
                <KeyRound className="w-3.5 h-3.5" />
                <span>Change Password</span>
              </button>
            </div>
          </div>
        </div>
      </div>
      <ChangePasswordModal isOpen={showChangePassword} onClose={() => setShowChangePassword(false)} />
    </div>
  );
}

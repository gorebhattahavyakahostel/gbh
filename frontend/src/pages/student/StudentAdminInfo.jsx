import React, { useState, useEffect } from 'react';
import { Shield, Mail, Phone, MapPin, Clock, Building2, AlertCircle, MessageSquare } from 'lucide-react';
import { Link } from 'react-router-dom';
import api from '../../api/client';

export default function StudentAdminInfo() {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    const fetchAdminInfo = async () => {
      setLoading(true);
      try {
        const res = await api.get('/feedback/admin-info');
        if (res.data.success) {
          setData(res.data.data);
        }
      } catch (err) {
        setError('Failed to load hostel administration details.');
      } finally {
        setLoading(false);
      }
    };
    fetchAdminInfo();
  }, []);

  if (loading) {
    return (
      <div className="flex items-center justify-center min-h-[400px]">
        <div className="w-8 h-8 border-3 border-blue-600 border-t-transparent rounded-full animate-spin"></div>
      </div>
    );
  }

  return (
    <div className="max-w-4xl mx-auto space-y-6">
      {/* Header */}
      <div>
        <h1 className="text-2xl font-black text-slate-900 dark:text-white tracking-tight flex items-center gap-2.5">
          <Shield className="w-7 h-7 text-blue-600" />
          Hostel Administration & Contacts
        </h1>
        <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">
          Official contact directory for Gore Bhatta Havyaka Hostel (GBH) wardens, student administrators, and office desk
        </p>
      </div>

      {error && (
        <div className="p-4 bg-rose-50 text-rose-600 rounded-2xl flex items-center gap-2 text-xs">
          <AlertCircle className="w-4 h-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {/* Office & Hostel Profile Card */}
      <div className="bg-gradient-to-br from-blue-600 to-indigo-700 text-white rounded-3xl p-6 sm:p-8 shadow-lg space-y-6">
        <div>
          <span className="px-3 py-1 bg-white/20 rounded-full text-xs font-bold uppercase tracking-wider backdrop-blur-xs">
            Hostel Institution
          </span>
          <h2 className="text-2xl font-black mt-2 tracking-tight">
            {data?.hostel_name || 'Gore Bhatta Havyaka Hostel (GBH)'}
          </h2>
          <p className="text-xs text-blue-100 mt-1 max-w-xl">
            {data?.notice || 'For urgent room allocation, mess reduction disputes, or payment queries, please reach out to any administrator below or visit the hostel office.'}
          </p>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 text-xs pt-4 border-t border-white/20">
          <div className="flex items-start gap-3">
            <MapPin className="w-4 h-4 text-blue-200 shrink-0 mt-0.5" />
            <div>
              <p className="font-bold text-white/90">Office Location</p>
              <p className="text-blue-100">{data?.office_location || 'Administrative Block, Ground Floor'}</p>
            </div>
          </div>
          <div className="flex items-start gap-3">
            <Clock className="w-4 h-4 text-blue-200 shrink-0 mt-0.5" />
            <div>
              <p className="font-bold text-white/90">Office Hours</p>
              <p className="text-blue-100">{data?.office_hours || '08:30 AM - 08:00 PM'}</p>
            </div>
          </div>
          <div className="flex items-start gap-3">
            <Phone className="w-4 h-4 text-blue-200 shrink-0 mt-0.5" />
            <div>
              <p className="font-bold text-white/90">Hostel Desk</p>
              <a href={`tel:${data?.contact_phone}`} className="text-white font-semibold hover:underline">
                {data?.contact_phone || '+91 94812 34567'}
              </a>
            </div>
          </div>
          <div className="flex items-start gap-3">
            <Mail className="w-4 h-4 text-blue-200 shrink-0 mt-0.5" />
            <div>
              <p className="font-bold text-white/90">Official Email</p>
              {data?.contact_email ? (
                <a href={`mailto:${data.contact_email}`} className="text-white font-semibold hover:underline truncate block">
                  {data.contact_email}
                </a>
              ) : (
                <span className="text-white font-semibold block">Contact Hostel Office</span>
              )}
            </div>
          </div>
        </div>
      </div>

      {/* Administrators Grid */}
      <div className="space-y-4">
        <div className="flex items-center justify-between">
          <h3 className="font-bold text-slate-900 dark:text-white text-base flex items-center gap-2">
            <Building2 className="w-4 h-4 text-blue-600" />
            Active Administrators ({data?.admins?.length || 0})
          </h3>
          <Link
            to="/student/feedback"
            className="text-xs font-bold text-blue-600 dark:text-blue-400 hover:underline flex items-center gap-1"
          >
            <MessageSquare className="w-3.5 h-3.5" />
            <span>Have an issue? Submit a Report</span>
          </Link>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {data?.admins?.map((admin) => (
            <div
              key={admin.id}
              className="p-5 rounded-3xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 shadow-xs flex flex-col justify-between space-y-4"
            >
              <div className="flex items-start justify-between gap-3">
                <div>
                  <h4 className="font-bold text-slate-900 dark:text-white text-base">
                    {admin.name}
                  </h4>
                  <span className={`inline-block mt-1 px-2.5 py-0.5 rounded-full text-[11px] font-bold ${
                    admin.is_student_admin
                      ? 'bg-purple-100 text-purple-700 dark:bg-purple-900/50 dark:text-purple-300'
                      : 'bg-blue-100 text-blue-700 dark:bg-blue-900/50 dark:text-blue-300'
                  }`}>
                    {admin.role_title}
                  </span>
                </div>
                <div className="w-10 h-10 rounded-2xl bg-blue-50 dark:bg-blue-950/60 text-blue-600 dark:text-blue-400 flex items-center justify-center font-black text-sm">
                  {admin.name?.charAt(0) || 'A'}
                </div>
              </div>

              <div className="pt-3 border-t border-slate-100 dark:border-slate-800 space-y-2 text-xs">
                <div className="flex items-center gap-2 text-slate-600 dark:text-slate-300">
                  <Mail className="w-4 h-4 text-slate-400 shrink-0" />
                  {admin.email?.includes('@') ? (
                    <a href={`mailto:${admin.email}`} className="text-blue-600 dark:text-blue-400 hover:underline font-medium truncate">
                      {admin.email}
                    </a>
                  ) : (
                    <span className="text-slate-600 dark:text-slate-300 font-medium">{admin.email}</span>
                  )}
                </div>
                {admin.phone && (
                  <div className="flex items-center gap-2 text-slate-600 dark:text-slate-300">
                    <Phone className="w-4 h-4 text-slate-400 shrink-0" />
                    <a href={`tel:${admin.phone}`} className="hover:underline font-medium">
                      {admin.phone}
                    </a>
                  </div>
                )}
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}

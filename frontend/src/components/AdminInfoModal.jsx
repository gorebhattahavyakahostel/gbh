import React, { useState, useEffect } from 'react';
import { Shield, Mail, Phone, MapPin, Clock, X, UserCheck, AlertCircle, Building2, ExternalLink } from 'lucide-react';
import api from '../api/client';

export default function AdminInfoModal({ isOpen, onClose }) {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    if (!isOpen) return;
    const fetchAdminInfo = async () => {
      setLoading(true);
      setError('');
      try {
        const res = await api.get('/feedback/admin-info');
        if (res.data.success) {
          setData(res.data.data);
        }
      } catch (err) {
        setError('Failed to load administrative contact details.');
      } finally {
        setLoading(false);
      }
    };
    fetchAdminInfo();
  }, [isOpen]);

  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-900/60 backdrop-blur-xs overflow-y-auto">
      <div className="bg-white dark:bg-slate-900 rounded-3xl max-w-xl w-full border border-slate-200 dark:border-slate-800 shadow-2xl overflow-hidden transition-all my-8">
        {/* Header */}
        <div className="px-6 py-5 bg-gradient-to-r from-blue-600 to-indigo-700 text-white flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="p-2.5 bg-white/15 rounded-2xl backdrop-blur-xs">
              <Shield className="w-5 h-5 text-white" />
            </div>
            <div>
              <h2 className="text-base font-bold tracking-tight">Hostel Administration & Contacts</h2>
              <p className="text-xs text-blue-100">Gore Bhatta Havyaka Hostel (GBH)</p>
            </div>
          </div>
          <button
            onClick={onClose}
            className="p-1.5 rounded-full hover:bg-white/20 text-white/80 hover:text-white transition-colors cursor-pointer"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* Content */}
        <div className="p-6 space-y-6 max-h-[75vh] overflow-y-auto text-xs">
          {loading ? (
            <div className="py-12 flex flex-col items-center justify-center gap-2">
              <div className="w-8 h-8 border-3 border-blue-600 border-t-transparent rounded-full animate-spin"></div>
              <p className="text-slate-500 dark:text-slate-400">Loading administrators...</p>
            </div>
          ) : error ? (
            <div className="p-4 bg-rose-50 text-rose-600 rounded-2xl flex items-center gap-2">
              <AlertCircle className="w-4 h-4 shrink-0" />
              <span>{error}</span>
            </div>
          ) : (
            <>
              {/* Institution & Office Details */}
              <div className="bg-slate-50 dark:bg-slate-800/60 rounded-2xl p-4 border border-slate-200 dark:border-slate-700 space-y-3">
                <div className="flex items-start gap-2.5">
                  <MapPin className="w-4 h-4 text-blue-600 dark:text-blue-400 shrink-0 mt-0.5" />
                  <div>
                    <p className="font-bold text-slate-800 dark:text-slate-200">Office Location</p>
                    <p className="text-slate-600 dark:text-slate-400">{data?.office_location || 'GBH Administrative Block, Ground Floor'}</p>
                  </div>
                </div>
                <div className="flex items-start gap-2.5">
                  <Clock className="w-4 h-4 text-blue-600 dark:text-blue-400 shrink-0 mt-0.5" />
                  <div>
                    <p className="font-bold text-slate-800 dark:text-slate-200">Office Working Hours</p>
                    <p className="text-slate-600 dark:text-slate-400">{data?.office_hours || '08:30 AM - 08:00 PM (Daily)'}</p>
                  </div>
                </div>
                <div className="flex items-start gap-2.5">
                  <Phone className="w-4 h-4 text-blue-600 dark:text-blue-400 shrink-0 mt-0.5" />
                  <div>
                    <p className="font-bold text-slate-800 dark:text-slate-200">Hostel Desk / Emergency Phone</p>
                    <a href={`tel:${data?.contact_phone}`} className="text-blue-600 dark:text-blue-400 font-semibold hover:underline">
                      {data?.contact_phone || '+91 94812 34567'}
                    </a>
                  </div>
                </div>
                <div className="flex items-start gap-2.5">
                  <Mail className="w-4 h-4 text-blue-600 dark:text-blue-400 shrink-0 mt-0.5" />
                  <div>
                    <p className="font-bold text-slate-800 dark:text-slate-200">Official Administrative Email</p>
                    {data?.contact_email ? (
                      <a href={`mailto:${data.contact_email}`} className="text-blue-600 dark:text-blue-400 font-semibold hover:underline">
                        {data.contact_email}
                      </a>
                    ) : (
                      <span className="text-slate-600 dark:text-slate-300 font-semibold">Contact Hostel Office</span>
                    )}
                  </div>
                </div>
              </div>

              {/* Administrators List */}
              <div className="space-y-3">
                <h3 className="font-bold text-slate-900 dark:text-white uppercase tracking-wider text-[11px] flex items-center gap-1.5">
                  <Shield className="w-3.5 h-3.5 text-blue-600" />
                  Active Administrators & Wardens ({data?.admins?.length || 0})
                </h3>

                <div className="grid grid-cols-1 gap-3">
                  {data?.admins?.map((admin) => (
                    <div
                      key={admin.id}
                      className="p-4 rounded-2xl bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700/80 shadow-xs flex flex-col justify-between gap-2"
                    >
                      <div className="flex items-start justify-between">
                        <div>
                          <p className="font-bold text-slate-900 dark:text-white text-sm">
                            {admin.name}
                          </p>
                          <span className={`inline-block mt-0.5 px-2 py-0.5 rounded-full text-[10px] font-bold ${
                            admin.is_student_admin
                              ? 'bg-purple-100 text-purple-700 dark:bg-purple-900/50 dark:text-purple-300'
                              : 'bg-blue-100 text-blue-700 dark:bg-blue-900/50 dark:text-blue-300'
                          }`}>
                            {admin.role_title}
                          </span>
                        </div>
                        <div className="w-8 h-8 rounded-full bg-slate-100 dark:bg-slate-700 flex items-center justify-center text-slate-600 dark:text-slate-300 font-bold">
                          {admin.name?.charAt(0) || 'A'}
                        </div>
                      </div>

                      <div className="pt-2 border-t border-slate-100 dark:border-slate-700/60 space-y-1 text-slate-600 dark:text-slate-300 text-[11px]">
                        <div className="flex items-center gap-1.5">
                          <Mail className="w-3.5 h-3.5 text-slate-400 shrink-0" />
                          {admin.email?.includes('@') ? (
                            <a href={`mailto:${admin.email}`} className="hover:underline text-blue-600 dark:text-blue-400 truncate">
                              {admin.email}
                            </a>
                          ) : (
                            <span className="text-slate-600 dark:text-slate-300">{admin.email}</span>
                          )}
                        </div>
                        {admin.phone && (
                          <div className="flex items-center gap-1.5">
                            <Phone className="w-3.5 h-3.5 text-slate-400 shrink-0" />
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

              {/* Note / Guidance */}
              <div className="p-3 bg-amber-50 dark:bg-amber-950/40 border border-amber-200 dark:border-amber-800/60 rounded-2xl text-[11px] text-amber-800 dark:text-amber-300">
                <p className="font-semibold mb-0.5">Hostel Help & Inquiries:</p>
                <p>
                  For mess bill clarifications, leave reductions, or room queries, you can also submit directly via the{' '}
                  <strong>Feedback & Report</strong> button.
                </p>
              </div>
            </>
          )}
        </div>

        {/* Footer */}
        <div className="px-6 py-3.5 bg-slate-50 dark:bg-slate-800/40 border-t border-slate-200 dark:border-slate-800 flex justify-end">
          <button
            onClick={onClose}
            className="px-4 py-2 bg-slate-200 hover:bg-slate-300 dark:bg-slate-700 dark:hover:bg-slate-600 text-slate-800 dark:text-slate-200 rounded-xl font-bold text-xs transition-colors cursor-pointer"
          >
            Close
          </button>
        </div>
      </div>
    </div>
  );
}

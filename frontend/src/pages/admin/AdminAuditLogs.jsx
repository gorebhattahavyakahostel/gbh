import React, { useEffect, useState } from 'react';
import { Shield, Search } from 'lucide-react';
import api from '../../api/client';
import { formatDateTime } from '../../utils/dateFormat';

export default function AdminAuditLogs() {
  const [logs, setLogs] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const fetchLogs = async () => {
      try {
        const res = await api.get('/admin/audit-logs?limit=100');
        if (res.data.success) {
          setLogs(res.data.data);
        }
      } catch (e) {
        // ignore
      } finally {
        setLoading(false);
      }
    };
    fetchLogs();
  }, []);

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-bold text-slate-900 dark:text-white">Security Audit Trail</h1>
        <p className="text-xs text-slate-500 dark:text-slate-400">
          Immutable event logs for authentications, dual-OTP mess recoveries, student creations, and administrative overrides
        </p>
      </div>

      <div className="bg-white dark:bg-slate-900 rounded-3xl border border-slate-200 dark:border-slate-800 shadow-xs overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse text-xs">
            <thead>
              <tr className="border-b border-slate-200 dark:border-slate-800 text-slate-400 uppercase tracking-wider font-semibold bg-slate-50/50 dark:bg-slate-800/30">
                <th className="py-3 px-4">Timestamp (UTC)</th>
                <th className="py-3 px-4">Actor</th>
                <th className="py-3 px-4">Role</th>
                <th className="py-3 px-4">Action</th>
                <th className="py-3 px-4">Target Type & ID</th>
                <th className="py-3 px-4">IP Address</th>
                <th className="py-3 px-4">Remarks / Notes</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800/60 font-mono text-[11px]">
              {logs.map((log) => (
                <tr key={log.id} className="hover:bg-slate-50 dark:hover:bg-slate-800/40">
                  <td className="py-2.5 px-4 text-slate-500 whitespace-nowrap">
                    {formatDateTime(log.timestamp)}
                  </td>
                  <td className="py-2.5 px-4 font-semibold text-slate-800 dark:text-slate-200">{log.actor}</td>
                  <td className="py-2.5 px-4 uppercase text-[10px] text-blue-600 font-bold">{log.actor_role}</td>
                  <td className="py-2.5 px-4 font-bold text-slate-900 dark:text-white">{log.action}</td>
                  <td className="py-2.5 px-4 text-slate-500">{log.target_type} ({log.target_id})</td>
                  <td className="py-2.5 px-4 text-slate-400">{log.ip_address || '—'}</td>
                  <td className="py-2.5 px-4 text-slate-600 dark:text-slate-400 italic max-w-[200px] truncate">
                    {log.remarks || '—'}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}

import React from 'react';
import { Receipt, AlertCircle, Clock } from 'lucide-react';

export default function MyBillsComingSoon() {
  return (
    <div className="max-w-2xl mx-auto space-y-6 pt-10 text-center">
      <div className="bg-white dark:bg-slate-900 rounded-3xl p-10 border border-slate-200 dark:border-slate-800 shadow-xs space-y-4">
        <div className="inline-flex items-center justify-center w-16 h-16 rounded-2xl bg-indigo-50 dark:bg-indigo-950 text-indigo-600 dark:text-indigo-400 mb-2">
          <Receipt className="w-8 h-8" />
        </div>
        <h1 className="text-2xl font-bold text-slate-900 dark:text-white">
          My Bills — Coming Soon
        </h1>
        <p className="text-sm text-slate-500 dark:text-slate-400 max-w-md mx-auto">
          The student mess billing and reduction calculation formula will be integrated once the exact business rules are finalized by the administration.
        </p>

        <div className="p-4 bg-amber-50 dark:bg-amber-950/60 border border-amber-200 dark:border-amber-800 rounded-2xl text-xs text-amber-800 dark:text-amber-300 max-w-lg mx-auto text-left flex items-start gap-3">
          <AlertCircle className="w-5 h-5 shrink-0 text-amber-600 mt-0.5" />
          <div>
            <p className="font-bold">System Notice (Section 14)</p>
            <p className="mt-1">
              Currently, only mess operational expense tracking and bill uploads are active. Individual student charge calculations are strictly deferred until official institutional guidelines are supplied.
            </p>
          </div>
        </div>
      </div>
    </div>
  );
}

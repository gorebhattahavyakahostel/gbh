import { useEffect, useState } from 'react';
import api from '../api/client';
import { currentMonthISO } from '../utils/date';

/**
 * Billing months that have recorded expenses, plus the active billing month, from
 * GET /bills/periods. Pages used to hard-code '2026-11' and a fixed list of months,
 * which made every later month unreachable.
 */
export default function useBillingPeriods() {
  const [state, setState] = useState(() => {
    const month = currentMonthISO();
    return { periods: [month], activePeriod: month, loaded: false };
  });

  useEffect(() => {
    let cancelled = false;
    api.get('/bills/periods')
      .then((res) => {
        const data = res.data?.data || {};
        const active = data.active_period || currentMonthISO();
        const source = data.all_periods?.length ? data.all_periods : (data.periods || []);
        const periods = Array.from(new Set([active, ...source])).sort().reverse();
        if (!cancelled) setState({ periods, activePeriod: active, loaded: true });
      })
      .catch(() => {
        if (!cancelled) setState((s) => ({ ...s, loaded: true }));
      });
    return () => {
      cancelled = true;
    };
  }, []);

  return state;
}

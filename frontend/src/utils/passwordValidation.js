export const PASSWORD_RULES = [
  {
    key: 'minLength',
    label: 'Minimum 6 characters',
    test: (pwd) => (pwd || '').length >= 6,
  },
  {
    key: 'uppercase',
    label: 'One uppercase letter (A–Z)',
    test: (pwd) => /[A-Z]/.test(pwd || ''),
  },
  {
    key: 'lowercase',
    label: 'One lowercase letter (a–z)',
    test: (pwd) => /[a-z]/.test(pwd || ''),
  },
  {
    key: 'number',
    label: 'One number (0–9)',
    test: (pwd) => /[0-9]/.test(pwd || ''),
  },
  {
    key: 'special',
    label: 'One special character (@, #, $, %, &, !, etc.)',
    test: (pwd) => /[^A-Za-z0-9\s]/.test(pwd || ''),
  },
];

export function evaluatePassword(password) {
  const pwd = password || '';
  const checks = PASSWORD_RULES.map((rule) => ({
    ...rule,
    met: rule.test(pwd),
  }));
  const isValid = checks.every((c) => c.met);
  return { isValid, checks };
}

export function isStrongPassword(password) {
  return evaluatePassword(password).isValid;
}

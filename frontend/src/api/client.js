import axios from 'axios';

const rawApiUrl = import.meta.env.VITE_API_URL;
const baseURL = rawApiUrl ? `${rawApiUrl.replace(/\/+$/, '')}/api/v1` : '/api/v1';

const api = axios.create({
  baseURL,
  headers: {
    'Content-Type': 'application/json',
  },
});

api.interceptors.request.use(
  (config) => {
    const token = localStorage.getItem('gbh_token');
    if (token) {
      config.headers.Authorization = `Bearer ${token}`;
    }
    return config;
  },
  (error) => Promise.reject(error)
);

api.interceptors.response.use(
  (response) => response,
  (error) => {
    const isInactiveSession = error.response && (
      error.response.status === 401 ||
      (error.response.status === 403 && (
        error.response.data?.error?.includes('no longer active') ||
        error.response.data?.error?.includes('inactive')
      ))
    );

    if (isInactiveSession) {
      const isAuthPath = window.location.pathname.startsWith('/login') ||
        window.location.pathname.startsWith('/activate') ||
        window.location.pathname.startsWith('/mess-recovery') ||
        window.location.pathname.startsWith('/forgot-password');
      if (!isAuthPath) {
        localStorage.removeItem('gbh_token');
        localStorage.removeItem('gbh_user');
        window.location.href = '/login?expired=1';
      }
    }
    return Promise.reject(error);
  }
);

export default api;
